// Native Linux partition discovery candidate for darling-dmg.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace disk_image {
enum class Scheme { None, GPT, APM };
struct Partition {
    unsigned number; // one-based on-disk partition index; may be sparse
    uint64_t offset;  // relative to the start of the image
    uint64_t size;
    std::string name;
    std::string type; // unmodified libblkid GPT GUID or APM type
};
struct PartitionTable {
    Scheme scheme = Scheme::None;
    std::vector<Partition> partitions;
};

// Read only a bounded regular-file image. Throws on I/O or invalid ranges.
// None means no supported table was recognized, not proof of a healthy raw
// image. Callers must not retry a known malformed GPT through another parser.
// The caller retains fd and must keep it open until the call returns.
PartitionTable discoverPartitions(int fd, uint64_t offset, uint64_t size,
                                  unsigned logicalSectorSize = 512);
}
