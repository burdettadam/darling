#include "FileReader.h"
#include "XARArchive.h"
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <stdexcept>

static void require(bool ok, const char* message)
{
    if (!ok)
        throw std::runtime_error(message);
}

static void compare(Reader& member, Reader& expected, uint64_t offset)
{
    char actual[32768], reference[32768];
    int count = expected.read(reference, sizeof(reference), offset);
    require(count > 0 && member.read(actual, sizeof(actual), offset) == count &&
            !std::memcmp(actual, reference, count), "Member bytes differ");
}

int main(int argc, char** argv)
try {
    require(argc == 4, "Expected package, inner gzip and truncated package");
    FileReader expected(argv[2]);
    std::unique_ptr<Reader> member;
    {
        XARArchive dir(std::make_shared<FileReader>(argv[1]));
        require(dir.listFiles() == std::vector<std::string>{"PackageInfo", "Payload", "Explicit", "Zero"},
                "Incorrect member list");
        unsigned mode = 0;
        require(dir.containsFile("/PAYLOAD") && dir.fileMode("Payload", mode) && mode == 0640,
                "Member lookup or permissions failed");
        require(!dir.containsFile("Scripts") && !dir.fileMode("Scripts", mode) &&
                !dir.openFile("Scripts"), "Unexpected member");
        require(!dir.fileMode("PackageInfo", mode), "Missing mode became explicit");
        require(dir.fileMode("Explicit", mode) && mode == 0777, "Lost explicit 0777");
        require(dir.fileMode("Zero", mode) && mode == 0, "Lost explicit 0000");
        member.reset(dir.openFile("payload"));
        std::unique_ptr<Reader> info(dir.openFile("PackageInfo"));
        require(info && info->length() && member && member->length() == expected.length() &&
                member->length() > 24 * 1024 * 1024, "Member length mismatch");
    }
    compare(*member, expected, member->length() - 73);
    for (uint64_t pos = 0; pos < member->length(); pos += 32768)
        compare(*member, expected, pos);
    char byte;
    require(member->read(&byte, 1, member->length()) == 0 &&
            member->read(&byte, 1, UINT64_MAX) == 0 &&
            member->read(&byte, -1, 0) == -1, "Bad read boundaries");
    bool rejected = false;
    try {
        XARArchive broken(std::make_shared<FileReader>(argv[3]));
        std::unique_ptr<Reader> bad(broken.openFile("Payload"));
    } catch (const std::runtime_error&) {
        rejected = true;
    }
    require(rejected, "Truncated member accepted");
    std::puts("PASS: large XAR offset reads, full comparison, modes and truncation");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr, "%s\n", e.what());
    return 1;
}
