#include "native-partitions.h"

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <iostream>
#include <iomanip>
#include <stdexcept>

static void hex(const std::string& value) {
    for (unsigned char c : value)
        std::cout << std::hex << std::setw(2) << std::setfill('0') << unsigned(c);
    std::cout << std::dec;
}

int main(int argc, char** argv) {
    if (argc != 6) return 2;
    int fd = open(argv[1], O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 2;
    int code = 0;
    try {
        auto offset = std::stoull(argv[2]);
        auto size = std::stoull(argv[3]);
        auto sector = std::stoul(argv[4]);
        if (std::string(argv[5]) == "unlink" && unlink(argv[1]))
            throw std::runtime_error("unlink failed");
        if (lseek(fd, 17, SEEK_SET) != 17)
            throw std::runtime_error("seek failed");
        auto table = disk_image::discoverPartitions(fd, offset, size, sector);
        if (lseek(fd, 0, SEEK_CUR) != 17)
            throw std::runtime_error("probe changed caller's file position");
        auto scheme = table.scheme == disk_image::Scheme::GPT ? "gpt" :
                      table.scheme == disk_image::Scheme::APM ? "mac" : "none";
        std::cout << scheme << '\n';
        for (auto& part : table.partitions) {
            std::cout << part.number << '\t' << part.offset << '\t' << part.size << '\t';
            hex(part.type);
            std::cout << '\t';
            hex(part.name);
            std::cout << '\n';
        }
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        code = 1;
    }
    close(fd);
    return code;
}
