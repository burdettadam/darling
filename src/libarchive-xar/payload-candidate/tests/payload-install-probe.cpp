#include "LibarchivePayload.h"
#include "PayloadHardlinks.h"
#include <algorithm>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <vector>
#include <unistd.h>

class FixtureReader : public Reader {
    std::vector<char> data;
public:
    explicit FixtureReader(const char* path) {
        std::ifstream in(path, std::ios::binary);
        if (!in) throw std::runtime_error("Cannot read fixture");
        data.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    }
    uint64_t length() override { return data.size(); }
    int32_t read(void* buf, int32_t count, uint64_t offset) override {
        if (count < 0) return -1;
        if (offset >= data.size()) return 0;
        auto n = std::min<uint64_t>(std::min(count, 31), data.size()-offset);
        std::memcpy(buf, data.data()+offset, n);
        return n;
    }
};
static void check(bool good) { if (!good) throw std::runtime_error("installation assertion failed"); }
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    try {
        std::string root(argv[2]), name;
        LibarchivePayload payload(std::make_shared<FixtureReader>(argv[1]));
        PayloadHardlinks links(root);
        struct stat metadata{};
        std::shared_ptr<Reader> reader;
        unsigned count = 0;
        while (payload.next(name, metadata, reader)) {
            check(S_ISREG(metadata.st_mode) && name.find('/') == std::string::npos && name != "..");
            if (!payload.hardlinkTarget().empty()) {
                links.create(name, payload.hardlinkTarget());
            } else {
                std::ofstream out(root + "/" + name, std::ios::binary);
                char bytes[16];
                uint64_t off = 0;
                while (off < reader->length()) {
                    int n = reader->read(bytes, sizeof(bytes), off);
                    check(n > 0);
                    out.write(bytes, n);
                    off += n;
                }
                out.close();
                check(bool(out));
                links.remember(name);
            }
            ++count;
        }
        check(count == 4);
        const char* names[] = {"first", "other", "second", "other-link"};
        struct stat st[4];
        for (unsigned i = 0; i < 4; ++i) {
            const auto path = root + "/" + names[i];
            check(stat(path.c_str(), &st[i]) == 0 && st[i].st_nlink == 2);
            std::ifstream in(path, std::ios::binary);
            std::string body((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
            check(body == (i % 2 == 0 ? "hello" : "xyz"));
        }
        check(st[0].st_ino == st[2].st_ino && st[0].st_dev == st[2].st_dev);
        check(st[1].st_ino == st[3].st_ino && st[1].st_dev == st[3].st_dev);
        check(st[0].st_ino != st[1].st_ino || st[0].st_dev != st[1].st_dev);
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
