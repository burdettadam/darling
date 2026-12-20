#include "LibarchivePayload.h"
#include <archive.h>
#include <archive_entry.h>
#include <algorithm>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <unistd.h>

namespace {
using Archive = std::unique_ptr<archive, decltype(&archive_read_free)>;

// A returned member remains independently readable even after the next header.
class Member : public Reader {
    std::unique_ptr<FILE, int (*)(FILE*)> file;
    uint64_t size = 0;
public:
    Member() : file(std::tmpfile(), std::fclose) {
        if (!file) throw std::runtime_error("Cannot stage payload member");
    }
    void append(const void* data, size_t count) {
        if (count > INT64_MAX - size || std::fwrite(data, 1, count, file.get()) != count)
            throw std::runtime_error("Cannot stage payload bytes");
        size += count;
    }
    void finish() {
        if (std::fflush(file.get()) != 0) throw std::runtime_error("Cannot flush payload member");
    }
    uint64_t length() override { return size; }
    int32_t read(void* buf, int32_t count, uint64_t offset) override {
        if (count < 0) return -1;
        if (!count || offset >= size) return 0;
        ssize_t n;
        do { n = ::pread(fileno(file.get()), buf, std::min<uint64_t>(count, size-offset), offset); }
        while (n < 0 && errno == EINTR);
        return static_cast<int32_t>(n);
    }
};
}

struct LibarchivePayload::State {
    std::shared_ptr<Reader> source;
    uint64_t size, position = 0;
    char buffer[65536];
    Archive input{archive_read_new(), archive_read_free};
    bool finished = false;

    explicit State(std::shared_ptr<Reader> r, bool rawGzip = false) : source(std::move(r)), size(source ? source->length() : 0) {
        if (!source || size > INT64_MAX || !input ||
            (rawGzip ? archive_read_support_format_raw(input.get()) :
                archive_read_support_format_cpio(input.get())) != ARCHIVE_OK ||
            (rawGzip ? archive_read_append_filter(input.get(), ARCHIVE_FILTER_GZIP) :
                archive_read_support_filter_none(input.get())) != ARCHIVE_OK ||
            archive_read_open(input.get(), this, nullptr, read, nullptr) != ARCHIVE_OK)
            throw std::runtime_error("Cannot open CPIO payload");
    }

    static la_ssize_t read(archive* a, void* opaque, const void** out) {
        auto& s = *static_cast<State*>(opaque);
        *out = s.buffer;
        const int32_t wanted = std::min<uint64_t>(sizeof(s.buffer), s.size - s.position);
        if (!wanted) return 0;
        try {
            const int32_t n = s.source->read(s.buffer, wanted, s.position);
            if (n > 0 && n <= wanted) {
                s.position += n;
                return n;
            }
        } catch (...) {}
        archive_set_error(a, EIO, "Short or failed payload input");
        return -1;
    }
};

LibarchivePayload::LibarchivePayload(std::shared_ptr<Reader> source) {
    if (!source) throw std::invalid_argument("Missing payload source");
    // Reader::read may return fewer bytes than requested.
    unsigned char magic[2];
    size_t got = 0;
    while (got < sizeof(magic) && got < source->length()) {
        int32_t n = source->read(magic + got, sizeof(magic) - got, got);
        if (n <= 0 || static_cast<size_t>(n) > sizeof(magic) - got)
            throw std::runtime_error("Cannot read payload magic");
        got += n;
    }
    if (got == sizeof(magic) && magic[0] == 0x1f && magic[1] == 0x8b) {
        // Consume the entire gzip stream before exposing a CPIO entry.
        // CPIO can stop at TRAILER!!! while gzip still has unread data.
        // The temporary file bounds memory and avoids decoding gzip twice.
        State decoder(source, true);
        archive* a = decoder.input.get();
        archive_entry* e = nullptr;
        if (archive_read_next_header(a, &e) != ARCHIVE_OK)
            throw std::runtime_error("Cannot open gzip payload");
        auto decoded = std::make_shared<Member>();
        char buffer[65536];
        la_ssize_t n;
        while ((n = archive_read_data(a, buffer, sizeof(buffer))) > 0)
            decoded->append(buffer, n);
        if (n != 0 || archive_read_next_header(a, &e) != ARCHIVE_EOF)
            throw std::runtime_error("Incomplete gzip payload");
        decoded->finish();
        source = std::move(decoded);
    }
    state.reset(new State(std::move(source)));
}
LibarchivePayload::~LibarchivePayload() = default;

bool LibarchivePayload::next(std::string& name, struct stat& st, std::shared_ptr<Reader>& reader) {
    if (state->finished) return false;
    archive* a = state->input.get();
    archive_entry* e = nullptr;
    const int status = archive_read_next_header(a, &e);
    if (status == ARCHIVE_EOF) {
        state->finished = true;
        return false;
    }
    if (status != ARCHIVE_OK || !archive_entry_pathname(e))
        throw std::runtime_error("Invalid CPIO header");
    // Existing Installer extraction has no hardlink-aware interface. Do not
    // silently turn a libarchive hardlink reference into an empty regular file.
    if (archive_entry_hardlink(e))
        throw std::runtime_error("Hardlink payload requires installer qualification");
    name = archive_entry_pathname(e);
    st = *archive_entry_stat(e);
    auto member = std::make_shared<Member>();
    if (S_ISLNK(st.st_mode)) {
        const char* target = archive_entry_symlink(e);
        if (!target || !*target) throw std::runtime_error("Invalid payload symlink");
        member->append(target, std::strlen(target));
        st.st_size = member->length();
    } else {
        if (st.st_size < 0) throw std::runtime_error("Invalid payload size");
        char buffer[65536];
        la_ssize_t n;
        while ((n = archive_read_data(a, buffer, sizeof(buffer))) > 0)
            member->append(buffer, n);
        if (n != 0 || member->length() != static_cast<uint64_t>(st.st_size))
            throw std::runtime_error("Incomplete payload entry");
    }
    member->finish();
    reader = std::move(member);
    return true;
}
