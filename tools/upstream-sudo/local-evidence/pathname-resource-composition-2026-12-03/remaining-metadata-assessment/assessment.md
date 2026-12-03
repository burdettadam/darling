# Remaining normal-image metadata — read-only assessment

**These are projections against the actual c91f648 installation, pending the new exact-source stage.** No source or remote reference was changed.

## Coverage

| State | Authored paths | Remaining paths |
| --- | ---: | ---: |
| Historical actual stage | 678 | 11,169 |
| Add published terminfo/MIG policy | 3,451 | 8,396 |
| Add six reviewed resource families | 9,637 | 2,210 |
| Correct three shared manual parents | 9,640 | 2,207 |
| Planned next static batch | 10,138 | 1,709 |

The historical stage has 11,847 paths. Exact set subtraction found no resource outputs absent from that stage and no overlap with the 2,773-path terminfo/MIG addition. Before the three-parent correction, the remaining set contains 1,770 files, 157 directories and 283 symlinks.

## Finding resolved by the reviewed amendment

`usr/share/man/man3`, `usr/share/man/man5` and `usr/share/man/man7` were treated as existing shared owners by the new resource inventories, but had no real declaration. The bounded fixture created them independently, concealing this integration gap. The actual owner is the shared directory list in `src/launchd/CMakeLists.txt`, which already owns `usr/share/man`, `man1` and `man8` in core. Extend that list with explicit 0:0/0755 declarations and install rules, and make the resource fixture consume the actual owner. Do not change the unrelated root base-layout list.

All other named existing ancestors across the six resource families, terminfo and MIG were checked and are already declared. The amendment is now implemented and independently reviewed: all 13 files match `freeze-manifest-v2.json` (SHA256 `d32a1dbcf3e32cff06b43a1e95132ec1dc1f8f9c775a3e0aaf5029561f54c1d2`). The affected resource tests pass 9/9, declaration tests pass 71/71, and the previous-owner control fails exactly one assertion for missing `man3`. Each run records 17 stable source hashes. The new exact-source normal stage remains pending.

## Next implementable batch: 498 paths

| Family | Paths | Producer | Component |
| --- | ---: | --- | --- |
| DirectoryServices static tree | 266 | `src/external/files/CMakeLists.txt` System copy | system |
| liblzma installed data | 62 | `src/external/liblzma/CMakeLists.txt` usr copy | system |
| Calendar data and empty directories | 61 | `src/external/misc_cmds/CMakeLists.txt` | cli |
| libpcap manuals | 58 | `src/external/libpcap/CMakeLists.txt` `.3pcap` glob | cli |
| PCRE manuals | 51 | `src/external/pcre/CMakeLists.txt` explicit manual lists | cli |

Proposed explicit policy is 0:0, directory 0755, regular data 0644 and literal links 0777. This selection has 23 directories, 459 regular data files and 16 symlinks, with no executable or dylib outputs. Preserve the DirectoryServices Makefile/`*.py` exclusions; the two literal empty calendar directories; and all sixteen liblzma manual links. The liblzma family shares `usr/share/doc`, currently authored by groff's CLI family, so its common-parent owner must be handled deliberately.

Exact selected module pins, verified against the canonical root gitlinks and clean hydrated checkouts:

- `files`: `1c45a50ae0d6ca5bbb8b01d2b588f52bc0e39263`; subtree `System` = `a284660601ff7b77eead05fec6dd7e4fd4e19602`.
- `liblzma`: `9f53b9bcc4c8abf5d5a439d0bd21c34a62fb937f`; subtree `usr` = `23bf174422f601d6b25b2067727e09141f2ea805`.
- `misc_cmds`: `85b24ec0e2625d75e7ee75b597b9134a49d18b1f`; subtree `calendar/calendars` = `9441923e26812d9bbcac4e41915863e9bb84ba1c`.
- `libpcap`: `bd2c4e2e4abfee596fb88a25082db5ddda60f490`; subtree `libpcap` = `8ef975eff62297abcba0c4c1711af707d28c6d29`.
- `pcre`: `6f67e33869a2b08da9465034c41e64e16fc7faf9`; subtree `pcre/doc` = `b4de8a80beaefd1d3a3032acadb60d4212131b5d`.

## Later coherent families

The largest remaining prefixes after the three-parent correction are manuals (576), OpenSSL (305), DirectoryServices (266), calendar data (61), User Template (53), Swift (43) and zsh modules (40).

OpenSSL needs a distinct generated-output treatment: 147 source certificate files produce 147 subject-hash aliases, while its broader hierarchy includes helper scripts and a private directory. `Certificates.bundle` adds another 13 undeclared outputs outside that prefix. Do not assign one data-file mode to the entire hierarchy. The certificate producer pin is `1606a45e245632c756774b1917d3f7553702e9b4`.

User Template has 39 directories and 14 data files at pin `5f8cca97aa03ff9290d6ccc0a4d185aa1a913875`. Its producer copies `Non_localized/` and excludes `.gitignore`; paths with spaces and `.localized` files are meaningful. Future directory policy must be authored explicitly.

The remaining binaries and libraries need existing-target identity guards, distinct executable/library policy and actual staged readback. There are also 183 unresolved producer attributions and two still-ambiguous paths (`private/etc/pam.d` and `usr/bin/gzip`) in the pre-amendment projection; those are not invitations to infer metadata from native stat.

The machine-readable assessment contains the exact census hashes, inventory hashes, family counts, source pins, subtree IDs and producer locations. No guest, runtime, whole-image or sudo acceptance is claimed.
