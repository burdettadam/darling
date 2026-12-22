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

## Native adapter milestone

The C++ adapter now lives in the pinned darling-dmg fork. Native and guest
tests exercise the same clean, committed implementation. It uses the public libblkid
API directly (LGPL-2.1-or-later, dynamically linked). It owns its probe and
an independent read-only description of the admitted regular file, preserves
the caller's file position, returns on-disk partition numbers and UTF-8
names, and bounds every returned byte range to the admitted image.

With development files installed (Debian: libblkid-dev and pkg-config):

```sh
python3 tools/disk-image-consolidation/qualify-native.py --dmg-source src/external/darling-dmg
```

On Debian 13 the native test used libblkid 2.41.5, the corresponding upstream
public header, and `-l:libblkid.so.1` because the development package was
not present; the header was not vendored into Darling.
Ten image cases plus six invalid geometry cases passed:
GPT (including sparse slots, HFS+, APFS and Unicode), relocated GPT entries,
backup GPT, 4096-byte logical sectors, bounded/unlinked descriptor, invalid
GPT, APM with both 512 and 2048 byte blocks, out-of-range extent, and an
empty image. The previous eight comparison cases still pass.

An important limitation: libblkid may omit an invalid GPT entry rather than
reject the whole table. The native adapter checks returned ranges, but
does not claim to detect every malformed table. A guest integration must
decide whether partition enumeration is sufficient or strict integrity
validation is required. Do not enable this path by default until that
policy, partition numbering, error behavior and host-to-guest transport
are qualified. It also requires Linux procfs for reopening an independent
descriptor without relying on the original image pathname.

### Next dependency decisions

The upstream libmodi public file-I/O handle interface supports positioned
reads and decoded media size. This is a possible fit behind the existing
Reader abstraction, but the documented format gaps (encrypted, NDIF,
multi-segment UDIF) and the lack of a public resource-fork enumeration API
prevent a wholesale parser replacement. Retain metadata/SLA handling until
a compatible interface is proven. The libfshfs API exposes file identity,
directory enumeration, symlink targets, resource forks and extended
attributes, but explicitly excludes classic HFS, HFS-wrapped HFS+, older
HFS+/HFSX variants and some compression/attribute cases. Qualify only
supported HFS+ subtypes; retain other readers. Neither library was
installed in this environment, so this is source/API evaluation, not
runtime equivalence.

The fork `https://github.com/burdettadam/darling-dmg` has been created.
Initially, missing write access kept the independent host candidate
on this branch. The durable fork delivery section records the resolved pin.

### Raw constructor integration candidate

The original staging patch was against darling-dmg commit
`9d7746732abe719245ecec4e1155fb37e4e5ff22`. It integrates libblkid into the
native standalone raw GPT/APM constructors behind `WITH_NATIVE_BLKID=ON`.
The guest build explicitly rejects that option; a separate opt-in snapshot
bridge is described below. Compressed UDIF split-table constructors and
default guest readers remain unchanged. APFS GPT type
is normalized to the Apple_APFS identifier expected by volume selection.
Sparse GPT slots are omitted; the candidate must not be enabled by default
until partition numbering and malformed-table behavior are qualified.

The eight integrated synthetic cases passed locally via
`qualify-integrated.py`: normal, relocated, backup, 4 KiB GPT, invalid GPT,
out-of-range GPT, and APM with 512/2048-byte blocks. Tests additionally
check partition subreader boundaries and unchanged caller offset.

The free public standard-hosted workflow separately qualifies the full
standalone build and existing guest disk-image regressions. A guest regression
pass does **not** qualify the native backend inside Darling: passing a
guest descriptor to native libblkid is invalid for managed authority files.
The separately qualified snapshot transport below avoids native descriptor
export entirely. That original candidate did not change the production
submodule pin or remove the legacy code.

The temporary integration patch was removed after the equivalent fork
commit was published. Historical qualification logs bind that former patch;
current logs bind the clean gitlink and the complete disk source tree.


### Guest snapshot transport candidate

The optional `WITH_GUEST_BLKID_SNAPSHOT=ON` build is restricted to an
x86_64 Linux host and x86_64 CLI guest. The existing guest FileReader
performs the entire admitted positioned read, using guest fstat and pread;
the host function receives only a bounded byte buffer. It creates a
private close-on-exec, sealed memfd and probes the snapshot with libblkid.
No guest descriptor number, host pathname or authority claim crosses the
ELF wrapper. The single private C ABI returns fixed-width, caller-owned
records; it never exports host pointers or credentials.

