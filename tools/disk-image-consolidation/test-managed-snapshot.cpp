// SPDX-License-Identifier: GPL-3.0-or-later
// Production authority component + production byte bridge; no mock file data,
// native descriptor export, or guest admission claim.
#include "filesystem_authority_support.hpp"
#include "GuestPartitionMap.h"
#include "exceptions.h"
#include <fstream>
#include <iterator>

using namespace ComponentTest;

// The only path to image bytes is the admitted authority reference.
class AuthorityReader final : public Reader {
public:
    AuthorityReader(FilesystemAuthority& authority, const RecordedReference& reference, uint64_t size)
        : authority(authority), reference(reference), size(size) {}
    int32_t read(void* dest, int32_t count, uint64_t offset) override {
        std::vector<uint8_t> data;
        // Use small chunks to exercise repeated bounded reads and short progress.
        int status = authority.read(reference, offset, std::min<int32_t>(count, 4096), data);
        if (status) return -1;
        if (data.size() > static_cast<size_t>(count)) return -1;
        if (!data.empty()) memcpy(dest, data.data(), data.size());
        ++reads;
        return static_cast<int32_t>(data.size());
    }
    uint64_t length() override { return size; }
    unsigned reads = 0;
private:
    FilesystemAuthority& authority;
    const RecordedReference& reference;
    uint64_t size;
};

int main(int argc, char** argv) {
    if (argc != 3 || geteuid() == 0) return 2;
    try {
        std::ifstream fixtureData(argv[2], std::ios::binary);
        std::string image((std::istreambuf_iterator<char>(fixtureData)), {});
        require(!image.empty() && image.size() <= DMG_SNAPSHOT_MAX_BYTES, "bounded image fixture");
        Fixture fixture(argv[1], "disk-image");
        fixture.file("image", image);
        fixture.file("denied", image, metadata(Kind::Regular, 0, 0, 0000));
        FilesystemAuthority authority;
        okay(fixture.admit(authority, {}, volume(true)), "real read-only authority");
        okay(authority.bindReadonlyGuestDevice(301), "recorded guest device");
        RecordedReference root, readable, denied;
        okay(authority.root(root), "authority root");
        okay(authority.open(root, "image", credentials(), DataAccess::Read, readable), "admitted image");
        check(authority.open(root, "denied", credentials(), DataAccess::Read, denied) == -EACCES,
              "recorded guest access denies an otherwise native-readable image");
        RecordedStatus observed{};
        okay(authority.status(readable, observed), "admitted image metadata");
        check(observed.nativeSize == image.size(), "authority image length");
        AuthorityReader reader(authority, readable, observed.nativeSize);
        std::vector<PartitionedDisk::Partition> partitions;
        check(partitionSnapshotFromReader(reader, reader.length(), DMG_SNAPSHOT_GPT, partitions),
              "real managed object transported to the same libblkid bridge");
        check(reader.reads > 1 && partitions.size() == 2 &&
              partitions[0].offset == 64 * 512 && partitions[0].size == 256 * 512 &&
              partitions[0].type == "Apple_HFS" && partitions[0].name == "Café" &&
              partitions[1].offset == 512 * 512 && partitions[1].size == 512 * 512 &&
              partitions[1].type == "Apple_APFS" && partitions[1].name == "Data",
              "bounded authority reads produce the exact GPT entries");
        // A copied declared length does not grant access to a missing reference.
        AuthorityReader refused(authority, denied, observed.nativeSize);
        auto previous = partitions;
        bool rejected = false;
        try { partitionSnapshotFromReader(refused, refused.length(), DMG_SNAPSHOT_GPT, partitions); }
        catch (const io_error&) { rejected = true; }
        check(rejected && !refused.reads && !partitions.empty() && partitions.size() == previous.size() &&
              partitions[0].name == previous[0].name, "denied reference cannot publish snapshot results");
        // Confirm that a short backing file cannot be presented as a larger successful snapshot.
        rejected = false;
        try { partitionSnapshotFromReader(reader, reader.length() + 512, DMG_SNAPSHOT_GPT, partitions); }
        catch (const io_error&) { rejected = true; }
        check(rejected && partitions.size() == previous.size(), "incomplete read fails before publication");
        RecordedReference writable;
        check(authority.open(root, "image", credentials(), DataAccess::Write, writable) == -EROFS &&
              authority.write(readable, credentials(), 0, {0x42}) == -EBADF,
              "read-only authority remains read-only after snapshot");
        readable.reset(); denied.reset(); root.reset();
        okay(authority.close(), "authority retirement");
        return finish("managed snapshot authority component");
    } catch (const std::exception& error) {
        fprintf(stderr, "FAIL: %s\n", error.what());
        return 1;
    }
}
