# Retain the directories used by Root kernel-overlay startup

## Source and scope

The reviewed server increment is
[`835fcaa7e2b5b672a7b31f15151c9819e689e10b`](https://github.com/burdettadam/darlingserver/commit/835fcaa7e2b5b672a7b31f15151c9819e689e10b),
tree `11f86f267bc382149fe546d333e5bf16fc16477f`, directly on
`514e05890d8881adbbbdbfc4d29fb07c65b0513d`. All ten published paths, bytes and
modes were fetched and compared with the reviewed working files.

This increment retains the actual installed-lower and assembled-prefix directory
objects used by the first target's Root/kernel OverlayFS setup. The parent
transfers the complete pair into `Server` after the existing permanent privilege
drop. Client vchroot registration cannot replace this separate startup-owned
pair. No RPC exposes or mutates it.

The user has selected explicit installation-supplied guest UID/GID/mode as the
installed metadata authority. These directory references provide inputs for that
future admission path. They do not themselves contain guest metadata,
authenticate an installation generation, classify merged objects or authorize
ownership/access/set-ID behavior. The
[source assessment](OWNERSHIP-SOURCE-ASSESSMENT-2026-12-02.md) keeps those
remaining requirements distinct.

## Binding setup to the retained object

For Root mode with the kernel OverlayFS backend, the existing mount helper
opens the compiled installed lower once with `O_PATH | O_DIRECTORY | O_CLOEXEC`.
It names that held object through its proc-fd path in the actual lowerdir mount
option. Both the existing `index=off` attempt and the existing EINVAL-only retry
use the same held source. The upper/work references, mount options and retry
policy are unchanged.

Only successful assembly and the existing mount move transfer the lower
reference back to startup. The prefix member is captured from that assembly's
returned descriptor. The registration therefore does not reopen the configured
lower pathname later and assume it is still the mounted object.

The binding starts at kernel mount setup. Earlier directory mirroring retains
its existing behavior and still has no genuine per-object origin record. A
rename-resistant startup directory reference cannot retrospectively establish
where pre-existing or mirrored upper entries came from.

Rootless mode, FUSE and copy mode keep their current setup routes. This change
adds no FUSE lower bind or backend switch. Their startup-reference states are
explicitly unavailable; they do not inherit Root/kernel capture or qualification.

## Complete capture and lifetime

`StartupDirectories` is move-only. Its private reference pair is published only
after both existing `Object` captures succeed. It uses `Object`, not a broadened
`MountDomain`: an installed subdirectory need not be a mount root.

Each borrowed directory is reopened only as `.` relative to its held descriptor,
then pinned through the existing object interface. Both retained descriptors are
`O_PATH | O_CLOEXEC`; the registration does not retain a privileged read-open.
The caller's borrowed inputs remain owned by the caller throughout capture.

On open, duplication, native metadata or allocation failure, temporary captures
unwind before return. Neither accessor exposes a half-published pair. The
unavailable state retains the native error, including unsupported required object
metadata. Moves clear the source state; reset releases the owned pair. Descriptor
zero is a valid owned descriptor.

The existing launchd clone uses `CLONE_NEWPID | SIGCHLD`, without `CLONE_FILES`
or `CLONE_VM`. The child therefore releases its inherited copies in its own
descriptor table before dropping privileges and entering launchd. The parent
keeps its copies and moves them into `Server` after permanent privilege dropping.
The Server accessor is const; normal Process vchroot updates do not change it.

## Optional capability failures preserve ordinary startup

This is an inactive foundation, so it does not impose a new fatal native-metadata
requirement on otherwise-working ordinary startup. Its states distinguish an
empty/moved value, the unsupported mode/backend routes, lower-binding failure,
capture failure and a complete captured pair.

If the optional initial lower open fails, kernel setup keeps its existing
pathname route and records `BindingUnavailable` with the error. It does not
capture a separately reopened lower after that setup. If binding succeeded but
complete object capture later fails, it records `CaptureUnavailable` and releases
the partial pair. Ordinary startup continues with its original behavior.

These states are not alternate admission successes. Any future metadata or
ownership consumer must require the complete captured state and its own
installation/object validation. This increment introduces no such authority
consumer and no fallback owner projection.

## Native controls and historical comparison

The component's [test record](../../src/external/darlingserver/tests/startup-directories.md)
and executable driver exercise actual StartupDirectories, Object and FD bodies,
plus the actual extracted mount-helper bodies.

| Control | Recorded local result | Scope |
|---|---:|---|
| GCC/G++ 14.2.0 with strict warnings | 78 checks, 0 failures | Complete native capture/lifetime and controlled setup matrix. |
| Clang 19.1.7 with strict warnings | 78 checks, 0 failures | Same driver, bodies and assertions with the second compiler pair. |
| Exact `514e0589` historical mount helper | 29 checks, 11 failures | Only the historical helper is substituted through a signature-only adapter; this is not a before-state execution of the new pair API. |
| Actual new CMake registration | 1/1 passed in 2.03 seconds | The literal `darlingserver_startup_directories` test block was configured and executed in a scratch project. |
| Root acceptance collector | 71 tests passed | The new name is required alongside all previous names. |

The controls cover retained native identity after pathname replacement,
O_PATH/close-on-exec flags, descriptor zero, both capture stages, allocation
failure, unavailable mount metadata, moves, reset, descriptor-number reuse,
native fork/exec cleanup and final descriptor counts. Controlled mount endpoints
observe the requested lower source across rename/replacement and the exact
EINVAL-only retry. Selected lower-open, duplication, statx and allocation failures
are explicitly injected; they are not claimed as spontaneous kernel failures.

The historical helper comparison demonstrates that its original pathname can
select a replacement object and that it does not return a retained lower. The
11 assertions are related observations, not 11 independent defects. The current
78-case total also contains new pair/lifetime controls that are outside that
29-case historical comparison.

No sanitizer run is attributed to this increment. No real mount or namespace,
privilege drop, complete Server startup or guest execution occurred in these
native controls. The following composed execution exercises runtime startup
separately. The sixteenth candidate predates this server revision.

The seventeenth root composition,
`bc011b4585fea54af2705c1f1099c0caccdd7faa`, includes XNU
`539e2b986b55c1e9a6f389de0f0c9252424745a7`, whose two-file change corrects
candidate 16's empty-compiler test registration, and retains Libinfo
`52801f36331f16328d8c532684b207933196ff8a`. Its acceptance ledger requires
**144 named host cases**: the original 128 plus 16 component registrations.
No previous case or guest prerequisite is removed.
The subsequent declaration and event-ordering composition requires 146 cases;
that later count does not change this seventeenth cohort.

The [seventeenth-candidate execution](SEVENTEENTH-CANDIDATE-RESULTS.md) passed
the complete source build and installation, all 144 hosts, both 32-case sudo
recipe suites and all four Root prefix lifecycle cases.
`darlingserver_startup_directories` passed in 2.30 seconds. The actual Root
ownership mount reports kernel OverlayFS and a descriptor lower source
`/proc/self/fd/6`, with matching installed server and prefix observations. This
is runtime evidence of the descriptor-based mount setup; it does not directly
observe availability of the complete retained startup pair or establish
installation admission. Trusted-lower and privileged-entry prerequisites still
fail, leaving the overall 9 passed / 10 failed / 5 not-run ledger unqualified.

## Next admission work

The first metadata producer must belong to ordinary image installation. The
qualified sudo package producer already requires the preceding runtime gates,
so using it as the sole bootstrap source would make ownership depend on its own
qualification. Preserve that gate and let later qualified packaging use the
same general metadata contract.

The subsequent [ordinary-install declaration producer](../../cmake/guest-metadata.md)
now follows that placement for 28 literal core entries. Its explicit values are
partial build declarations, with no runtime consumer or admission. The retained
startup pair is not yet connected to those catalogs, and their presence cannot
identify the currently installed generation.

Admission must bind explicit installer declarations to a defined installation
generation and exact opened objects reached from the held lower. Existing upper
entries, setup-created origins, copy-up/aliases, updates and old-prefix migration
remain separate work. The native backend's measured alias divergence is not
repaired by attaching one metadata record to two distinct data objects.

## Provenance

The implementation follows the project's existing Root setup, mount/move,
privilege-drop, Object, FD and Server ownership paths. Tests use native project
interfaces and independently written controls. No restricted implementation,
binary instruction inspection, new dependency or application-specific ownership
exception was introduced.
