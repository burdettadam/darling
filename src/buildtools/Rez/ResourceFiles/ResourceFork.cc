#include "ResourceFork.h"
#include "BinaryIO.h"

#include <iostream>
#include <map>
#include <vector>
#include <iterator>
#include <stdexcept>
#include "../../../include/darling/resource_fork_view.h"

void Resources::addResources(const Resources& res)
{
    for(auto& rr : res.resources)
        addResource(rr.second);
}

void Resources::writeFork(std::ostream& out) const
{
    std::streampos start = out.tellp();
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
        offset = (r.getAttr() << 24) | (offset & 0xFFFFFF);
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
            out.seekp((int)typelist + 2 + 8 * typeIndex + 6);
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
}

Resources::Resources(std::istream &in)
{
    std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    darling_resource_fork::ForkView fork;
    if (!fork.open(bytes.data(), bytes.size()))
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