This transport supports regular, sector-aligned raw images up to 64 MiB.
Larger or unsupported geometries continue through the legacy reader.
Read/probe failures for eligible images fail closed. The copy is a
partition-discovery snapshot, not immutable semantics for subsequent
volume reads. The bounded copy adds memory and read cost; benchmark it
and qualify strict malformed-table policy and partition identity before
any default change. Compressed UDIF and filesystem readers remain intact.

Qualification so far: prior standalone job
[156595352763](https://github.com/burdettadam/darling/actions/runs/50747116735/job/156595352763)
passed. The new bridge passed eight constructor cases using the Linux ABI,
including write-only denial, bounds and unchanged descriptor position.
The ELF bridge exports only `darling_dmg_probe_snapshot`. The actual
Mach-O qualification runs the same fixtures from both the existing host
path view and a guest-created copy. These tests are not proof of selected
managed-authority lease routing; that needs a selected-authority VM gate.

**Optional build requirements:** on Debian/Ubuntu use the host
`libblkid-dev` and `pkg-config` packages (the native adapter was qualified
on Ubuntu 24.04 and Debian 13; the guest workflow uses Ubuntu 26.04).
After initializing the pinned fork submodule, configure the optional
CMake flag. The default build remains dependency-free with respect to
libblkid. No private Apple code was used; implementation uses the existing
Darling Reader interface, public libblkid and Linux memfd interfaces.

Qualification base synchronized to active sudo work: `work/sudo-managed-exec` at `789af77599202b7fd7108c9a85204bc67d7e8516`. The darling-dmg pin remains unchanged.


### Managed-authority component qualification

Run `bash tools/disk-image-consolidation/qualify-managed.sh src/external/darlingserver src/external/darling-dmg`
from the clean pinned fork. This compiles the exact pinned
DarlingServer authority sources and real snapshot adapter, with no substitute
filesystem implementation. The test uses a seeded read-only authority,
recorded guest permissions, and an admitted object reference; a Reader
performs each bounded read through that reference. It tests positive GPT
partition discovery, the denied object, incomplete reads, and write refusal.
The actual selected runtime lease and Mach-O filesystem RPC routing are
still distinct gates. The test does not attempt to grant authority or
export a native file descriptor.

Qualification run 50751419601 passed the full native suite but stopped
at guest CMake configuration because Darling's default Linux processor
spelling is `x86-64`. Normalize it with the shared architecture helper
before applying the x86_64 guest/host guard. Build failures now print
bounded diagnostic tails and each guest regression has its own bounded log.
Run 50747116735's CLI build passed. The guest regression never reached the
image tests because the startup check invoked the nonexistent /bin/true
(exit 127). Use the installed /bin/sh with a shell builtin instead.

Local Debian authority component results: 7/7 controls passed with the
real DarlingServer pin `ed1f611475295a5c5370e5df075c05d71b33a8f1` and
libblkid 2.41.5; all eight snapshot constructor cases passed again. The
qualification branch incorporates sudo-managed-exec at `b1a02020db717f937084379aeeb7530523e33609`;
both the darling-dmg and DarlingServer pins are unchanged.

Run 50754143440 passed native and real authority-component qualification,
but the guest build failed compiling Linux memfd/seal APIs after inheriting
its parent directory's Darwin compiler flags. The native bridge now builds
in a separate host-only CMake directory; a small native CI fixture applies
Darwin flags to the parent after adding that directory and verifies the ELF
artifact and its single exported ABI symbol. The full guest job also builds
and checks that target before spending time on the remaining CLI build.
The local native compiler and all eight snapshot constructor cases passed
again. Guest execution and selected-authority transport are not yet qualified.
Synchronized to sudo-managed-exec at `9f349c62003bba2309445a0628d00c70d38ad9c3`;
both dependency pins remain unchanged.

Run 50757087638 confirmed the host isolation fix: the full CLI build and
native suite passed, all 16 actual Mach-O raw-partition cases passed (host
path and guest copy), and attachment/detachment and license regressions
passed. Volume xattr tests failed because getfattr was not installed.
Install the runner's attr package, check getfattr before the build, and
repeat the complete guest gate. This is not yet selected-authority proof.

The standalone probe prototype was byte-identical to the staged adapter.
Remove both duplicate prototype source files; native qualification now
compiles the real staged source instead. The original GPT/APM readers
are still necessary for unsupported sizes, geometries and build targets.

Synchronized candidate to sudo-managed-exec at c5a37f7247568bd52b5b00134bd4e226754ec7dc; both disk-image dependency pins are unchanged.


### Qualification and selected runtime follow-up

Run 50823168521 completed both native and guest jobs successfully, including
the previously blocked volume xattr suite and all 16 guest partition cases.
The qualified opt-in candidate d095623e2ef9575db10d37ffab758968b28a99ae is
already an ancestor of active sudo-managed-exec.

The selected Linux 7.3 VM fixture now checks the FileReader descriptor
contract on the existing read-only managed file: F_DUPFD_CLOEXEC, fstat
identity, complete bounded positioned read with independently authored bytes,
unchanged shared cursor, EOF, refusal of writes and descriptor retirement.
Its exact receipt requires snapshot_pread=1. This is a selected runtime
transport prerequisite, not an end-to-end disk image parser result. The
minimal selected Mach-O payload does not include the disk-image library,
C++ runtime and host ELF wrapper; packaging and exercising those together
on a selected image is a separate gate. Keep the adapter opt-in and do not
remove the fallback parser based on the transport-only result.


Run 50837192574 passed the selected descriptor prerequisite in the real
Linux 7.3 VM (snapshot_pread=1 and regular_file_read_qualified=true).
Active sudo-managed-exec already contains that selected test and passed
its independent run 50837706829. Run 50832145452 also passed ordinary guest
disk-image regressions; neither establishes full selected parser execution.

The actual guest parser qualification executable now supports a read-only
image input without a successful writable open, verifies write refusal,
invokes guestPartitionMap directly (no legacy fallback), and compares the
constructor rows. The local Linux ABI test passes all 16 cases, including
eight read-only fixtures. The full CLI workflow adds the guest-created
read-only copy for each case and records the signed Mach-O parser, its
private dylib, the generated ELF wrapper, and host bridge imports and
hashes as the first selected-payload packaging evidence. These receipts
do not authorize any new runtime library, privilege or default change.
At that qualification checkpoint, the fork write attempt returned HTTP 403;
the durable fork delivery section records how it was subsequently resolved.

Run 50852787840 passed both jobs and all 24 direct guest parser cases,
including a guest-created read-only copy for each fixture. This evidence
has been integrated into the active sudo replacement branch at 3aea4d53.

The installed parser inventory now reuses the sudo delivery Mach-O resolver
and the native Server host dependency inventory. It binds the parser,
resolved guest dependencies and confined symlink aliases, the exact
newly built host bridge and its native library closure to the source and
adapter patch. Unresolved guest imports are recorded as packaging blockers;
they cannot be treated as a complete closure. The inventory is printed in
the guest qualification job's log and does not authorize execution or
change the selected VM's runtime packaging or the adapter default.

### Selected-generation parser inputs

The selected fixture author can now supply three 128 KiB, immutable disk
images per generation: valid GPT, valid APM, and a deliberately invalid GPT.
The author reuses the existing independent format constructors, with
generation-distinct names and digests. Expected rows, exit status and
diagnostics are independently declared; results from the other generation
and generic startup failures are rejected. The authority fixture's existing
object accounting includes all added files and content identities. The
source-bound VM inventory includes the two fixture source files.

The new fixture profile is **not selected by any runtime binding yet**. No
existing authority profile, default, or permission is changed. The native
snapshot qualification passed all 28 cases (the original 16 and 12 new
selected-corpus routes); all six direct read-only calls matched exact rows or
the expected parser rejection. The three new local authoring/receipt tests
and 17 existing fixture tests passed. The normal CLI qualification will
exercise the same bytes through each existing guest route.

Next: close the installed dependency inventory, publish the qualified patch
to the pinned disk submodule, then add an explicit selected build and
execution binding for these inputs. Do not enable the adapter or remove
legacy readers based on these local tests.


### Unadmitted parser payload staging

The inventory's optional `--stage` mode stages only a complete measured
guest closure and the separately inspected native ELF bridge and library
closure into a fresh private directory. It copies exact bounded files,
recreates only the observed guest symlink chain after copying the real
files, re-inspects the resulting guest closure, and verifies each native
copy against its digest. Missing, changed or conflicting source files,
unresolved imports, an existing destination or an incomplete native
closure refuse staging. Failure removes the newly created partial tree.
The hosted native job also tests the actual compiled host bridge against
the protected Linux system libraries. The guest job stages after the
existing parser regressions. Neither operation admits files to the
selected authority or changes the selected VM, parser default or fallback.

Run 50862267358 passed post-merge native and guest regression coverage. Run
50863306943 passed with a complete guest dependency inventory. Run
50866108942 passed all 17 inventory and staging controls and the full guest
qualification workflow. Its staging receipt binds 52 guest files (24,564,768
bytes) and 7 native files (6,831,696 bytes). Selected runtime execution remains
unqualified, so adapter activation and fallback removal remain gated.

### Same-build selected-shaped runtime preflight

The next gate joins the installed guest parser's measured closure to the
freshly built and installed mldr from the same CLI build. It reuses the
existing initial-Mach-O loader packager, including its fixed ELF interpreter
and RPATH, and validates the resulting guest tree with the existing runtime
manifest contract. The native library closures are combined by load name and
exact source identity, size and digest; conflicts and missing libraries
refuse staging. Neither the parser nor the bridge can be substituted by a
different built artifact.

The staged native lookup is tested with the existing mldr host wrapper
lookup, the staged ELF loader and the staged library directory. An actual
mapped-library check rejects resolution outside that directory. The local
bridge lookup and ABI refusal passed; deliberately removing the staged
libblkid correctly refused the host fallback. Eight local packaging controls
passed. Real same-build CLI packaging is covered by the subsequent hosted
guest job. This preflight still does not admit the joined payload, bind the
selected execution profile, or qualify the parser under managed authority.


### Durable fork delivery

The connector access issue was resolved on 2026-12-21. The fork branch
`work/disk-image-consolidation` now contains
`d9f37b243bbf01e68504d585444d9b6538a133ff`. Its tree
`9aa1143f363748fc086c33c9ece0028f4f201929` is exactly the tree obtained
by applying the previously qualified adapter patch to the old
`9d7746732abe719245ecec4e1155fb37e4e5ff22` gitlink. The main repository
selects the fork explicitly, pins that commit and no longer applies
or maintains a duplicate patch. Dependency receipts require a clean
checkout matching the actual gitlink and include its commit and tree.
This makes the parser eligible for the initial-Mach-O clean source
inventory without bypassing repository checks. The opt-in setting and
legacy compatibility fallbacks remain unchanged pending selected parser
runtime qualification.

Run 50879049706 (#16) completed both jobs, including the same-build
selected-shaped payload (62 manifest entries; 29,894,937 guest bytes and
7 native files, 6,831,696 bytes). Actual staged bridge lookup and the
missing-libblkid rejection passed. The receipt still explicitly denies
selected-authority execution qualification.

Run 50886486697 (#17) passed native qualification on the committed fork,
but recursive guest checkout failed because the original relative APFS
URL resolved against the new fork account. The fork follow-up
`31ee3f5a413d736145c7afffc10d23eeb78df1e4` selects the public canonical
Darling APFS repository at the unchanged gitlink
`34d487b20f50eac5728d24db240c38094124106c`. No parser source or fallback
behavior changed. Requalify this clean recursive pin before admission.

### In-process selected caller preparation

Run 50890608564 (#18) passed standalone native qualification and the clean
recursive guest checkout. At publication the matched guest build was pending.
The next candidate builds a separate opt-in, noninstalled Mach-O
`guest-dmg-selected-caller`, links the actual parser and bridge into the
existing path-query policy caller, signs it, inventories its direct imports,
and preflights its same-build runtime closure. The ordinary guest suite now
also runs the generation A and B corpora in a single parser process, checking
canonical exact output and rejection diagnostics. The receipt observer and
native stream validator independently check the same bounded transcript and
bind it to the native stream byte count and hash. Six local receipt controls
and both native snapshot corpora passed. The linked caller, profile admission,
and selected runtime are not yet qualified. This candidate does not enable the
adapter by default or remove required compatibility fallback paths.

### Selected-authority admission and independent generation gates

Run 50890608564 (#18) completed native and real Mach-O guest qualification,
including the repaired clean recursive checkout and runtime preflight.
Run 50892308701 (#19) also completed its native job; the matched guest job
was underway when the next candidate was prepared.

The initial-Mach-O builder now has an explicit `--disk-image-generation a|b`
profile layered on the existing path-query configuration. Each profile
builds the noninstalled caller as an unsigned image, signs a copy with the
source-built signer, and derives an independently tampered control. The
packager measures the caller's exact Mach-O dependency closure and the
same-build native ELF bridge, without admitting a wider CLI runtime.
The shared native runtime requires the exact measured bridge, libblkid and
the distinct bridge dependency inspection. The VM keeps the existing
signed-image decision, authority lease, selected generation policy and
garbage collection observations. Both A and B runs bind their own corpus
and expectation; unsigned and tampered callers must report no disk output.

The exact approved disk branch/workflow gate now schedules the independent
A/B profiles on public standard hosted runners, requires a fresh selected
VM and refuses a generation different from the core receipt. An extra
workflow step checks both the actual native execution receipt and its
source binding. No generic selected-fork pass can substitute for this test.
Local contract tests passed (143 initial-Mach-O, 112 VM including one
skip, 99 startup, six parser corpus controls). These tests do not establish
actual selected execution, which must pass both hosted generation lanes.
The adapter remains opt-in, and required legacy compatibility paths remain.


### Default activation in the supported source-build profile

New native Linux x86_64 builds with exactly the x86_64 guest slice, CLI
enabled, and both native and Mach-O components built together use the
snapshot adapter by default. Existing CMake caches retain an explicit
OFF; reconfigure with `-UWITH_GUEST_BLKID_SNAPSHOT` to adopt the new
default. `-DWITH_GUEST_BLKID_SNAPSHOT=OFF` remains an opt-out. Split
Debian/RPM packaging, cross builds, universal builds, and imported or
skipped darling-dmg units remain off. They cannot assemble the matched
bridge and guest parser with this configuration. The guest qualification
workflow now verifies the default instead of explicitly enabling it.
Native and guest adapter rows share the same GPT type translation.
The legacy reader paths remain necessary for compressed, oversized or
otherwise unsupported inputs. Selected-authority generations still
require their independent runtime receipts; default activation is not
itself evidence that either lane has passed.

### Default guest qualification and selected startup fixture

Run [22](https://github.com/burdettadam/darling/actions/runs/50901562344)
passed both native and real Mach-O guest jobs at
`b005f652599d69f466cd779b89f9fcbdd10b697f`, including the clean
recursive pin, implicit adapter default, guest parser regressions, measured
runtime closure, and loader preflight.

Both generation lanes of run
[413](https://github.com/burdettadam/darling/actions/runs/50897770357)
built the core and passed the native message queue contracts, but the VM
stopped in the startup fixture before parser execution. The fixture had
three additional external disk objects per generation; the preexisting
object partition allowed only the one unique data witness. The updated
check requires the exact authored disk corpus and bounded external object
size inventory. GC observes every generation-specific object, including
when the selected and preserved generation roles swap. Other profiles
still require exactly one unique data witness. No runtime gate is bypassed.
The active sudo branch now schedules both disk lanes with the explicit
disk-selected marker and retains the fresh VM and exact generation checks.

Run [171](https://github.com/burdettadam/darling/actions/runs/50899954812)
failed independent credential/entry, authentication and delivery contracts.
The active branch has since incorporated the Server completion fix that
passed returning-exec [424](https://github.com/burdettadam/darling/actions/runs/50909071851);
full sudo acceptance [183](https://github.com/burdettadam/darling/actions/runs/50913077070)
is pending. These are independent acceptance gates; the guest pass and
fixture correction do not establish selected runtime or full sudo acceptance.

### Follow-up: selected caller transport and diagnostic controls

Run [430](https://github.com/burdettadam/darling/actions/runs/50914153244)
passed the repaired startup and Server startup prerequisites in both disk
generations but failed before initial Mach-O completion. The next
[qualification](https://github.com/burdettadam/darling/actions/runs/50919802230)
reached the parser in generation A, with a read-only descriptor control
returning status 6; generation B stopped at the selected metadata check.
The active branch at
`c27d53f38caf547fb8e8633192bc4a3eef9e2fff` includes the assembly and
generation-specific receipt fixes and the XNU plain-write-open refusal
correction. [Run 435](https://github.com/burdettadam/darling/actions/runs/50926383211)
is qualifying both lanes with the existing acceptance criteria.

The parser qualification harness now distinguishes unexpected read-only
open and write outcomes, retaining the exact successful and malformed
image transcripts. Local native and snapshot tests include missing-path
diagnostics, an independently writable-object refusal with no byte
mutation, and preservation of the other two parser results after a source
failure. These are diagnostic/test-only changes, not new selected runtime
qualification, and no additional hosted build is needed while run 435 is
in progress. The independent integrated sudo acceptance gate remains open.


### Selected-authority runtime result (2026-12-21)

[Run 435](https://github.com/burdettadam/darling/actions/runs/50926383211)
completed successfully on exact parent commit
`c27d53f38caf547fb8e8633192bc4a3eef9e2fff`. Both independent generation
jobs ran the fixed VM and passed the separate exact selected disk parser
result verification. The native execution receipts recorded completed
status, successful authority and startup joins, and qualified initial
Mach-O execution. The report identities were:

| Generation | Native report SHA-256 | Bytes |
| --- | --- | ---: |
| A | `9a48dd89b7e2252e72a09dd850f17b9591273e0de26896c66998a8c52ea5d763` | 258619 |
| B | `328a272de7176f90e3146c71f4ea2a2d864cfca8ba020563df7f490286f625e8` | 258550 |

This closes the selected parser runtime gate for that candidate. Together
with guest run 22, it validates the existing default-on adapter in the
supported matched x86_64 source-build profile. It does not establish
general guest execution, production backing, package lifecycle or full
sudo qualification. Compressed images, oversized inputs and unsupported
geometries still require the compatible legacy reader paths; deleting
those paths would exceed the proven replacement scope.

[Integrated sudo run 193](https://github.com/burdettadam/darling/actions/runs/50928417673)
failed the guest ownership and execution identity contracts and downstream
authentication/delivery checks despite passing the host and sudo recipe
tests. [Run 195](https://github.com/burdettadam/darling/actions/runs/50928737965)
also failed integrated acceptance. The newer active branch has independent
Server startup/source continuity, XNU and credential work after run 435.
Requalify both disk generation lanes and run full integrated acceptance
on the same newer candidate before declaring combined validation complete.
Neither selected-parser success nor isolated ownership tests substitute for
the integrated acceptance gate. All qualification remains limited to
public, standard GitHub-hosted runners.

The final workflow verifier now reuses the independently authored transcript
validator instead of trusting a qualification flag and the parser row count.
Six synthetic host controls cover the two exact expected generations,
missing or false VM joins, incomplete/reordered cases, unexpected refusal
output, malformed and cross-generation transcripts. Both actual signed
transcripts retained in run 435's native log excerpts were independently
revalidated against their respective declarations (three expected outcomes
per generation, including the authored rejection). The local transcript
check is not a replay of the entire native receipt or another guest run.
The existing combined candidate jobs remain in progress; this verifier
change does not modify runtime behavior or acceptance requirements.

### Combined candidate requalification

[Run 444](https://github.com/burdettadam/darling/actions/runs/50949880680)
passed both exact selected disk generation jobs at
`a3e7e00c0985f0f5e01b06f0100d59ec84cf60fc`. Both ran the fixed guest VM
and the separate parser result verification.

| Generation | Native report SHA-256 | Bytes |
| --- | --- | ---: |
| A | `229ce159eaf54538ac68f2da97365a9a3a0b78723b7a3e86d937cb4b45a4daa0` | 258642 |
| B | `3b0b8c1625d71c345bc64a06558d922a28798887ec5bd963da7971b4207bd60b` | 258531 |

The six current synthetic selected receipt controls pass locally, and
both actual signed transcripts recovered from the run 444 native log
excerpts match their independently authored generation declarations.
This is transcript revalidation, not a replay of the full native
receipts, and not a VM run on later Server pins.

[Full acceptance 202](https://github.com/burdettadam/darling/actions/runs/50949880661)
and [203](https://github.com/burdettadam/darling/actions/runs/50950736186)
failed the independent execution identity, persistent ownership and
downstream authentication and delivery tests. The explicit indexed
startup profile and its launcher/receipt controls are subsequent work.
A default legacy-prefix run does not qualify that profile. The indexed
lower's stopped-prefix read-only observation now binds both the
installation and its fixture through held descriptors, refuses a
different mount or replacement during the observation, and rechecks
the exact named objects. The 21 focused backing controls and three indexed-startup orchestration controls passed locally;
this neither enables an indexed prefix by default nor replaces actual
guest ownership, set-ID, authentication or delivery acceptance.

[Full integration 205](https://github.com/burdettadam/darling/actions/runs/50960030726)
is exercising the explicit indexed profile from the first primitive-suite
startup on `05de476b717fd1ea2d7a5ff576441a59795817c7`. Preserve that
in-progress run; this follow-up does not start another expensive full
build before its result. The held-descriptor hardening also applies
to its subsequent mounted-lower checks. Run 205 precedes that hardening,
so its result must be attributed to its exact candidate.
