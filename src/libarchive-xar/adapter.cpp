// Opt-in implementation of the pinned installer's XARArchive interface.
#include "XARArchive.h"
#include <archive.h>
#include <archive_entry.h>
#include <algorithm>
#include <cerrno>
#include <cstdio>
#include <stdexcept>
#include <unistd.h>

namespace {
using Handle = std::unique_ptr<archive, decltype(&archive_read_free)>;

struct Cursor {
    Reader& reader;
    uint64_t position = 0;
    uint64_t size;
    char buffer[65536];

    explicit Cursor(Reader& source) : reader(source), size(source.length())
    {
        if (size > INT64_MAX)
            throw std::runtime_error("Invalid XAR length");
    }

    static la_ssize_t read(archive*, void* opaque, const void** out)
    {
        auto& c = *static_cast<Cursor*>(opaque);
        *out = c.buffer;
        int32_t count = std::min<uint64_t>(sizeof(c.buffer), c.size - c.position);
        if (!count)
            return 0;
        try {
            int32_t n = c.reader.read(c.buffer, count, c.position);
            if (n <= 0 || n > count)
                return -1;
            c.position += n;
            return n;
        } catch (...) {
            return -1;
        }
    }

    // TOC order need not match the order of member data in the heap.
    static la_int64_t seek(archive*, void* opaque, la_int64_t delta, int origin)
    {
        auto& c = *static_cast<Cursor*>(opaque);
        la_int64_t base;
        switch (origin) {
            case SEEK_SET: base = 0; break;
            case SEEK_CUR: base = c.position; break;
            case SEEK_END: base = c.size; break;
            default: return ARCHIVE_FATAL;
        }
        if (delta < -base || delta > static_cast<la_int64_t>(c.size) - base)
            return ARCHIVE_FATAL;
        c.position = base + delta;
        return c.position;
    }

    static la_int64_t skip(archive*, void* opaque, la_int64_t request)
    {
        auto& c = *static_cast<Cursor*>(opaque);
        if (request <= 0)
            return 0;
        uint64_t n = std::min<uint64_t>(request, c.size - c.position);
        c.position += n;
        return n;
    }
};

class Scan {
    Cursor cursor;
    Handle input;
public:
    explicit Scan(Reader& reader) : cursor(reader), input(archive_read_new(), archive_read_free)
    {
        if (!input || archive_read_support_format_xar(input.get()) != ARCHIVE_OK ||
            archive_read_set_seek_callback(input.get(), Cursor::seek) != ARCHIVE_OK ||
            archive_read_open2(input.get(), &cursor, nullptr, Cursor::read, Cursor::skip, nullptr) != ARCHIVE_OK)
            throw std::runtime_error("Cannot open XAR");
    }

    archive* get() { return input.get(); }

    archive_entry* next()
    {
        archive_entry* entry;
        for (;;) {
            int rc = archive_read_next_header(get(), &entry);
            if (rc == ARCHIVE_EOF)
                return nullptr;
            if (rc != ARCHIVE_OK || !archive_entry_pathname(entry))
                throw std::runtime_error("Invalid XAR entry");
            if (archive_entry_filetype(entry) == AE_IFREG)
                return entry;
        }
    }

    archive_entry* find(const std::string& path)
    {
        // The existing installer compares ASCII names case-insensitively.
        auto key = [](std::string name) {
            for (char& c : name)
                if (c >= 'A' && c <= 'Z')
                    c += 'a' - 'A';
            return name;
        };
        auto first = path.find_first_not_of('/');
        if (first == std::string::npos)
            return nullptr;
        std::string wanted = key(path.substr(first));
        while (auto entry = next())
            if (key(archive_entry_pathname(entry)) == wanted)
                return entry;
        return nullptr;
    }
};

class Member : public Reader {
    std::unique_ptr<FILE, int (*)(FILE*)> file;
    uint64_t size = 0;
public:
    Member(archive* input, archive_entry* entry) : file(std::tmpfile(), std::fclose)
    {
        if (!file || !archive_entry_size_is_set(entry) || archive_entry_size(entry) < 0)
            throw std::runtime_error("Cannot stage XAR member");
        const uint64_t expected = archive_entry_size(entry);
        const void* data;
        size_t count;
        la_int64_t offset;
        int rc;
        while ((rc = archive_read_data_block(input, &data, &count, &offset)) == ARCHIVE_OK) {
            if (offset < 0 || static_cast<uint64_t>(offset) != size || !count ||
                count > expected - size || std::fwrite(data, 1, count, file.get()) != count)
                throw std::runtime_error("Cannot write contiguous XAR member");
            size += count;
        }
        if (rc != ARCHIVE_EOF || size != expected || std::fflush(file.get()) != 0)
            throw std::runtime_error("Incomplete XAR member");
    }

    uint64_t length() override { return size; }

    int32_t read(void* buf, int32_t count, uint64_t offset) override
    {
        if (count < 0)
            return -1;
        if (!count || offset >= size)
            return 0;
        const size_t wanted = std::min<uint64_t>(count, size - offset);
        ssize_t rc;
        do {
            rc = ::pread(fileno(file.get()), buf, wanted, offset);
        } while (rc < 0 && errno == EINTR);
        return static_cast<int32_t>(rc);
    }
};
}

XARArchive::XARArchive(std::shared_ptr<Reader> reader)
    : m_reader(reader), m_toc(nullptr), m_context(nullptr), m_heapStart(0)
{
    if (!reader)
        throw std::invalid_argument("Missing XAR source");
    Scan(*reader).next();
}

XARArchive::~XARArchive() = default;

Reader* XARArchive::openFile(const std::string& path)
{
    Scan scan(*m_reader);
    auto entry = scan.find(path);
    return entry ? new Member(scan.get(), entry) : nullptr;
}

bool XARArchive::containsFile(const std::string& path)
{
    return Scan(*m_reader).find(path) != nullptr;
}

std::vector<std::string> XARArchive::listFiles()
{
    Scan scan(*m_reader);
    std::vector<std::string> files;
    while (auto entry = scan.next())
        files.emplace_back(archive_entry_pathname(entry));
    return files;
}

bool XARArchive::fileMode(const std::string& path, unsigned& mode)
{
    Scan scan(*m_reader);
    auto entry = scan.find(path);
    if (!entry)
        return false;
    // XAR synthesizes 0777 for absent metadata. Preserve the installer's
    // fallback for that ambiguous value until explicit 0777 is distinguishable.
    if (archive_entry_perm(entry) == 0777)
        return false;
    mode = archive_entry_perm(entry);
    return true;
}
