#include <darlingserver/filesystem-records.hpp>
#include <cstdio>
using namespace DarlingServer::Filesystem::Records;
int main() {
  for (auto profile : {NativeHandleProfile::Export, NativeHandleProfile::IdentityOnly}) {
    VolumeId volume{}; volume[0] = 0xa1;
    GenerationId generation{}; generation[0] = 0x72; generation[31] = 0x39;
    Key root{volume, generation, 7, {0x11, 0x00, 0x22}, profile};
    Key file{volume, generation, 8, {0x33, 0xff}, profile};
    Snapshot value; value.volume = volume; value.generation = generation; value.root = root;
    value.sequence = 42; value.clean = true; value.handleProfile = profile;
    value.records = {{root, {Kind::Directory, 101, 201, 0755, 1}, 2}, {file, {Kind::Regular, 101, 201, 0644, 5}, 1}};
    value.edges = {{root, "file", file}};
    std::vector<uint8_t> bytes; if (encode(value, bytes)) return 1;
    for (auto byte : bytes) std::printf("%02x", byte);
    std::puts("");
  }
}
