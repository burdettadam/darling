// Test the shared XAR adapter independently of the payload decoder.
#include "FileReader.h"
#include "XARArchive.h"
#include <algorithm>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <vector>

class ShortReader : public FileReader {
public:
    using FileReader::FileReader;
    int32_t read(void* buf, int32_t count, uint64_t offset) override {
        return FileReader::read(buf, std::min<int32_t>(count, 31), offset);
    }
};

static void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

static void checkNested(XARArchive& archive, const char* path,
                        const std::vector<unsigned char>& expected) {
    std::unique_ptr<Reader> member(archive.openFile(path));
    require(member && member->length() == expected.size(), "Incorrect nested XAR size");
    std::vector<unsigned char> actual(expected.size());
    const size_t offset = expected.size() - 73;
    require(member->read(actual.data() + offset, 73, offset) == 73 &&
            std::equal(actual.begin() + offset, actual.end(), expected.begin() + offset),
            "Nested XAR suffix offset read failed");
    require(member->read(actual.data(), static_cast<int32_t>(actual.size()), 0) ==
            static_cast<int32_t>(actual.size()) && actual == expected,
            "Nested gzip bytes differ after rewind");
    unsigned char byte = 0;
    require(member->read(&byte, 1, member->length()) == 0, "Nested XAR EOF failed");
}

int main(int argc, char** argv) try {
    require(argc == 3, "Expected nested.xar and expected gzip file");
    FileReader fixture(argv[2]);
    require(fixture.length() > 73 && fixture.length() <= 2048, "Unexpected fixture length");
    std::vector<unsigned char> expected(fixture.length());
    require(fixture.read(expected.data(), static_cast<int32_t>(expected.size()), 0) ==
            static_cast<int32_t>(expected.size()), "Cannot read expected gzip");
    XARArchive archive(std::make_shared<ShortReader>(argv[1]));
    checkNested(archive, "Contents/Payload", expected);
    checkNested(archive, "Contents/Scripts", expected);
    std::puts("PASS: short XAR source reads, nested gzip bytes, offsets and rewind");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr, "%s\n", e.what());
    return 1;
}
