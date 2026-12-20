#include "LibarchivePayload.h"
#include <algorithm>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <vector>

class ShortReader : public Reader {
    std::vector<char> data;
public:
    explicit ShortReader(const char* path) {
        std::ifstream input(path, std::ios::binary);
        if (!input) throw std::runtime_error("Cannot open fixture");
        data.assign(std::istreambuf_iterator<char>(input), {});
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

static void check(bool condition) { if (!condition) throw std::logic_error("Payload assertion failed"); }
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    const bool reject = std::string(argv[2]) == "reject";
    const bool rejectEarly = std::string(argv[2]) == "reject-early";
    const bool links = std::string(argv[2]) == "links" || std::string(argv[2]) == "empty-links";
    const bool empty = std::string(argv[2]) == "empty-links";
    try {
        LibarchivePayload payload(std::make_shared<ShortReader>(argv[1]));
        std::string name;
        struct stat st;
        std::shared_ptr<Reader> reader, retained;
        unsigned i = 0;
        std::vector<std::shared_ptr<Reader>> linked;
        const char* names[] = {"first", "other", "second", "other-link"};
        const char* targets[] = {"", "", "first", "other"};
        while (payload.next(name, st, reader)) {
            if (rejectEarly) return 1;
            if (links) {
                check(i < 4 && name == names[i] && payload.hardlinkTarget() == targets[i]);
                check(S_ISREG(st.st_mode) && (st.st_mode & 07777) == 0640 && st.st_nlink == 2);
                check(st.st_uid == 123 && st.st_gid == 456 && st.st_mtime == 123456789);
                const size_t expected = i % 2 ? 3 : (empty ? 0 : 5);
                check(reader->length() == expected && static_cast<uint64_t>(st.st_size) == expected);
                linked.push_back(reader);
                ++i;
                continue;
            }
            check(payload.hardlinkTarget().empty());
            if (i == 0) check(name == "dir" && S_ISDIR(st.st_mode));
            if (i == 1) {
                check(name == "dir/file" && S_ISREG(st.st_mode) && (st.st_mode & 07777) == 0640);
                check(st.st_uid == 123 && st.st_gid == 456 && st.st_mtime == 123456789);
                check(reader->length() == 5);
                retained = reader;
            }
            if (i == 2) {
                char bytes[4];
                check(name == "link" && S_ISLNK(st.st_mode) && st.st_size == 3);
                check(reader->read(bytes, 3, 0) == 3 && std::string(bytes, 3) == "dir");
            }
            ++i;
        }
        if (reject || rejectEarly) return 1;
        if (links) {
            check(i == 4 && payload.hardlinkTarget().empty());
            for (unsigned j = 0; j < linked.size(); ++j) {
                const std::string expected = j % 2 ? "xyz" : (empty ? "" : "hello");
                char bytes[5];
                check(linked[j]->read(bytes, sizeof(bytes), 0) == static_cast<int>(expected.size()));
                check(std::string(bytes, expected.size()) == expected);
                check(linked[j]->read(bytes, 1, expected.size()) == 0);
            }
            return 0;
        }
        check(i == 3 && retained && !payload.next(name, st, reader));
        char bytes[5];
        check(retained->read(bytes, 2, 3) == 2 && std::string(bytes, 2) == "lo");
        check(retained->read(bytes, 5, 0) == 5 && std::string(bytes, 5) == "hello");
        check(retained->read(bytes, 1, 5) == 0);
    } catch (const std::logic_error& e) {
        std::cerr << e.what() << "\n";
        return 1;
    } catch (const std::exception& e) {
        std::cerr << e.what() << "\n";
        return (reject || rejectEarly) ? 0 : 1;
    }
    return 0;
}
