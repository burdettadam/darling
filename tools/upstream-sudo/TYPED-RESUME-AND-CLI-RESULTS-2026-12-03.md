# Typed image resume and CLI installation metadata — 3 December 2026

The development image consumer now persists its exact image binding and can
resume a clean checkpoint through an explicit typed constructor. The root
installation rules also author **110 additional CLI entries**. The combined
composition passes **52/52 focused host drivers** and **76/76 acceptance
controls**. **The unchanged-sudo replacement remains NOT_QUALIFIED.**

## Published-generation restart

Server commit
[`269a47bd37216f9e657ecfa5159e15486fccb546`](https://github.com/burdettadam/darlingserver/commit/269a47bd37216f9e657ecfa5159e15486fccb546)
adds `FilesystemAuthority::resumeDevelopmentGeneration()` and a distinct V3
record format. Its parent is `72313679a4577ad48d40ca9fcd19a45e1035b99c`;
the exact published tree is `eff6c1a24ae54ee27acadc27b2b7e0783201e909`.

The earlier fresh consumer retained the manifest digest only in memory. That
could not establish a typed restart after the wrapper and process were gone.
New typed sessions persist all 32 digest bytes along with the explicit native
identity profile. The record remains read-only, uses the publisher's canonical
32-byte ASCII generation identifier, retains content revision 1, and contains
no unreachable objects. The record checksum covers the binding too. These are
development format constraints, not authentication against the native owner.

Resume takes an actual retained `PublishedGeneration`; it accepts no alternate
tree. Before requesting native handles, it checks the clean checkpoint, profile,
volume, generation, read-only policy, original manifest digest and sequence
capacity. It then compares every declared path, native key, namespace edge,
alias and complete guest metadata record. The retained input is revalidated
before and after publishing the new active session. Only complete success
replaces the output authority.

The lifecycle distinctions are explicit:

| Input or boundary | Result |
| --- | --- |
| Same complete image and clean V3 checkpoint | Typed resume publishes a new active session |
| Different digest, domain, metadata or graph | Refusal before record publication; exact old record bytes remain |
| Legacy unbound V1/V2 checkpoint passed to typed resume | `ESTALE`; no implicit promotion or migration |
| Matching-domain bound checkpoint passed to generic resume | `EOPNOTSUPP`; no accidental constructor downgrade |
| Interrupted active checkpoint | `EUCLEAN`; no implicit replay |
| Failure before record replacement | Old record plus observed pending residue remain |
| Failure or allocation exception after replacement | New active bound checkpoint remains; no authority is exposed |
| Live output supplied for replacement | `EBUSY`; prior session and output remain usable |

Fresh construction still refuses an existing store, including a clean bound
checkpoint. Unbound Export and IdentityOnly retain their exact older wire
formats. Independently compiled predecessor and candidate encoders produced
identical fixtures: V1 is 449 bytes with SHA-256
`54cd490dc76cf64458070776710cf40d5f74d758b1f603ba306cab2141ae9a1b`,
and V2 is 450 bytes with SHA-256
`f7b0d56021404db3b7bb4dc167a141c87109533496422b9a69403b2de167e70a`.

The joined CTest passed **1/1**, executing **54 Python cases and 151 compiled
assertions** against the actual publisher and production consumer. The same
54/151 passed with ASan/UBSan; leak scanning was disabled. Separate processes
create/close and reopen the same actual generation for both native profiles.
A valid manifest with only whitespace changed still refuses against the prior
binding. Native handle observations always forward the real API; they provide
no successful key stand-in.

The record/authority checks passed **232**, explicit identity checks **105**,
pathname checks **157**, and mutation checks **143**. The 44 earlier Python
methods retain identical ASTs; ten new methods cover restart. All 363 scoped
inputs were unchanged during the unit validation. Independent review verified
the eleven frozen candidate files, all five production changes, the final
results and predecessor bytes, with no blocking findings. Its review explicitly
excluded three unrelated StackPool paths from independent input rehashing.

The [server contract](https://github.com/burdettadam/darlingserver/blob/269a47bd37216f9e657ecfa5159e15486fccb546/tests/image-generation-authority.md)
retains the ordinary-owner limitation: native owners can rewrite their own
files and records. Retention and revalidation do not seal payloads, authenticate
a public request or establish power-loss recovery. Production activation still
returns `EOPNOTSUPP`; no startup selector or public syscall route is enabled.

## Explicit CLI producer policy

The first family authors five regular files at their actual producer sites:
`usr/sbin/diskutil`, `usr/bin/ditto`, `usr/bin/unxip`,
`usr/libexec/xip_extract_cpio`, and the x86_64-guarded `usr/bin/xtrace`.
Each explicitly declares guest 0:0/0755 in `cli`. Existing native installation
forms and 0755 modes are preserved. The previously authored xtrace library
and its architecture guard remain unchanged.

Its driver passed **60/60 methods**, with all 51 inputs stable. Three
discriminating methods fail against exact root `1d8f70d`, with zero test errors.
A separate predecessor installation observes 47 physical entries and 42
declarations, with exactly those five files undeclared. Native mode remains
0755 and native owner remains ordinary 1000:1000 even when fixture source modes
are 0600. The bounded 47-entry complete fixture rejects extra files, changed
script bytes and CLI-only selection without core ancestors.

The second family authors 105 existing xcselect outputs:

| Outputs | Count | Guest policy |
| --- | ---: | --- |
| Named executable shims under `usr/bin` | 100 | 0:0/0755 |
| `xcrun` and `xcode-select` | 2 | 0:0/0755 |
| `usr/libexec/darling/clt_install.py` | 1 | 0:0/0755 |
| Literal `cc` → `clang` and `c++` → `clang++` links | 2 | 0:0/0777 |

All belong to `cli`. The declaration uses each shim's actual output name;
the 86 ordinary and 14 Xcode-required name lists are unchanged. The existing
`libxcselect.dylib` policy is unchanged. Shared parents continue to belong
solely to the existing core layout; this batch adds no DarlingCLT ancestor
policy.

The expanded driver passed **65/65 methods in 34.232 seconds**, with 53 stable
inputs and all 60 earlier methods unchanged. Its fixture links 102 independent
native executable artifacts from one small object while preserving the actual
producer's output-name, install, shim-list and link clauses. The real Python
installer bytes are copied; no installed program or script executes.

Three predecessor methods produce four expected assertion failures, including
two duplicate-path subtests, with zero errors. The independent native
observation finds 147 physical entries and 42 declarations, with exactly 105
missing records. It verifies 103 distinct regular files, unchanged native
0755/0777 policy and ordinary native ownership. The completed bounded fixture
also rejects changed installer bytes and a changed link string that would
resolve to the same target. These results do not establish a complete normal
installation or the runtime behavior of the tools.

The [five-tool policy](../install/cli-tool-metadata.md) and
[xcselect policy](../install/xcselect-tool-metadata.md) document their exact
scope and provenance. Both have independent review receipts in the evidence.

## Combined source and execution

The complete focused run passed **52/52 drivers in 94.781 seconds**. Its
before/after manifests are identical across **1,200 source files**: 319 root,
323 server and 558 XNU. Acceptance passed **76/76 controls in 3.729 seconds**,
with its seven recorded source/data inputs unchanged.

The actual execution used root HEAD
`1d8f70db98ef1e72ac9ec40d46254a84f951a5f6` plus the recorded root edits,
published server `269a47bd37216f9e657ecfa5159e15486fccb546`, and unchanged
XNU `59c72a5cbc6a9e666aa321ad0177ed15878c06eb`. Later root publication
composes those tested bytes; it was not HEAD during execution. The focused
registry remains 52 names, and complete acceptance still requires 182 host
names and 35 sudo recipe names per layout. New cases extend existing drivers.

The [evidence index](local-evidence/typed-resume-and-cli-metadata-2026-12-03/index.json)
binds the frozen sources, legacy comparison, actual tests, negative predecessors,
independent reviews, combined manifests and publication receipts. Earlier
candidate observations remain separate. Focused controls do not supply a new
complete Darling build, guest execution or replacement qualification.

## Next integration requirements

The isolated normal CLI build has a separate
[closed checkpoint](local-evidence/typed-resume-and-cli-metadata-2026-12-03/normal-build/summary.json)
at root `1d8f70d`, server `7231367` and the unchanged XNU pin. Its four
completed full attempts retain their actual failures and unchanged source
observations:

| Observed stop | Correction and actual target result |
| --- | --- |
| Missing `architecture/byte_order.h` | Hydrated exact declared architecture provider `63162c4`; unchanged `darling-coredump` built in 1.829 seconds |
| Relocated Bison could not find its data files | Explicit private `BISON_PKGDATADIR` and `M4`; actual `migcom` generated, compiled and linked in 2.881 seconds |
| ICU unpacker received a Git LFS pointer | Verified the pinned 8,351,200-byte payload and xz integrity; actual `icu_data` target produced the verified 35,443,600-byte data file |
| Missing `dyld/VersionMap.h` | Hydrated exact declared AvailabilityVersions provider `e28c029`; unchanged `system_dyld_obj` built in 11.446 seconds |

The checkpoint contains 143 exact clean selected repository pins and no new
production source patch. The already-published bsdln dependency fix remains
in the root. Source pins alone did not establish complete header or LFS
materialization; the actual compiler and unpacker failures supplied those
additional dependencies.

A mode-aware audit of 154,576 materialized tracked paths checks 40 exact LFS
payloads and one genuine tracked symlink, with no remaining pointer or hash
mismatch in that scope. The later AvailabilityVersions provider has no LFS
attributes. This does not cover sparse optional files or unknown transitive
inputs. The original audit's misclassification of the Swift symlink is retained
alongside its correction.

The real selected system installer includes 39 prebuilt Swift payloads even
with `SWIFT_TOOLCHAIN=OFF`. Their 36,031,552 bytes were verified against tracked
OIDs/sizes without implementation inspection or execution. The separate
capacity receipt accounts for object-store, worktree and staging copies.

These normal builds use two jobs, a 1,200-second per-attempt limit and a 3 GiB
free-disk reserve. At the closed checkpoint, available disk was
11,377,750,016 bytes. Its cutoff precedes attempt 5; later ongoing work is not
represented as completed in this report. No install or guest execution
occurred. Completed failures and corrected targets remain source/tool recovery
evidence. A complete build must precede a real private staged installation and
measurement of its selected guest namespace.

Explicit metadata coverage is still partial. The next mapped family includes
the shared DarlingCLT parents and selected cctools/CLI outputs. The existing
4,096-entry image limit and 1,024-object authority limit are different bounds;
the actual selected installed namespace must be measured before designing
whole-image admission. The bounded 47- and 147-entry fixtures do not establish
that capacity.

The source-backed [Process filesystem assessment](local-evidence/typed-resume-and-cli-metadata-2026-12-03/review/process-filesystem-join-assessment.json)
identifies the next development join: Process-owned retained path state, guest
umask, managed handle lifetime and current task credentials. It also records
the still-native open/write/dup/close, fileport and shared-mapping routes.
Supplied credentials or native descriptors cannot authenticate a managed
operation. Exact fork-boundary inheritance, matched exec completion and all
writable routes need coherent integration before public activation.

The last complete guest result remains candidate 18: **9 passed / 10 failed /
5 not run — NOT_QUALIFIED**. Saved-ID guest execution, unchanged sudo,
policy/PAM, terminal behavior, delivery and real package lifecycle remain open.
The separate libkqueue receipt and native StackPool failure-handling drafts
remain held following automatic-review rejection for **“flagged for possible
cybersecurity risk.”** Neither was retried or included here. The two protected
root refs remain preserved. All publication is on the user's forks, with no
upstream communication or new hosted CI in this continuation.
