// Exercise the installer's existing Reader interface with small XAR members.
// This bounded fixture experiment does not select a storage policy for packages.
#include "MemoryReader.h"
#include <archive.h>
#include <archive_entry.h>
#include <cstdio>
#include <cstring>
#include <utility>
#include <memory>
#include <stdexcept>
#include <string>

namespace {
void require(bool condition, const char* message)
{
    if (!condition)
        throw std::runtime_error(message);
}

std::unique_ptr<Reader> readMember(archive* input, archive_entry* entry)
{
    const auto size = archive_entry_size(entry);
    require(archive_entry_size_is_set(entry) && size >= 0 && size <= 65536,
            "Expected a small member with a known length");
    std::string bytes;
    const void* data;
    size_t count;
    la_int64_t offset;
    int rc;
    while ((rc = archive_read_data_block(input, &data, &count, &offset)) == ARCHIVE_OK) {
        require(offset == static_cast<la_int64_t>(bytes.size()) &&
                count && count <= static_cast<size_t>(size) - bytes.size(),
                "Unexpected XAR block geometry");
        bytes.append(static_cast<const char*>(data), count);
    }
    require(rc == ARCHIVE_EOF && bytes.size() == static_cast<size_t>(size),
            "Incomplete XAR member");
    return std::unique_ptr<Reader>(new MemoryReader(std::move(bytes)));
}

void checkOffsets(Reader& reader)
{
    const uint64_t size = reader.length();
    require(size > 73 && size <= 65536, "Unexpected gzip size");
    char tail[80], magic[2];
    require(reader.read(tail, sizeof(tail), size - 73) == 73, "Short final read");
    require(reader.read(magic, 2, 0) == 2 && !std::memcmp(magic, "\x1f\x8b", 2),
            "Rewind to gzip header failed");
    std::string all(size, '\0');
    require(reader.read(&all[0], static_cast<int32_t>(size), 0) == static_cast<int32_t>(size)
            && !std::memcmp(tail, all.data() + size - 73, 73), "Rewind changed bytes");
    require(reader.read(tail, 1, size) == 0 && reader.read(tail, 1, UINT64_MAX) == 0,
            "Read beyond end of member");
}
}

int main(int argc, char** argv)
try {
    require(argc == 2, "Expected one fixture path");
#ifdef EXPECTED_ARCHIVE_VERSION
    require(archive_version_number() == EXPECTED_ARCHIVE_VERSION, "Unexpected libarchive runtime");
#endif
    std::unique_ptr<archive, decltype(&archive_read_free)> input(archive_read_new(), archive_read_free);
    require(input && archive_read_support_format_xar(input.get()) == ARCHIVE_OK &&
            archive_read_open_filename(input.get(), argv[1], 4096) == ARCHIVE_OK,
            "Cannot open XAR fixture");
    std::unique_ptr<Reader> payload, scripts;
    archive_entry* entry;
    int rc;
    while ((rc = archive_read_next_header(input.get(), &entry)) == ARCHIVE_OK) {
        require(archive_entry_pathname(entry) != nullptr, "Missing member path");
        const std::string path(archive_entry_pathname(entry));
        if (path == "Contents/Payload")
            payload = readMember(input.get(), entry);
        else if (path == "Contents/Scripts")
            scripts = readMember(input.get(), entry);
    }
    require(rc == ARCHIVE_EOF && payload && scripts, "Missing nested members");
    input.reset();
    checkOffsets(*scripts);
    checkOffsets(*payload);
    std::puts("PASS: installer Reader tail, rewind and EOF after closing XAR");
    return 0;
} catch (const std::exception& error) {
    std::fprintf(stderr, "%s\n", error.what());
    return 1;
}
