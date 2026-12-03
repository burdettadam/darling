# Open descriptions, finite image capacity and runtime resources — 3 December 2026

**The composed host cohort passes 56/56 drivers and 76/76 acceptance controls,
with all 3,977 scoped source inputs unchanged. The sudo replacement remains
NOT_QUALIFIED.** This batch joins internal regular-file descriptions, bounded
whole-image capacity, shared immutable native object pins, and explicit
terminfo/MIG installation metadata. It does not activate public filesystem
requests or establish a new guest result.

The source during the combined execution was root
`c91f648f8e7427407c8f36ced06da10fe126c350` plus the manifested root changes,
server `e71d4d8961414a502c8034f5d9ea3185465753c5` plus the composed server
changes, and unchanged XNU `59c72a5cbc6a9e666aa321ad0177ed15878c06eb`.
Publication composes those exact tested bytes; the later published revisions
were not the checked-out HEADs during these runs.

The server is published as
[`769103c4834a25f42d2e36be0c8b385f57f9b923`](https://github.com/burdettadam/darlingserver/commit/769103c4834a25f42d2e36be0c8b385f57f9b923),
tree `a5b70cea02377ec0be36319d38b3737e163cad20`, with parent `e71d4d8`.
The [publication receipt](local-evidence/open-description-capacity-publication-2026-12-03/publication.json)
records exact tree/parent checks, conditional ref update and ref readback.

## Evidence and exact scope

| Gate | Result | Meaning |
| --- | --- | --- |
| Complete focused host cohort | 56/56 drivers, 205.206 seconds | All selected metadata, filesystem, exec and package drivers passed; 3,977 source inputs unchanged |
| Acceptance driver | 76/76, 4.211 seconds | Required registration and receipt checks passed; 186 unique host names now required |
| Focused regular-file description driver | 218/218 ordinary and 218/218 ASan/UBSan | Shared cursor, append, counted progress and Process admission controls passed |
| Final isolated image-authority sanitizer driver | 57/57 Python cases, 52.273 seconds | Actual publication, shared pins, close/resume and finite image bounds passed |
| Runtime-resource metadata driver | 7/7 focused methods | Actual ncurses producer/data and native MIG target/install fixtures passed |
| Preserved original declaration subset | 4/4 | Existing CLT and copy/environment controls passed unchanged |
| Actual composed Clang 19 target gate | 5/5 CTests | Process, open description, image authority, records and account targets compiled with actual CMake definitions |
| Composed production translation units | 7/7, 18.203 seconds | Normal compiler flags and actual headers; 51 non-system dependencies captured beforehand and unchanged |

The composed CMake gate used two build jobs. Configure, build and CTest took
1.119, 37.681 and 9.200 seconds respectively. Its exact inputs and the subsequent
production translation-unit gate have separate records under
[`open-description-composed-2026-12-03`](local-evidence/open-description-composed-2026-12-03/README.md).
These focused targets are not a new full normal build or a guest execution.

The combined cohort ran from 19:26:24.773 through 19:29:49.979 UTC. Its report
SHA-256 is `1e0c2518fe21b1b9f59ff284c6c93a61ed3df20876056f4563b071530d2cdd80`.
The before/after source manifests have the same SHA-256,
`ba6815f824cc0a3977c7c174067f78d79946ca6da2b978b3c50361a6bc1f561d`.
The source scope contains 331 root, 339 server, 59 cctools, 2,690 ncurses and
558 XNU files. The acceptance execution independently bound the same scope.

The [composition evidence](local-evidence/open-capacity-runtime-composition-2026-12-03/README.md)
retains exact commands, selected environments, tools, complete logs, manifests,
and the three-way composition inputs. The independent units retain their own
source bindings and outcomes. A passing later composition does not relabel an
earlier failure or a source-unstable run as passing.

## Internal regular-file descriptions

The Process-owned filesystem interface now separates an open description from
an individual managed handle. A regular-file description retains the exact
authority and data grant, an access mode, a shared cursor, an append status flag,
and its own mutex. Separate opens receive separate descriptions. Duplicated
handles share one description and therefore share offset and status changes.
The close-on-exec flag belongs to each handle; an internal duplicate starts with
that flag clear. Directory handles retain their existing path-anchor role.

Sequential read and write operations use the shared cursor. Positional reads
and writes preserve that cursor and ignore the description's append flag.
Checked seek supports the beginning, current cursor and current end of file;
negative positions, arithmetic overflow and the `INT64_MIN` boundary refuse
without changing the cursor. Seeking beyond EOF does not grow the file.

Writes now retain truthful progress through later accounting failures. A
counted outcome records the requested and transferred bytes, selected offset,
whether native I/O was attempted, the resulting error, record-publication
status and the authority phase observed while still locked. A positive short
native write remains a short write; the operation does not silently write the
remainder. Only an interrupted native call with no progress is retried. Any
positive native progress advances a sequential cursor, even if later sync,
allocation or record publication fails and poisons the authority.

Append chooses EOF and performs the native write and record update within the
same authority critical section. This serializes append across independent
descriptions and aliases. It never sets native `O_APPEND` on a retained object
descriptor. The existing one-MiB transfer bound remains explicit.

Description allocation and shared ownership are prepared before a creation can
change the namespace. Process/Thread admission still samples coherent current
credentials, umask and retained path state. Credential waits and native I/O
occur outside the Process/Thread admission locks. A post-I/O publication check
still prevents a stale task or replaced attachment from acquiring a handle.
Retirement of native references happens after those locks are released.

The [description evidence](local-evidence/open-description-2026-12-03/README.md)
includes the 218-control ordinary and sanitizer observations, the prior
authority/record/path regressions, actual Clang target evidence, exact candidate
versions and independent parent review. Its earlier six-production-unit gate
is bound to the pre-capacity source. The later composed gate has a separate
source binding.

One early run printed 200 passing controls while the publisher and its imported
payload helper changed concurrently. It remains source-unstable evidence; both
input versions are preserved. A later stable 218-control run supplies the
ordinary result. An initial direct launch of a nonexecutable tracked shell
runner failed before any test ran; invoking that unchanged runner through `sh`
then passed. Neither event was hidden by changing a test expectation.

LeakSanitizer printed the 218 behavioral passes and then failed at runtime exit.
A separate minimal allocation/free/thread program reproduced the same fatal
runtime condition. The accepted run keeps AddressSanitizer and
UndefinedBehaviorSanitizer enabled with fatal errors and disables leak scanning
only. There is **no successful LeakSanitizer qualification** in this record.

These are internal component interfaces. No public FD number allocation,
authenticated RPC routing, startup attachment, native FD export, or actual
fork/exec inheritance is activated. Inspectable in-memory description status
after an authority failure does not restore access to data.

## Finite capacity and exact shared pins

The actual normal CLI stage contains 11,847 nonroot paths and 11,848 unique
objects including the root. The earlier 4,096-entry producer and 1,024-object
authority limits cannot represent it. This batch selects explicit finite limits
through the producer, reader, authority and record format:

| Bound | New limit |
| --- | ---: |
| Nonroot declaration/namespace entries | 16,384 |
| Authority records, including the root | 16,385 |
| Namespace edges | 16,384 |
| Encoded authority record bytes | 32 MiB |
| Alias groups | 8,192 |
| Alias members in aggregate and per group | 16,384 |

Other independent limits remain unchanged, including 4,096 store names,
128 catalogs, 64 MiB of declaration bytes, 32 KiB of manifest bytes, bounded
relative paths/depth, one GiB per payload and 16 GiB of payloads in total. The
record encoding fields do not change; small V1/V2/V3 encodings retain their
existing representation. An older bounded reader refuses a larger graph.

Increasing parser bounds alone would duplicate thousands of native descriptor
references. The typed read-only generation now retains shared immutable
`Object` owners. Its authority receives the aligned full captured keys and
object pins after the existing manifest, identity-profile and resume checks.
The authority still performs an actual native key capture for each object and
requires the full key, mount and held device/inode/type to match before sharing
that pin. An unknown or substituted object refuses with `ESTALE`.

Only typed read-only construction/resume supplies these pins. Generic mutable
development authorities keep their owned descriptors. The retained generation
callback and full-input revalidation remain in place. There is no lazy or
partial-capture fallback, and actual `EMFILE`/`ENFILE` still refuses the entire
candidate. A larger finite graph bound is not a promise that every host has
enough descriptor capacity.

The corrected shared-pin control uses an actual 607-entry published image and
leaves only 47 descriptors of headroom after image capture. The exact old
production source passes three controls and fails authority construction; the
candidate constructs, reads after releasing the original wrapper, closes,
resumes and retires its descriptors. A second actual 12,288-entry image exercises
the same publication-to-reader-to-authority-to-checkpoint path with 47 remaining
descriptors. That reader holds 12,304 descriptors versus an initial five.

The maximum-width record test creates 16,385 objects and 16,384 edges with
256-byte native keys and 255-byte names. It produces **19,890,962 encoded
bytes**, round-trips canonically and writes/reads the actual private Store.
An extra object, extra edge, or 32-MiB-plus-one input still refuses and preserves
caller outputs. Exact old production with the new tests passes 75/77 record
controls; both new capacity assertions fail. The corrected record suite passes
83 records, two account, 124 authority, 30 path and one independent-resume child
control under ASan/UBSan.

### Independent findings and corrected controls

Independent review found that successful close initially cleared nodes and the
generation callback but retained the new pin map until the closed wrapper was
destroyed. New assertions reproduced two failures each for the 607- and
12,288-entry images. Confirmed close now also clears that map immediately.
Failure and indeterminate-publication paths preserve their original retention
behavior. The final sanitizer suite includes both immediate close and resumed
close checks.

Review also found a duplicated `filesystem-object.cpp` link input in the shell
Process runner. The redundant addition was removed, preserving the existing
occurrence. This is a static finding with exact preimages; no failing execution
is invented. The corresponding CMake dependency list also contains one input.

A further control substitutes an actual nonaliased payload after all nine
expected native keys have been captured. The replacement has copied bytes but
a different inode. The hook forwards the native return and errno unchanged;
no successful native identity is fabricated. The replacement is observed at
successful capture 13. The candidate stops there, returns `ESTALE`, leaves the
output/checkpoint unchanged and balances descriptors: **6/6 controls**. Exact
old production continues to capture 20 before a later refusal and therefore
fails the new early-stop assertion: **5/6 controls**.

The [capacity checkpoint](local-evidence/image-capacity-2026-12-03/README.md)
preserves all of these executed failures, corrected results and source
reconstructions. Earlier receipts omitted an indirectly imported payload helper
from their source scope and a sanitizer selector from their environment
dictionary. Their narrower scope is explicitly retained. The final 57-case
ASan/UBSan gate includes both and has stable inputs; the combined 3,977-input
cohort is separately complete for its declared scope.

## Terminfo and generated MIG installation policy

The new metadata unit authors **2,773 additional selected paths**:

| Family | Paths | Explicit guest policy and selection |
| --- | ---: | --- |
| Committed terminfo resources | 2,727: 43 directories, 2,684 files | Guest 0:0; directories 0755, files 0644; `core` |
| Generated MIG libraries | 45 files and one directory | Guest 0:0/0755; actual existing target components preserved |

Terminfo comes from ncurses commit
`8aab5f656c0f7a655180a4a4090d560d4e4f1b5d`, selected tree
`db9980792851ac2ea6438c70eeb7ebcc20c91478`. A fixed checked-in inventory binds
every selected kind/path, digest and Git blob. Its verifier reconstructs that
selected Git tree and checks actual source content and the exact known names.
It therefore works in a source archive without requiring a Git executable.
Checks run during configure and before the unchanged native directory install.
The configured inventory/verifier identities are retained. Unexpected names,
types or changed bytes refuse; native modes never provide guest policy.

MIG declarations are made inside the actual target-creation branch of `mig()`.
They follow the selected `${bareName}_xtrace_mig` output and its literal dylib
name. Current normal selection produces 32 `core`, 11 `cli_gui_common`, one
`system` and one `cli` library. The shared directory belongs to `core`.
Repeated calls, no-xtrace selections, components and multiarch suffixes retain
their existing behavior. A final guard rejects changed target names, versions,
resource/bundle properties or excluded installation. Native installation remains
unchanged; a native shared-library mode of 0644 is distinct from the authored
guest mode 0755.

The private fixture covers 2,777 entries, including four existing ancestors, and
2,729 regular files. It exercises actual producer installation, separate
components, complete declaration/payload generation, source substitutions,
unlisted/missing names and target output changes. Exact old root integration
and `mig.cmake` at `520b102` produce five missing-record assertions, with zero
setup errors; the candidate passes all seven methods. That comparison retains
the declared current helpers and pinned data and does not qualify the whole
old root/server tuple.

The [runtime-resource checkpoint](local-evidence/runtime-support-metadata-2026-12-03/README.md)
retains the initial bootstrap failure, inherited-test discovery failures and
the first predecessor setup rejection separately from the meaningful old/new
comparison. The metadata hook was moved beyond the existing CLT fixture's
source boundary; the old controls remained unchanged and passed 4/4.

The new paths project authored normal-CLI coverage from 678 to **3,451**.
That projection must be measured by the next actual committed-source normal
build and private installation. Source verification is an ordinary, non-atomic
precopy check; it does not establish protected runtime storage or prevent its
native owner from changing files.

## Normal-build checkpoint and remaining work

The [normal CLI completion report](NORMAL-CLI-COMPLETION-2026-12-03.md) closes
the earlier compilation/staging lane at exact root `c91f648` and server
`e71d4d8`: full normal build at 100%, followed by a successful private DESTDIR
installation, with 147 exact clean selected repositories. Its installed census
contains 678 authored and 11,169 undeclared paths. It preserves the two intervening
Clang build failures and the small corrected host-target definitions/includes.
That completed build predates the source changes in this report.

The next normal build must use the newly published exact tuple. Remaining
installation families include Vim, zsh resources, libc locales, curl/groff
documentation and file magic. Complete installation authoring, full-image
publication/selection, authenticated request routing, actual fork/exec admission,
unchanged sudo, policy/PAM, command/terminal controls and package lifecycle
qualification remain separate work.

The last independent guest result remains candidate 18, root
`092e31bc8e46d751a4eddfbeb335c1da5c266bf7`, run `47006150795:1`, job
`143911697024`: **9 passed / 10 failed / 5 not run — NOT_QUALIFIED**.

All publication stays on the user's authorized fork branches. Protected root
refs stay unchanged. The held libkqueue process-event repair and separate native
StackPool failure-handling draft were not reopened or incorporated. No upstream
message, full hosted CI run, paid resource, cache or Actions artifact upload
was performed for this batch.

Provenance: public Apple API manuals for open/dup/read/write/lseek/fcntl,
public standards, existing public Darling producer definitions, and actual
ordinary host observations. No restricted implementation, Apple disassembly or
crypto source informed this work. Implementation, review, testing and this
record were AI-assisted.
