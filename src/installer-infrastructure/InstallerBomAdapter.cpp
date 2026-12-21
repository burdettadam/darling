// SPDX-License-Identifier: GPL-2.0-or-later
// Trial bridge: existing installer/pkgutil/uninstaller APIs consume the same
// structured BOM reader as the lsbom trial frontend.
#include "bom/BOMStore.h"
#include "bom/BOMFilesBTree.h"
#include "BomReader.h"
#include <algorithm>
#include <limits>
#include <stdexcept>
#include <utility>

BOMStore::BOMStore(std::shared_ptr<Reader> input) {
    const uint64_t length=input->length();
    if (length>std::numeric_limits<size_t>::max() || length>m_data.max_size())
        throw std::runtime_error("BOM too large");
    m_data.resize(static_cast<size_t>(length));
    size_t done=0;
    while(done<m_data.size()) {
        int32_t chunk=static_cast<int32_t>(std::min<size_t>(65536,m_data.size()-done));
        int32_t got=input->read(m_data.data()+done,chunk,done);
        if(got<=0 || got>chunk) throw std::runtime_error("Short BOM read");
        done+=got;
    }
    m_entries=installerinfra::readBom(m_data);
    m_data.clear();
    m_data.shrink_to_fit();
}
BOMStore::~BOMStore() = default;
std::shared_ptr<BOMFilesBTree> BOMStore::getFilesTree() {
    return std::make_shared<BOMFilesBTree>(shared_from_this());
}

BOMFilesBTree::BOMFilesBTree(std::shared_ptr<BOMStore> store):m_store(std::move(store)) {
    for (const auto& entry:m_store->m_entries) {
        // Existing callers reserve 1 for root; qualify only this format.
        if (!entry.parent) m_root=entry.id;
    }
    if(m_root!=kRootDirectory) throw std::runtime_error("Unsupported installer BOM root id");
    for (const auto& entry:m_store->m_entries) {
        m_children[entry.parent].emplace(entry.id,BOMPathElement(entry));
        m_paths.emplace(entry.path.size()>2 ? entry.path.substr(2) : std::string(),
                        BOMPathElement(entry));
    }
}
void BOMFilesBTree::listDirectory(uint32_t parentID,std::map<uint32_t,BOMPathElement>& contents) {
    auto found=m_children.find(parentID==kRootDirectory ? m_root : parentID);
    if(found==m_children.end()) contents.clear();
    else contents=found->second;
}
bool BOMFilesBTree::lookupPath(const std::string& relative,BOMPathElement& entry) {
    if(relative.empty()) return false;
    auto found=m_paths.find(relative);
    if(found==m_paths.end()) return false;
    entry=found->second;
    return true;
}

