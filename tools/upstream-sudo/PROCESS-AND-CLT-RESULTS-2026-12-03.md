# Process filesystem and CLT installation composition — 3 December 2026

**Replacement remains NOT_QUALIFIED.** This composition joins actual Process
credentials to the retained development filesystem, authors 45 additional
normal-installation entries, and corrects component-only generation-manifest
installation. The combined focused run passes **54/54 drivers**, with all
**1,276 scoped source files unchanged**. Acceptance bookkeeping controls pass
**76/76**. Neither result is a new guest qualification.

The server unit is published as
[`be08b1183f8d173bf75aeb7fee93ed572f11f8c1`](https://github.com/burdettadam/darlingserver/commit/be08b1183f8d173bf75aeb7fee93ed572f11f8c1)
on the user's `work/sudo-runtime-foundations` branch. Its exact tree is
`2ea84375954578d9d188d748b17f0456ac19f237`, with parent
`269a47bd37216f9e657ecfa5159e15486fccb546`. Root composition continues on
`work/sudo-metadata-exec-batch`, based on
`30501b03c5079c4b1d3718ea950f580fa7366310`. XNU remains
`59c72a5cbc6a9e666aa321ad0177ed15878c06eb`, and cctools remains
`8777b6dc7c4de87087c028e17db075795b3684d3` without a submodule source change.

The [evidence index](local-evidence/process-clt-cctools-2026-12-03/index.json)
binds retained logs, reviews, source snapshots, earlier failures,
production-header compilation and the server publication receipt.

## Process-owned development filesystem state

An explicit internal Process attachment now owns an exact retained
authority/context, a guest creation mask, a bounded table of managed references
and registered-thread directory overrides. Handles contain Process identity,
an attachment epoch and a monotonically consumed serial. They are not native
file descriptors or public guest descriptor numbers.

Every operation selects current task credentials, supplementary groups, cwd,
mask and any requested table entry together. Credential acquisition is try-only
while Process and Thread locks fix that selection. Contention retains the task,
releases both native locks, waits, and retries the entire selection.
Group-vector allocation, path traversal, native I/O and authority locking occur
afterward. No caller supplies the operation's UID or group snapshot.

Regular-file open, exclusive creation, directory selection, chdir, status,
explicit-offset read/write, duplicate and close reuse the existing resolver and
authority. Capacity is reserved before filesystem work, each issued serial is
permanently consumed, and publication checks attachment and lifecycle again.
Closing one entry invalidates new lookups while a captured operation or another
duplicate retains its reference. Native resource retirement occurs after
unlocking.

### Retained Thread lifetime correction

Review found that a retained Thread can remain in the Process's weak map after
`notifyDead()`. Map membership alone did not establish current admission. The
correction reuses the existing paired deferred-lock pattern and checks actual
guarded Thread death, release-submission and native-disposal state. It keeps the
shared Thread lock through handle/cwd publication. There is no nested blocking
acquisition that retains the other native lock, and no production Thread field
or lifecycle hook was added.

The exact earlier production candidate is preserved. Against the expanded host
controls it passes **134/146**, failing **12** lifetime assertions. The corrected
unit passes **146/146**, including retained dead/releasing/disposed Threads and
death during delayed open or directory publication.

| Observation | Result | Scope |
| --- | --- | --- |
| Corrected component driver | 146/146 | Actual new Process bodies, task credential implementation and retained filesystem components; native registration/scheduling use host containers |
| ASan/UBSan | 146/146 | Same compiled component inputs; leak scanning disabled |
| Actual CMake target and registered CTest | Build succeeded; 1/1 passed | Final wrapper consumes the actual enclosing image publisher |
| Missing publisher source | Explicit refusal | `BLOCKED` diagnostic before consumer execution; no successful skip |
| Real production-header compilation | 4/4 translation units | New Process/state units and existing Process/Thread units; 45 non-system source/generated dependencies unchanged |
| Independent source review | No blocking findings | All 15 final candidate files and 11 supporting sources; retained executions are not described as a new independent run |

The initial fixture failure log remains available: it attempted to reuse an
authority after an allocation failure during native verification had correctly
poisoned that authority. The corrected control injects before native creation;
production poisoning was not weakened. No separate exact source snapshot of
that initial failing fixture was retained; the preserved pre-lifetime snapshot
postdates its correction. An initial CMake build failed on strict warnings from
a generated RPC header. Marking that generated include as `SYSTEM`, consistent
with the standalone runner, resolved the fixture build.

The development API refuses pending/active exec replacement and late
publication after an intervening checkout. It does not implement exact native
fork-boundary inheritance, successful exec handling, close-on-exec consumption,
sequential shared offsets, native descriptor transfer, fileport or mmap.
Ordinary startup remains unattached and production activation remains
`EOPNOTSUPP`. A namespace mutation committed by the authority is not rolled back
solely because later Process publication is refused. See the
[server contract](https://github.com/burdettadam/darlingserver/blob/be08b1183f8d173bf75aeb7fee93ed572f11f8c1/tests/process-filesystem.md).

## Explicit CLT and cctools installation policy

This composition authors **44 core entries and one CLI entry**. Guest ownership
and modes are explicit source policy, never values derived from the ordinary
native installer's UID, GID or stat results.

| Producer | Newly authored physical entries | Guest policy |
| --- | --- | --- |
| Shared CLT parents | 4 directories under `Library/Developer` | Core; 0:0 and `0755` |
| CLT `xcrun` | 1 regular file | CLI; 0:0 and `0755` |
| cctools executable outputs | 21 regular files in the CLT bin directory | Core; 0:0 and `0755` |
| cctools manuals | 18 distinct regular paths | Core; 0:0 and `0644` |
| `libmacho.dylib` | 1 regular file | Core; 0:0 and `0755` |

The cctools root integration helper runs immediately after the existing pinned
producer inclusion. It validates selected targets, explicitly names outputs,
and leaves external install rules unchanged. The producer's repeated
`segedit.1` install receives one declaration for its one physical path. Shared
CLT parents belong to core even when CLI `xcrun` is not selected. Its output name
remains `xcrun`, distinct from the existing xcselect `/usr/bin/xcrun` shim.

The declaration driver now passes **71 methods**; all 65 historical test-method
ASTs were preserved. The cctools driver passes **5/5**, including an independent
run. Tiny native stand-ins exercise the actual producer installation clauses;
no installed cctools program is executed. Native payload bytes and modes are
compared with the unchanged producer baseline separately from guest policy.

The private CLT fixture has 47 non-root entries: its predecessor declares 42,
and the candidate declares all 47. The separate complete cctools/CLT fixture
has 52 non-root entries, including 41 regular files. Unknown namespace entries
and modified payload bytes refuse completion. These are bounded fixtures, not
an actual normal-image census.

Exact predecessor CLT controls fail seven assertions across five methods, with
no test errors. The cctools comparison uses exact `30501b03` root integration
text with candidate helpers and pinned producers: full and core installs each
lack all 40 records. Its two expected assertion failures discriminate the root
hook; they do not qualify a whole predecessor tuple. Initial cctools fixture
failures—incorrect native-library-mode assumptions and a missing standalone
CMake module path—are preserved and explained in the evidence receipt.

See [CLT policy](../install/clt-tool-metadata.md) and
[cctools policy](../install/cctools-metadata.md) for exact declaration scope.

## Component-only generation manifest correction

Expanded CLT controls found that component-only installation could write the
whole-generation manifest when generated install scripts inherited an unset
or old CMP0012 boolean policy. The declaration helper now emits numeric
booleans. Component-only installation selects only its catalogs; the
whole-generation manifest is emitted by a full install.

The exact predecessor fails two new guard assertions. The correction passes
supported unset/old/new contexts with CMake 3.31.6 and unset/new contexts with
CMake 4.5.1, which removed the old policy. The original failure and generated
installation trace remain available. Catalog/generation formats did not change.

## Combined source binding and qualification

The focused run completed in **163.779 seconds**, from 18:31:35 to 18:34:19 UTC
on 3 December 2026. It records root HEAD `30501b03` and server HEAD `269a47bd`
with manifested candidate edits. Later publication contains those tested source
bytes; later refs are not represented as the execution HEADs.

| Scoped repository | Unchanged files |
| --- | ---: |
| Root | 325 |
| darlingserver | 334 |
| XNU | 558 |
| cctools producer/manual scope | 59 |
| **Total** | **1,276** |

Acceptance passes **76/76** with **184 required unique host names**: 128
baseline and 56 component names. The two new focused names are
`guest_cctools_metadata` and `darlingserver_process_filesystem`. These are future
composition requirements, not evidence that all required names have run in a
full build.

The separate normal CLI build remains bound to historical root `1d8f70db`,
server `72313679` and unchanged XNU. Its actual server has linked, but attempt 8
stopped at 81% on a missing pinned IONetworkingFamily header after the earlier
IOStorage recovery. Exact header-only recovery and another bounded continuation
are proceeding separately. No whole-image install or staged namespace count is
inferred, and that historical build is not attributed to the new Process unit.

The last full guest result remains candidate 18: **9 passed / 10 failed /
5 not run — NOT_QUALIFIED**. Complete authored image input, native protected
backing admission, authenticated public operations, full descriptor and
fork/exec lifecycle, unchanged sudo, policy/PAM, command/terminal controls,
delivery and package lifecycle observations remain open. The held libkqueue
and native StackPool follow-ons were not retried. Protected root refs remain
unchanged, and this composition sends no upstream communication.

Public Darling source and public Apple manuals listed in the server contract
informed the implementation. No restricted Apple implementation or crypto
source was used. AI assistance was used for implementation, tests and review.
