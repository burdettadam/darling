#include "LibarchivePayload.h"
#include <archive.h>
#include <archive_entry.h>
#include <algorithm>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <unordered_map>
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

class Slice : public Reader {
    std::shared_ptr<Reader> source;
    uint64_t start, size;
public:
    Slice(std::shared_ptr<Reader> s, uint64_t off, uint64_t length)
        : source(std::move(s)), start(off), size(length) {}
    uint64_t length() override { return size; }
    int32_t read(void* buf, int32_t count, uint64_t offset) override {
        if (count < 0) return -1;
        if (!count || offset >= size) return 0;
        return source->read(buf, std::min<uint64_t>(count, size-offset), start+offset);
    }
};

struct LinkGroup {
    std::string first;
    struct stat metadata{};
    uint64_t offset = 0, size = 0;
    bool hasData = false;
};

struct LinkIndex {
    std::shared_ptr<Member> spool;
    std::unordered_map<uint64_t, std::shared_ptr<LinkGroup>> entries;
};
}

struct LibarchivePayload::State {
    std::shared_ptr<Reader> source;
    uint64_t size, position = 0;
    char buffer[65536];
    Archive input{archive_read_new(), archive_read_free};
    bool finished = false;
    uint64_t ordinal = 0;
    LinkIndex links;
    std::string lastLink;

    explicit State(std::shared_ptr<Reader> r, int rawFilter = ARCHIVE_FILTER_NONE) : source(std::move(r)), size(source ? source->length() : 0) {
        if (!source || size > INT64_MAX || !input ||
            (rawFilter != ARCHIVE_FILTER_NONE ? archive_read_support_format_raw(input.get()) :
                archive_read_support_format_cpio(input.get())) != ARCHIVE_OK ||
            (rawFilter != ARCHIVE_FILTER_NONE ? archive_read_append_filter(input.get(), rawFilter) :
                archive_read_support_filter_none(input.get())) != ARCHIVE_OK ||
            archive_read_open(input.get(), this, nullptr, read, nullptr) != ARCHIVE_OK)
            throw std::runtime_error("Cannot open CPIO payload");
    }

