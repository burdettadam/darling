// Host-only comparison of the existing partition readers. No mount is needed.
#include "AppleDisk.h"
#include "GPTDisk.h"
#include "FileReader.h"
#include <iostream>
#include <iomanip>
#include <memory>

static void hex(const std::string& value) {
    for (unsigned char c : value)
        std::cout << std::hex << std::setw(2) << std::setfill('0') << unsigned(c);
    std::cout << std::dec;
}

int main(int argc, char** argv) {
    if (argc != 2)
        return 2;
    try {
        auto file = std::make_shared<FileReader>(argv[1]);
        std::unique_ptr<PartitionedDisk> disk;
        if (GPTDisk::isGPTDisk(file))
            disk.reset(new GPTDisk(file));
        else if (AppleDisk::isAppleDisk(file))
            disk.reset(new AppleDisk(file));
        else
            return 3;
        for (const auto& part : disk->partitions()) {
            std::cout << part.offset << '\t' << part.size << '\t';
            hex(part.type);
            std::cout << '\t';
            hex(part.name);
            std::cout << '\n';
        }
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
