# Normal CLI build checkpoint at root 1d8f70d

This closed checkpoint includes only completed observations through the cutoff in `summary.json`. The isolated root is `1d8f70db98ef1e72ac9ec40d46254a84f951a5f6`, server is `72313679a4577ad48d40ca9fcd19a45e1035b99c`, and XNU is `59c72a5cbc6a9e666aa321ad0177ed15878c06eb`. All 143 selected repository heads and working states were rechecked when sealing the package. These selected pins do not prove complete transitive source or installed-image closure.

## Completed evidence

| Full attempt | First actual failure | Correction and actual target result |
| --- | --- | --- |
| 1, 2.877 s | Missing architecture/byte_order.h | Hydrated exact architecture header-provider pin; unchanged darling-coredump target passed in 1.829 s. |
| 2, 5.009 s | Relocated Bison sought absent host m4sugar data | Set scratch BISON_PKGDATADIR and M4 to existing private tools/data; configure 9 and actual migcom generation/compile/link passed. |
| 3, 81.192 s | ICU compressed input was an LFS pointer | Fetched the declared exact payload, verified 8,351,200 bytes and SHA-256, checked xz, and built icu_data successfully. |
| 4, 92.996 s | Missing dyld/VersionMap.h | Hydrated exact AvailabilityVersions provider; the tracked generated header resolved through the existing SDK link and unchanged system_dyld_obj passed in 11.446 s. |

The full attempts stop on their first concrete failure. Their receipts, resource samples and first-error contexts are included. Full raw logs remain at the recorded scratch paths and their byte counts and SHA-256 digests are preserved in `summary.json`; these are omitted from the compact package. Target validation logs, source hydration receipts, source census, tool relocation evidence and verified LFS receipts are included. No full build is successful at this cutoff. Attempt 5 is outside this package and had not started when it was sealed.

## Source and configuration accounting

The scoped bsdln libbsd dependency fix was validated against the actual predecessor failure before the 1d8 publication and is included as historical provenance. There are no further production source edits in this lane. Configure 8 is the first clean 1d8 configuration; configure 9 adds relocated Bison/M4 environment only. The failed first source switch and configure 7 are retained: configure 7 ran on a42 plus the previously validated bsdln overlay and must not be treated as 1d8 evidence.

The profile is CLI, x86_64, Release, Swift toolchain off, Metal off, install prefix /usr, with no installation. Private native tools are used alongside the existing host OpenSSL library selected by configure. No blanket Linux header search path was added to Mach-O compilation.

## Payload and inventory limits

The corrected LFS audit found 40 verified payloads (ICU plus 39 Swift files) and one legitimate tracked Swift symlink, with no remaining pointers or mismatches in its materialized scope. The original erroneous symlink classification is preserved alongside the Git-mode-aware correction. The later AvailabilityVersions provider has no LFS filters. Swift toolchain off does not omit these prebuilt runtime/overlay system install inputs. Their hashes were verified without inspecting, disassembling, or executing their implementation.

The configure-time inventory summary is historical: 1,210 targets, 1,208 default-all targets and 2,321 explicit install entries. Full generated inventory and the File API archive remain separately preserved and hashed. These are planned rules, not a completed installed namespace. Actual final image size, staging peak and whole-image authority bounds remain unmeasured. No installation, guest run, runtime activation or production qualification is claimed.
