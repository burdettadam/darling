# Native package isolation prerequisite

This fixed host control tests filesystem and process separation on the ordinary
public `burdettadam/darling` GitHub-hosted Ubuntu 26.04 x86_64 runner. It prepares
a disposable root, queries its empty native package database, then forces its
PID-namespace init to exit and verifies that the detached child also terminates.
It installs no package and never launches Darling. The result remains separate
from every guest, package installation, upgrade, removal and rollback gate.

The historical package inspector in `../PACKAGE-BASELINE.md` establishes another
prerequisite. This control neither selects that baseline nor changes its
provenance limits. The ordinary production package producer's full prerequisites
remain required before any candidate package selection or installation.

## Invocation and outputs

Run host controls as the ordinary native user:

```sh
python3 -B tools/upstream-sudo/package-isolation/tests.py
```

Run the actual capability control only in the existing approved hosted fork job:

```sh
timeout -s KILL 180 python3 -B tools/upstream-sudo/package-isolation/run.py \
  --work "$RUNNER_TEMP/package-isolation-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
```

The work directory must be a fresh direct child of canonical `RUNNER_TEMP`.
`GITHUB_WORKSPACE`, `GITHUB_SHA`, run ID and attempt bind the observation to the
exact checkout. The controller compares every imported project source used by
the control and the native probe with the committed bytes at that revision, and
rechecks them afterward. It records hashes of the compiler output and copied
native query tool/loader inputs. The private query receives only the fixed
environment listed below.

The controller prints one JSON report and also writes `report.json` when the
runner guard succeeds. Early context rejection prints a blocked JSON report and
creates no directory. The report kind is `native-package-isolation-prerequisite`.
Exit 0 means this capability control passed; exit 2 means its runner or a required
native capability was unavailable; exit 1 means failure or incomplete evidence.
A timeout, missing report, changed input, absent observation or incomplete
cleanup cannot become success.

The report contains these primary fields:

| Field | Meaning |
| --- | --- |
| `status`, `problems` | Actual outcome and preserved errors |
| `context`, `commands`, `probe_sha256` | Exact source/run identity, bounded command vectors/status/log hashes and built probe hash |
| `staged_inputs`, `query_command` | Hashed copied native files and the fixed query argv |
| `native_observation` | Observed object/namespace identities, PID identities, descriptor and query counts, before/after process-lifetime checks and cleanup result |
| `outer_before`, `outer_after`, `outer_inputs_unchanged` | Outer mount/package database and any existing source-runtime receipt/status/inventory comparison |
| `private_root_removed`, `separation_observed` | Verified cleanup and successful completion of this fixed capability proof |

`general_security_sandbox_qualified`, `guest_execution`, `package_installation`,
`package_manager_qualified`, `runtime_qualified`, `rollback_qualified` and
`original_runtime_restoration_qualified` always remain false. No
`package-lifecycle.status`, lifecycle JUnit, phase seal or replacement runtime
receipt is emitted.

Retained files are `report.json`, `tool-inventory.json`, `build.log`, `loader.log`,
`native.log`, and `database-before.json`/`database-after.json` when those stages
ran. The database inventories contain metadata and content hashes, not file
contents. A successful control removes its staging root; it retains the small
compiled probe and observations in its fresh work directory. Cleanup is
deliberately withheld if the native process teardown or outer inventory cannot
be verified. No broad privileged recursive deletion is used.

## Fixed native operation

The staging root uses the existing `package_producer.package_root`,
`target_path` and `create_parents` checks. It contains copies of the installed
root-owned `/usr/bin/dpkg-query` and its resolved native loader closure, empty
private `/etc` and `/var/lib/dpkg/status`, private `/usr`, and empty mountpoints.
There is no package unpacking, database fixture pretending to be an installation,
package-maintainer script execution, network request or source-runtime copying.

The root native supervisor creates separate mount and PID namespaces and marks
mount propagation private. It resolves the canonical staging path through the
child's copied filesystem root, checks its pinned directory identity, and then
makes it a bind mount. The directory descriptor retained before `CLONE_NEWNS`
still refers to the outer mount and is not used to choose the child's cwd.
The child re-enters the newly mounted path and rechecks its identity before
`pivot_root`. It moves cwd to `/`, detaches the former root, and closes inherited
descriptors. The remaining five init descriptors are verified to be protocol
or empty-input pipes; none holds the former root or an outer directory. The
private read-only proc mount must initially show only PID 1. Mount and PID
namespace identities must differ from the outer process, while the user
namespace must remain the same.

The only executed command inside this root is:

```text
/usr/bin/dpkg-query --show --showformat=${binary:Package}\n
```

Its exact environment is `PATH=/usr/bin:/bin`, `LC_ALL=C`, `LANG=C`, `HOME=/`.
It must return zero and emit zero bytes while using its default private package
database. The query inherits no protocol or directory descriptors. The init
also creates inert nonce markers only after checking the private `/usr`, `/etc`
and database directory identities. Each marker is root-owned with an explicit
0644 mode so the ordinary controller can verify it after teardown; the enclosing
staging root remains ordinary-user-owned with mode 0700.

