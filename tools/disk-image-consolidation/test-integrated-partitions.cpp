// Exercise the real raw-image constructors, not just the libblkid prototype.
#include "AppleDisk.h"
#include "GPTDisk.h"
#include "FileReader.h"
#ifdef DARLING_DMG_GUEST_BLKID
#include "GuestPartitionMap.h"
#include "exceptions.h"
#endif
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
#ifdef DARLING_DMG_GUEST_BLKID
        // A native parser must never upgrade a write-only guest descriptor into
        // a readable host fd. Test the transport itself before parsing.
        const int writeOnlyFd = open(argv[1], O_WRONLY | O_CLOEXEC);
        if (writeOnlyFd < 0) return 6;
        Close closeWrite{writeOnlyFd};
        auto writeOnly = std::make_shared<FileReader>(writeOnlyFd);
        std::vector<PartitionedDisk::Partition> deniedRows;
        bool denied = false;
        try { guestPartitionMap(writeOnly, DMG_SNAPSHOT_GPT, deniedRows); }
        catch (const io_error&) { denied = true; }
        if (!denied || !deniedRows.empty()) return 6;
        // Reject an invalid input before writing any output rows.
        dmg_snapshot_partition sentinel{};
        sentinel.number = 123;
        uint32_t count = 99;
        char data = 0;
        if (darling_dmg_probe_snapshot(&data, DMG_SNAPSHOT_MAX_BYTES + 1ull,
                DMG_SNAPSHOT_GPT, &sentinel, 1, &count) != 1 ||
            count != 0 || sentinel.number != 123) return 7;
#endif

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
