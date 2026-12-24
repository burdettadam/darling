#include "ResourceFork.h"
#include "BinaryIO.h"

#include <iostream>
#include <map>
#include <vector>
#include <limits>
#include <algorithm>
#include <stdexcept>
#include "../../../include/darling/resource_fork_view.h"

void Resources::addResources(const Resources& res)
{
    for(auto& rr : res.resources)
        addResource(rr.second);
}

void Resources::writeFork(std::ostream& out) const
{
    // Preflight the narrow fields already used by this writer before emitting
    // bytes. Reject overflow instead of silently truncating offsets/counts.
    uint64_t dataSize=0, namesSize=0, typeCount=0, count=0;
    ResType previous;
    for (const auto& entry : resources) {
        const Resource& r=entry.second;
        if (!count || int(previous)!=int(r.getType())) {
            ++typeCount;
            previous=r.getType();
        }
        ++count;
        if (dataSize > 0xffffffu || r.getData().size() > UINT32_MAX ||
            r.getAttr() < 0 || r.getAttr() > UINT8_MAX)
            throw std::runtime_error("Resource fork data offset or attribute out of range");
        dataSize+=4+uint64_t(r.getData().size());
        if (!r.getName().empty()) {
            if (namesSize >= UINT16_MAX)
                throw std::runtime_error("Resource fork name offset out of range");
            namesSize+=1+std::min<size_t>(r.getName().size(),255);
        }
        if (typeCount>UINT16_MAX || count>UINT16_MAX ||
            30+8*typeCount+12*count>UINT16_MAX)
            throw std::runtime_error("Resource fork reference map too large");
    }
    const uint64_t mapSize=30+8*typeCount+12*count+namesSize;
    if (dataSize>UINT32_MAX-0x100u || mapSize>UINT32_MAX)
        throw std::runtime_error("Resource fork extent too large");
    std::streampos start = out.tellp();
    if (start==std::streampos(-1))
        throw std::runtime_error("Resource fork output is not seekable");
    longword(out,0x100);
    longword(out,0);
    longword(out,0);
    longword(out,0);
    for(int i = 0; i < 0x100 - 16; i++)
        byte(out, 0);

    std::map< ResType, std::map<int, int> > resourceInfos;
    std::streampos datastart = out.tellp();
    for(auto& rr : resources)
    {
        const Resource& r = rr.second;
        const std::string& data = r.getData();
        unsigned offset = out.tellp() - datastart;
        offset = (uint32_t(r.getAttr()) << 24) | offset;
        resourceInfos[ r.getType() ][ r.getID() ] = (int)offset;
        longword(out, data.size());
        out << data;
    }
    std::streampos dataend = out.tellp();
//   while(out.tellp() % 0x100)
//      out.put(0);
    std::streampos resmap = out.tellp();
    for(int i = 0; i < 16+4+2+2; i++)
        byte(out, 0);
    word(out,16+4+2+2+2+2); // offset to resource type list
    std::streampos resnameOffset = out.tellp();
    word(out,0);
    std::streampos typelist = out.tellp();
    word(out,resourceInfos.size() - 1);
    for(std::map< ResType, std::map<int, int> >::iterator p = resourceInfos.begin();
            p != resourceInfos.end(); ++p)
    {
        if(p->second.size())
        {
            ostype(out,p->first);
            word(out,p->second.size()-1);
            word(out,0); // replaced later
        }
    }
    int typeIndex = 0;
    int nameOffset = 0;
    for(std::map< ResType, std::map<int, int> >::iterator p = resourceInfos.begin();
            p != resourceInfos.end(); ++p)
    {
        if(p->second.size())
        {
            std::streampos pos = out.tellp();
            out.seekp(typelist + std::streamoff(2 + 8 * typeIndex + 6));
            word(out, pos - typelist);
            out.seekp(pos);
            typeIndex++;

            for(std::map<int,int>::iterator q = p->second.begin(); q != p->second.end(); ++q)
            {
                std::string name = resources.find(ResRef(p->first, q->first))->second.getName();
                word(out,q->first);
                if(name.size() == 0)
                    word(out,-1);
                else
                {
                    word(out, nameOffset);
                    nameOffset += (name.size() > 255 ? 255 : name.size()) + 1;
                }
                longword(out,q->second);
                longword(out,0);
            }
        }
    }
    std::streampos resnames = out.tellp();
    out.seekp(resnameOffset);
    word(out, resnames - resmap);
    out.seekp(resnames);

    for(std::map< ResType, std::map<int, int> >::iterator p = resourceInfos.begin();
            p != resourceInfos.end(); ++p)
    {
        for(std::map<int,int>::iterator q = p->second.begin(); q != p->second.end(); ++q)
        {
            std::string name = resources.find(ResRef(p->first, q->first))->second.getName();
            if(name.size() > 0)
            {
                int sz = name.size() > 255 ? 255 : name.size();
                byte(out, sz);
                for(int i = 0; i < sz; i++)
                    byte(out, name[i]);
            }
        }
    }

    std::streampos end = out.tellp();
    out.seekp(start + std::streampos(4));
    longword(out, resmap - start);
    longword(out, dataend - start - std::streampos(0x100));
    longword(out, end - resmap);
    out.seekp(end);
    if (!out) throw std::runtime_error("Could not write resource fork");
}

Resources::Resources(std::istream &in)
{

    // The fork can start inside a larger container. Read only its declared
    // data/map extent, not every remaining byte in that container.
    const std::streampos start = in.tellg();
    uint8_t header[16];
    if (start == std::streampos(-1) ||
        !in.read(reinterpret_cast<char*>(header), sizeof(header)))
        throw std::runtime_error("Truncated resource fork header");
    using darling_resource_fork::be32;
    uint64_t dataEnd = uint64_t(be32(header)) + be32(header+8);
    uint64_t mapEnd = uint64_t(be32(header+4)) + be32(header+12);
    uint64_t length = dataEnd > mapEnd ? dataEnd : mapEnd;
    in.seekg(0, std::ios::end);
    const std::streampos end = in.tellg();
    if (end < start || length < sizeof(header) ||
        length > uint64_t(end-start) || length > std::numeric_limits<size_t>::max() ||
        length > uint64_t(std::numeric_limits<std::streamsize>::max()))
        throw std::runtime_error("Invalid resource fork extent");
    std::vector<uint8_t> bytes(static_cast<size_t>(length));
    in.seekg(start);
    if (!in.read(reinterpret_cast<char*>(bytes.data()), static_cast<std::streamsize>(bytes.size())))
        throw std::runtime_error("Truncated resource fork");
    darling_resource_fork::ForkView fork;
    if (!fork.open(bytes.data(), bytes.size()) || !fork.validate())
        throw std::runtime_error("Invalid resource fork header");
    for (size_t i = 0; i < fork.typeCount; ++i)
    {
        darling_resource_fork::TypeView type;
        if (!fork.type(i, type))
            throw std::runtime_error("Invalid resource fork type");
        char code[4] = { char(type.type >> 24), char(type.type >> 16), char(type.type >> 8), char(type.type) };
        for (size_t j = 0; j < type.count; ++j)
        {
            darling_resource_fork::ResourceView res;
            if (!fork.resource(type, j, res))
                throw std::runtime_error("Invalid resource fork reference");
            std::string name;
            if (res.name)
                name.assign(reinterpret_cast<const char*>(res.name), res.nameLength);
            std::string data(reinterpret_cast<const char*>(res.data), res.dataLength);
            addResource(Resource(std::string(code, 4), res.id, data, name, res.attributes));
        }
    }
}