Finally init forks a worker that starts a new session, ignores TERM/HUP, clears
its parent-death signal and closes its descriptors. The outer supervisor retains
pidfds for both processes, verifies the worker's detached process group, and
requires both retained lifetimes to be nonterminal immediately before killing
PID 1 through its pidfd. It then requires terminal pidfd observations (readable
at exit or hangup after reaping), the
expected init SIGKILL result, and no remaining owned/adopted child. An already
dead but unreaped worker fails the precondition. Every signal targets a retained
lifetime or the supervisor's own still-unreaped direct child during failed setup.

The ordinary controller verifies the private markers, empty database, detached
proc mount and removed former-root mountpoint. It compares the outer mount
inventory and a full bounded `/var/lib/dpkg` inventory before/after. The fixed
read-only privileged database helper accepts no path argument and traverses
descendants through directory descriptors without following symlinks. If an
existing `SUDO_DARLING_EXPERIMENT/runtime-inputs.json` is present, the production
runtime verifier validates it and the controller preserves its hash, recorded
installed runtime files, existing result statuses and relevant delivery/build
inventories. Early execution explicitly records that no such receipt exists yet.

## Bounds and limitations

The outer 180-second deadline bounds the complete controller. Each database
inventory has a 25-second internal alarm and a root-owned 30-second hard timeout;
the native supervisor has a 25-second alarm and root-owned 35-second hard timeout.
Build and loader commands have shorter controller deadlines. The native query,
protocol stages and retained-pidfd waits are individually bounded. Supervisor
parent-death signaling and PID-namespace init teardown also cover controller
termination. If these paths do not yield observations, no cleanup or capability
success is asserted.

The tool closure is limited to 32 files and 128 MiB total. A database inventory
is limited to 100,000 objects, depth 64, 64 MiB per file and 512 MiB of file bytes;
log inspection is limited to 32 MiB. A live package database changing during the
control is a failure, including changes unrelated to this operation. File access
times are not compared, because the inventory reads files; other recorded
identity, ownership, mode, link, size, modification/change time and content data
must agree.

This is a fixed-command separation and forced-cleanup observation on the same
Linux kernel, with the same user namespace and native root credentials. It is
not a general security sandbox for untrusted root commands, a VM, a package
transaction, or proof that the historical Darling runtime can boot. Network and
other kernel-global facilities are outside its scope. There is no user-namespace,
chroot-only, missing-pidfd, skipped-cleanup or simulated-runtime success fallback.
Actual mount/PID-namespace execution must pass on the approved runner; ordinary
host parser/failure controls and local privilege rejection cannot supply that
evidence.

## Provenance and controls

The implementation is independently written against the public Linux
[clone](https://man7.org/linux/man-pages/man2/clone.2.html),
[mount namespace](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html),
[pivot_root](https://man7.org/linux/man-pages/man2/pivot_root.2.html),
[PID namespace](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html),
[pidfd_open](https://man7.org/linux/man-pages/man2/pidfd_open.2.html) and
[close_range](https://man7.org/linux/man-pages/man2/close_range.2.html) interfaces,
and Debian's [dpkg-query manual](https://manpages.debian.org/unstable/dpkg/dpkg-query.1.en.html).
No Apple or restricted source, disassembly, copied external implementation or new
dependency is used.

Host controls compile the actual C probe with strict warnings, exercise its
pidfd lifetime checks with ordinary owned native child processes before exit,
while dead but unreaped, and after reaping, and check explicit marker permissions and pinned
directory refusal. Other controls cover malformed/missing observations, reused
outer identities, output-path/source binding, bounded non-following database
inventory, preparation failure, unavailable namespaces, missing teardown, and
changed original-runtime evidence. Failure-handler simulations are labeled
controls and execute no sudo or namespace command. None emits a runtime or
package lifecycle success receipt.

An ordinary control also executes the production init's path-selection and
identity checks with only its mount boundary intercepted. It uses real retained
directory descriptors and renamed/replaced paths; a valid path reaches the
deliberate bind failure, a different inode fails with `ESTALE`, and a missing
canonical name fails with `ENOENT`. No mount or pivot occurs in that control.

The first actual capability run, source `8a85323194099ac839e5f286bc4f8995f9057f8b`
in public run `46935714419`, failed at `ROOT_MOUNT` (stage 3), errno 22. Cleanup,
outer inventory preservation and private-root removal were observed; isolation
was not qualified. The source-supported explanation is that entering through
the pre-clone descriptor selected an outer mount before the bind. The Linux
namespace implementation's [mount membership validation](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/+/88afbb21d4b36fee6acaa167641f9f0fc122f01b/fs/namespace.c)
was reviewed to confirm that rejection condition; no kernel code was copied.
The canonical-entry correction requires a fresh privileged CI run to establish
the actual mount/PID-namespace outcome. The ordinary path control alone does not
reproduce the cross-namespace mount condition or qualify that outcome.
