// SPDX-License-Identifier: GPL-2.0-or-later
#include "BomReader.h"

// Reuse the pinned bomutils GPL-2.0-or-later format definitions and traversal
// model. No Apple private implementation or binary inspection was used.
#include "bom.h"
#include <algorithm>
#include <cstddef>
#include <cstring>
#include <limits>
#include <unordered_map>
#include <unordered_set>
#include <stdexcept>
#include <utility>

namespace installerinfra {
namespace {
struct Span { size_t offset, length; };
class Reader {
    const std::vector<uint8_t>& data;
    Span table;
    uint32_t count = 0;

    void check(Span s, size_t pos, size_t size) const {
        if (s.offset > data.size() || s.length > data.size()-s.offset ||
                pos > s.length || size > s.length-pos)
            throw std::runtime_error("BOM field exceeds its block");
    }
    uint32_t number(Span s, size_t pos, unsigned width) const {
        check(s,pos,width);
        uint32_t n=0;
        for (unsigned i=0;i<width;++i)
            n=(n<<8)|data[s.offset+pos+i];
        return n;
    }
    std::string name(Span s, size_t pos, size_t max) const {
        check(s,pos,max);
        const char* p=reinterpret_cast<const char*>(data.data()+s.offset+pos);
        const char* end=static_cast<const char*>(std::memchr(p,0,max));
        if (!end) throw std::runtime_error("Unterminated BOM name");
        return std::string(p,end);
    }
    bool magic(Span s, size_t pos, const char* expected, size_t length) const {
        check(s,pos,length);
        return std::memcmp(data.data()+s.offset+pos,expected,length)==0;
    }
    Span block(uint32_t id) const {
        if (!id || id>=count) throw std::runtime_error("Invalid BOM block index");
        size_t p=sizeof(uint32_t)+size_t(id)*sizeof(BOMPointer);
        Span s{number(table,p+offsetof(BOMPointer,address),4),
               number(table,p+offsetof(BOMPointer,length),4)};
        check(s,0,s.length);
        return s;
    }
public:
    explicit Reader(const std::vector<uint8_t>& input) : data(input) {}
    std::vector<BomEntry> parse() {
        Span whole{0,data.size()};
        if (!magic(whole,0,"BOMStore",8) || number(whole,offsetof(BOMHeader,version),4)!=1)
            throw std::runtime_error("Unsupported BOM header");
        table={number(whole,offsetof(BOMHeader,indexOffset),4),
               number(whole,offsetof(BOMHeader,indexLength),4)};
        count=number(table,0,4);
        if (count>(table.length-sizeof(uint32_t))/sizeof(BOMPointer))
            throw std::runtime_error("Truncated BOM block table");
        Span vars{number(whole,offsetof(BOMHeader,varsOffset),4),
                  number(whole,offsetof(BOMHeader,varsLength),4)};
        uint32_t varCount=number(vars,0,4), pathsId=0;
        size_t p=4;
        for (uint32_t i=0;i<varCount;++i) {
            uint32_t id=number(vars,p+offsetof(BOMVar,index),4);
            size_t length=number(vars,p+offsetof(BOMVar,length),1);
            check(vars,p+sizeof(BOMVar),length);
            if (length==5 && magic(vars,p+sizeof(BOMVar),"Paths",5)) {
                if (!id || pathsId) throw std::runtime_error("Duplicate or invalid Paths tree");
                pathsId=id;
            }
            p+=sizeof(BOMVar)+length;
        }
        if (!pathsId) throw std::runtime_error("Missing BOM Paths tree");
        Span tree=block(pathsId);
        if (!magic(tree,0,"tree",4) || number(tree,offsetof(BOMTree,version),4)!=1)
            throw std::runtime_error("Invalid BOM Paths tree");
        uint32_t id=number(tree,offsetof(BOMTree,child),4);
        uint32_t pathCount=number(tree,offsetof(BOMTree,pathCount),4);
        std::unordered_set<uint32_t> visited;
        std::vector<BomEntry> entries;
        std::unordered_map<uint32_t,size_t> index;
        // Limit eager allocation even when the manifest declares a huge count.
        size_t reserve=std::min<size_t>(pathCount,65536);
        entries.reserve(reserve);
        index.reserve(reserve);
        bool leaves=false;
        // Same leftmost descent + forward leaf chain as bomutils lsbom.
        while (id) {
            if (!visited.insert(id).second) throw std::runtime_error("Cyclic BOM tree");
            Span node=block(id);
            uint32_t leaf=number(node,offsetof(BOMPaths,isLeaf),2);
            uint32_t n=number(node,offsetof(BOMPaths,count),2);
            if (leaf>1 || (leaves && !leaf)) throw std::runtime_error("Invalid BOM node type");
            check(node,sizeof(BOMPaths),size_t(n)*sizeof(BOMPathIndices));
            if (!leaf) {
                if (!n) throw std::runtime_error("Empty BOM branch");
                id=number(node,sizeof(BOMPaths)+offsetof(BOMPathIndices,index0),4);
                continue;
            }
            leaves=true;
            for (uint32_t j=0;j<n;++j) {
                size_t pos=sizeof(BOMPaths)+size_t(j)*sizeof(BOMPathIndices);
                Span info=block(number(node,pos+offsetof(BOMPathIndices,index0),4));
                Span file=block(number(node,pos+offsetof(BOMPathIndices,index1),4));
                Span attrs=block(number(info,offsetof(BOMPathInfo1,index),4));
                BomEntry e{};
                e.id=number(info,offsetof(BOMPathInfo1,id),4);
                e.parent=number(file,offsetof(BOMFile,parent),4);
                e.name=name(file,sizeof(BOMFile),file.length-sizeof(BOMFile));
                if (e.name.empty() || e.name.find('/')!=std::string::npos || e.name==".." ||
                    (e.parent && e.name==".") || (!e.parent && e.name!="."))
                    throw std::runtime_error("Invalid BOM path component");
                e.type=number(attrs,offsetof(BOMPathInfo2,type),1);
                e.mode=number(attrs,offsetof(BOMPathInfo2,mode),2);
                e.architecture=number(attrs,offsetof(BOMPathInfo2,architecture),2);
                e.uid=number(attrs,offsetof(BOMPathInfo2,user),4);
                e.gid=number(attrs,offsetof(BOMPathInfo2,group),4);
                e.mtime=number(attrs,offsetof(BOMPathInfo2,modtime),4);
                e.size32=number(attrs,offsetof(BOMPathInfo2,size),4);
                e.checksumOrDevice=number(attrs,offsetof(BOMPathInfo2,checksum),4);
                if (e.type<TYPE_FILE || e.type>TYPE_DEV)
                    throw std::runtime_error("Unknown BOM entry type");
                if (e.type==TYPE_LINK) {
                    size_t len=number(attrs,offsetof(BOMPathInfo2,linkNameLength),4);
                    e.linkTarget=name(attrs,sizeof(BOMPathInfo2),len);
                }
                if (!e.id || !index.emplace(e.id,entries.size()).second)
                    throw std::runtime_error("Duplicate BOM item id");
                entries.push_back(std::move(e));
            }
            id=number(node,offsetof(BOMPaths,forward),4);
        }
        if (entries.size()!=pathCount) throw std::runtime_error("BOM path count mismatch");
        size_t roots=0;
        // Resolve parents after reading all leaves, without relying on their order.
        for (auto& item:entries) {
            if (!item.parent) {
                if (item.type!=TYPE_DIR) throw std::runtime_error("Invalid BOM root");
                item.path=item.name;
                ++roots;
            }
        }
        if (!entries.empty() && roots!=1) throw std::runtime_error("Missing or duplicate BOM root");
        std::unordered_set<std::string> uniquePaths;
        uniquePaths.reserve(entries.size());
        std::vector<uint8_t> resolving(entries.size(),0);
        std::vector<size_t> chain;
        for (size_t j=0;j<entries.size();++j) {
            size_t k=j;
            while (entries[k].path.empty()) {
                if (resolving[k]) throw std::runtime_error("Cyclic BOM parent chain");
                resolving[k]=1;
                chain.push_back(k);
                auto parent=index.find(entries[k].parent);
                if (parent==index.end() || entries[parent->second].type!=TYPE_DIR)
                    throw std::runtime_error("Invalid BOM parent");
                k=parent->second;
            }
            while (!chain.empty()) {
                size_t child=chain.back();
                chain.pop_back();
                // Prevent path length overflow and excessive expansion.
                if (entries[k].path.size()+entries[child].name.size()+1>65536)
                    throw std::runtime_error("BOM path exceeds reader limit");
                entries[child].path=entries[k].path+"/"+entries[child].name;
                resolving[child]=0;
                k=child;
            }
            if (!uniquePaths.insert(entries[j].path).second)
                throw std::runtime_error("Duplicate BOM path");
        }
        return entries;
    }
};
}

std::vector<BomEntry> readBom(const std::vector<uint8_t>& bytes) {
    return Reader(bytes).parse();
}
}

