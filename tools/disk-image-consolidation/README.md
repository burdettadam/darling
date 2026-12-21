# Disk-image consolidation: host qualification

The aim is to replace underlying parsing with maintained dependencies while
retaining Darling's guest-visible DiskImages, DiskArbitration, hdiutil, FUSE
mount life cycle, read-only semantics, and resource metadata. Do not link a
Linux library directly into the guest Mach-O target.

## Reproduce the first gate

With the pinned darling-dmg submodule checked out, from the parent checkout:

```sh
python3 tools/disk-image-consolidation/qualify-partitions.py
```

The comparison requires Python 3, a C++ compiler and the host's libblkid
runtime (Debian: libblkid1). It builds only five existing native reader
translation units, requires no mounts, privileges, or paid CI, and uses
fresh, synthetic regular files. For an independent checkout, pass
`--dmg-source /path/to/darling-dmg`. The Python FFI is a qualification
fixture, not a proposed runtime adapter.

### First qualification result

Debian 13, pinned darling-dmg `9d7746732abe719245ecec4e1155fb37e4e5ff22`:
eight cases passed with libblkid 2.41.5.

- GPT HFS+ and APFS partition byte ranges and GUIDs match independent
  expectations; libblkid omits unused GPT slots, while the legacy reader
  returns 126 additional rows. Preserve actual occupied indices when mapping.
- UTF-16 GPT partition names round-trip as UTF-8 with libblkid; the legacy
  implementation truncates non-ASCII code units.
- GPT inside a bounded, unlinked regular-file descriptor works without
  reopening the pathname; ownership of the caller's descriptor is preserved.
- GPT entry table relocated from LBA 2 to LBA 4 and valid backup header
  recovery after an invalid primary both passed.
- Invalid primary and backup header CRCs are rejected as GPT by libblkid;
  the legacy reader reports 128 entries. Never retry the legacy parser for
  an invalid GPT identified by a qualified backend.
- Apple Partition Map (512-byte blocks): map, HFS, and free entries match
  in both implementations.
- Empty image: neither identifies a partition scheme.

These are narrow host results, not guest integration results and not a
performance comparison.

## Replacement decision and remaining work

| Layer | Candidate | Gate before replacement |
| --- | --- | --- |
| Raw GPT/APM | libblkid (util-linux) | 4 KiB sectors, nonstandard table offsets, backup headers, invalid extents, hybrid MBR, APM block sizes, names, index/type mapping, guest descriptor transport |
| GPT only | libfdisk (util-linux) | No APM label in its documented supported label types; compare only if libblkid lacks required GPT functionality |
| UDIF decoding | libmodi | Compare random and boundary reads, compressed/stored/zero chunks, truncated images, multipart/unsupported formats; preserve UDIF blkx names and resource-fork/SLA access |
| HFS+/HFSX | libfshfs or Linux filesystem drivers | Read-only rootless access, symlinks, xattrs, resource forks, FinderInfo, catalog identity, case handling and Unicode parity; classic HFS separately |
| APFS | existing apfs-fuse integration | Keep the current dependency; test reuse of image decoding interfaces rather than duplicate APFS parsing |
| ISO9660 | optional new coverage | Not a demonstrated replacement of a current reader; avoid extending scope until existing behavior is qualified |

libmodi and libfshfs are experimental LGPL-3.0-or-later candidates; they
are not selected or added as dependencies by this change. libblkid is a
runtime candidate for a host-side adapter, not a guest dependency yet.
libfdisk, libmodi and libfshfs were not available in the qualification
environment. The current submodule has separate native and guest builds.
A candidate must preserve the already-open image identity and bounded
partition byte range across the host/guest boundary. UDIF partitions
currently use Reader objects and retain the disk/cache lifetime, so
libblkid's file-descriptor interface alone cannot replace that path.

Before replacing code, implement the smallest host adapter, verify licensing
and packaging, and test it in both builds. Check guest hdiutil/DiskImageMounter
mount, detach and failure behavior and installer staging. Keep existing
behavior by default until the complete candidate is validated. No paid runners.

## Provenance

Original test fixtures from publicly documented GPT (UEFI specification,
chapter 5) and Apple Partition Map layouts, the existing Darling reader
interfaces, and util-linux's public libblkid API.
No private Apple code was used.

References:
- https://uefi.org/specifications
- https://github.com/util-linux/util-linux/tree/master/libblkid
- https://github.com/util-linux/util-linux/blob/master/libfdisk/src/libfdisk.h.in
- https://github.com/libyal/libmodi
- https://github.com/libyal/libfshfs