    // The input Reader is seekable, including validated spooled filters.
    // Index hardlink bodies in a shared temporary file before iteration,
    // because NEWC and ODC can place the only body on a later name.
    LinkIndex collectLinks() {
        LinkIndex result;
        std::unordered_map<std::string, std::shared_ptr<LinkGroup>> groups;
        uint64_t index = 0;
        archive_entry* e = nullptr;
        int rc;
        while ((rc = archive_read_next_header(input.get(), &e)) == ARCHIVE_OK) {
            const char* path = archive_entry_pathname(e);
            const char* target = archive_entry_hardlink(e);
            if (!path) throw std::runtime_error("Missing CPIO pathname");
            std::shared_ptr<LinkGroup> group;
            const struct stat st = *archive_entry_stat(e);
            if (target) {
                auto found = groups.find(target);
                if (found == groups.end() || !S_ISREG(st.st_mode))
                    throw std::runtime_error("Invalid CPIO hardlink target");
                group = found->second;
                if (st.st_mode != group->metadata.st_mode ||
                    st.st_uid != group->metadata.st_uid ||
                    st.st_gid != group->metadata.st_gid ||
                    st.st_mtime != group->metadata.st_mtime)
                    throw std::runtime_error("Conflicting CPIO hardlink metadata");
            } else if (S_ISREG(st.st_mode) && st.st_nlink > 1) {
                group = std::make_shared<LinkGroup>();
                group->first = path;
                group->metadata = st;
                if (!groups.emplace(path, group).second)
                    throw std::runtime_error("Ambiguous CPIO hardlink group");
            }
            if (group) {
                result.entries.emplace(index, group);
                if (st.st_size < 0) throw std::runtime_error("Invalid CPIO hardlink size");
                const uint64_t length = st.st_size;
                if (length > 0) {
                    if (!result.spool) result.spool = std::make_shared<Member>();
                    bool compare = group->hasData;
                    if (compare && length != group->size)
                        throw std::runtime_error("Conflicting CPIO hardlink sizes");
                    if (!compare) {
                        group->offset = result.spool->length();
                        group->size = length;
                    }
                    uint64_t done = 0;
                    char data[65536], expected[65536];
                    la_ssize_t n;
                    while ((n = archive_read_data(input.get(), data, sizeof(data))) > 0) {
                        if (static_cast<uint64_t>(n) > length-done)
                            throw std::runtime_error("Invalid CPIO hardlink body");
                        if (compare) {
                            if (result.spool->read(expected, n, group->offset+done) != n ||
                                std::memcmp(data, expected, n))
                                throw std::runtime_error("Conflicting CPIO hardlink bodies");
                        } else {
                            result.spool->append(data, n);
                        }
                        done += n;
                    }
                    if (n != 0 || done != length)
                        throw std::runtime_error("Incomplete CPIO hardlink body");
                    if (!compare) result.spool->finish();
                    group->hasData = true;
                }
            }
            if (archive_read_data_skip(input.get()) != ARCHIVE_OK)
                throw std::runtime_error("Incomplete CPIO entry during preflight");
            ++index;
        }
        if (rc != ARCHIVE_EOF)
            throw std::runtime_error("Invalid CPIO header during preflight");
        return result;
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
    unsigned char magic[4];
    size_t got = 0;
    while (got < sizeof(magic) && got < source->length()) {
        int32_t n = source->read(magic + got, sizeof(magic) - got, got);
        if (n <= 0 || static_cast<size_t>(n) > sizeof(magic) - got)
            throw std::runtime_error("Cannot read payload magic");
        got += n;
    }
    int filter = ARCHIVE_FILTER_NONE;
    if (got >= 2 && magic[0] == 0x1f && magic[1] == 0x8b)
        filter = ARCHIVE_FILTER_GZIP;
#ifdef ARCHIVE_FILTER_PBZX
    else if (got == sizeof(magic) && std::memcmp(magic, "pbzx", 4) == 0)
        filter = ARCHIVE_FILTER_PBZX;
#endif
    if (filter != ARCHIVE_FILTER_NONE) {
        // Consume the entire compressed stream before exposing a CPIO entry.
        // CPIO can stop at TRAILER!!! while the filter still has unread data.
        // The temporary file bounds memory and avoids decoding the stream twice.
        State decoder(source, filter);
        archive* a = decoder.input.get();
        archive_entry* e = nullptr;
        if (archive_read_next_header(a, &e) != ARCHIVE_OK)
            throw std::runtime_error("Cannot open compressed payload");
        auto decoded = std::make_shared<Member>();
        char buffer[65536];
        la_ssize_t n;
        while ((n = archive_read_data(a, buffer, sizeof(buffer))) > 0)
            decoded->append(buffer, n);
        if (n != 0 || archive_read_next_header(a, &e) != ARCHIVE_EOF)
            throw std::runtime_error("Incomplete compressed payload");
        decoded->finish();
        source = std::move(decoded);
    }
    LinkIndex links;
    {
        State scan(source);
        links = scan.collectLinks();
    }
    state.reset(new State(std::move(source)));
    state->links = std::move(links);
}
LibarchivePayload::~LibarchivePayload() = default;

const std::string& LibarchivePayload::hardlinkTarget() const { return state->lastLink; }

bool LibarchivePayload::next(std::string& name, struct stat& st, std::shared_ptr<Reader>& reader) {
    state->lastLink.clear();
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
    name = archive_entry_pathname(e);
    st = *archive_entry_stat(e);
    auto indexed = state->links.entries.find(state->ordinal++);
    if (indexed != state->links.entries.end()) {
        const auto& group = indexed->second;
        if (const char* target = archive_entry_hardlink(e)) {
            if (group->first != target)
                throw std::runtime_error("CPIO hardlink changed during iteration");
            state->lastLink = target;
        }
        if (archive_read_data_skip(a) != ARCHIVE_OK)
            throw std::runtime_error("Incomplete CPIO hardlink entry");
        st.st_size = group->size;
        reader = std::make_shared<Slice>(state->links.spool, group->offset, group->size);
        return true;
    }
    if (archive_entry_hardlink(e))
        throw std::runtime_error("Unindexed CPIO hardlink");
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
