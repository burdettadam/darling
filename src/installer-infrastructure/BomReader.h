// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef DARLING_INSTALLER_BOM_READER_H
#define DARLING_INSTALLER_BOM_READER_H

#include <cstdint>
#include <string>
#include <vector>

namespace installerinfra {
struct BomEntry {
    uint32_t id, parent, uid, gid, mtime, size32, checksumOrDevice;
    uint16_t mode, architecture;
    uint8_t type;
    std::string name, path, linkTarget;
};

// Structured extraction of the Paths tree. Entries retain on-disk leaf order
// for lsbom, with host-endian metadata and resolved names for pkgutil.
std::vector<BomEntry> readBom(const std::vector<uint8_t>& bytes);
}
#endif

