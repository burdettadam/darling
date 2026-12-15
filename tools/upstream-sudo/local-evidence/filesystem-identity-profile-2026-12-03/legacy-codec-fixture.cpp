#include <darlingserver/filesystem-records.hpp>
#include <cstdio>
using namespace DarlingServer::Filesystem::Records;
int main() {
 VolumeId volume{}; volume[0]=0xa1;
 GenerationId generation{}; generation[0]=0x72; generation[31]=0x39;
 Key root{volume,generation,7,{0x11,0x00,0x22}};
 Key file{volume,generation,8,{0x33,0xff}};
 Snapshot s; s.volume=volume;s.generation=generation;s.root=root;s.sequence=42;s.clean=true;
 s.records={{root,{Kind::Directory,101,201,0755,1},2},{file,{Kind::Regular,101,201,0644,5},1}};
 s.edges={{root,"file",file}};
 std::vector<uint8_t> bytes; int error=encode(s,bytes);if(error)return 1;
 for(auto byte:bytes) { std::printf("%02x",byte); }
 std::putchar('\n');
}
