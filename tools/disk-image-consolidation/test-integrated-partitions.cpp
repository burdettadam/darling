// Exercise the real raw-image constructors, not just the libblkid prototype.
#include "AppleDisk.h"
#include "GPTDisk.h"
#include "FileReader.h"
#include <fcntl.h>
#include <unistd.h>
#include <iostream>
#include <iomanip>

static void hex(const std::string& value) {
    for (unsigned char c : value)
        std::cout << std::hex << std::setw(2) << std::setfill('0') << unsigned(c);
    std::cout << std::dec;
}

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    int fd = open(argv[1], O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 2;
    struct Close { int fd; ~Close() { close(fd); } } closeFd{fd};
    if (lseek(fd, 7, SEEK_SET) != 7) return 2;
    try {
        auto reader = std::make_shared<FileReader>(fd);
        std::unique_ptr<PartitionedDisk> disk;
        if (GPTDisk::isGPTDisk(reader)) disk.reset(new GPTDisk(reader));
        else if (AppleDisk::isAppleDisk(reader)) disk.reset(new AppleDisk(reader));
        else return 3;
        if (lseek(fd, 0, SEEK_CUR) != 7) return 4;
        const auto& partitions = disk->partitions();
        for (size_t i = 0; i < partitions.size(); ++i) {
            const auto& part = partitions[i];
            auto sub = disk->readerForPartition(i);
            char a = 0, b = 0;
            if (sub->length() != part.size ||
                sub->read(&a, 1, 0) != 1 ||
                pread(fd, &b, 1, part.offset) != 1 || a != b ||
                sub->read(&a, 1, part.size) != 0) return 5;
            std::cout << part.offset << '\t' << part.size << '\t';
            hex(part.type); std::cout << '\t'; hex(part.name); std::cout << '\n';
        }
        if (lseek(fd, 0, SEEK_CUR) != 7) return 4;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
