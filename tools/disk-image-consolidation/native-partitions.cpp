#include "native-partitions.h"

#include <blkid/blkid.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <limits>
#include <memory>
#include <set>
#include <stdexcept>
#include <type_traits>

namespace disk_image {
namespace {
struct Descriptor {
    int fd;
    explicit Descriptor(int value) : fd(value) {}
    ~Descriptor() { if (fd >= 0) close(fd); }
    Descriptor(const Descriptor&) = delete;
    Descriptor& operator=(const Descriptor&) = delete;
};

std::string stringOrEmpty(const char* text) { return text ? text : ""; }

uint64_t bytes(blkid_loff_t sectors) {
    constexpr uint64_t unit = 512; // libblkid returns 512-byte sectors
    if (sectors < 0 ||
        static_cast<uint64_t>(sectors) > std::numeric_limits<uint64_t>::max()/unit)
        throw std::runtime_error("Invalid partition sector count");
    return static_cast<uint64_t>(sectors) * unit;
}
}

PartitionTable discoverPartitions(int fd, uint64_t offset, uint64_t size,
                                  unsigned logicalSectorSize) {
    struct stat original{};
    if (fstat(fd, &original) != 0 || !S_ISREG(original.st_mode) || original.st_size < 0)
        throw std::runtime_error("Expected an open regular-file image");
    auto fileSize = static_cast<uint64_t>(original.st_size);
    if ((logicalSectorSize != 512 && logicalSectorSize != 4096) ||
        offset % logicalSectorSize || size % logicalSectorSize || !size ||
        offset > fileSize || size > fileSize - offset ||
        offset > static_cast<uint64_t>(std::numeric_limits<blkid_loff_t>::max()) ||
        size > static_cast<uint64_t>(std::numeric_limits<blkid_loff_t>::max()))
        throw std::invalid_argument("Invalid bounded image geometry");
    // No supported map can fit into fewer than two 512-byte blocks.
    if (size < 1024) return {};

    // libblkid uses seek/read, so dup(fd) would share and change the caller's
    // file position. Open an independent read-only description of the admitted
    // inode, including unlinked files, rather than reopening the image path.
    Descriptor input(open(("/proc/self/fd/" + std::to_string(fd)).c_str(),
                          O_RDONLY | O_CLOEXEC));
    struct stat observed{};
    if (input.fd < 0 || fstat(input.fd, &observed) || !S_ISREG(observed.st_mode) ||
        observed.st_dev != original.st_dev || observed.st_ino != original.st_ino ||
        observed.st_size != original.st_size)
        throw std::runtime_error("Could not acquire independent image descriptor");

    auto freeProbe = [](blkid_probe p) { blkid_free_probe(p); };
    std::unique_ptr<std::remove_pointer<blkid_probe>::type, decltype(freeProbe)>
        probe(blkid_new_probe(), freeProbe);
    if (!probe || blkid_probe_set_device(probe.get(), input.fd, offset, size) ||
        blkid_probe_set_sectorsize(probe.get(), logicalSectorSize))
        throw std::runtime_error("Could not configure partition probe");

    auto list = blkid_probe_get_partitions(probe.get());
    if (!list)
        throw std::runtime_error("Partition probe failed");
    auto table = blkid_partlist_get_table(list);
    if (!table)
        return {};
    auto type = stringOrEmpty(blkid_parttable_get_type(table));
    PartitionTable result;
    if (type == "gpt") result.scheme = Scheme::GPT;
    else if (type == "mac") result.scheme = Scheme::APM;
    else return {};

    const int count = blkid_partlist_numof_partitions(list);
    if (count < 0)
        throw std::runtime_error("Could not enumerate partitions");
    std::set<unsigned> numbers;
    for (int i = 0; i < count; ++i) {
        auto part = blkid_partlist_get_partition(list, i);
        if (!part)
            throw std::runtime_error("Missing partition record");
        // Only direct table entries belong to this image's partition scheme.
        if (blkid_partition_get_table(part) != table)
            continue;
        const int number = blkid_partition_get_partno(part);
        const auto begin = bytes(blkid_partition_get_start(part));
        const auto length = bytes(blkid_partition_get_size(part));
        if (number <= 0 || !numbers.emplace(number).second ||
            !length || begin > size || length > size - begin)
            throw std::runtime_error("Invalid partition extent or index");
        result.partitions.push_back({static_cast<unsigned>(number), begin, length,
            stringOrEmpty(blkid_partition_get_name(part)),
            stringOrEmpty(blkid_partition_get_type_string(part))});
    }
    std::sort(result.partitions.begin(), result.partitions.end(),
              [](const Partition& a, const Partition& b) { return a.number < b.number; });
    return result;
}
}
