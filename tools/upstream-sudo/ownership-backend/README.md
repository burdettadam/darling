# Native OverlayFS alias observations

This is a separate, fixed-data native Linux experiment. It measures the
copy-up, alias, rename and remount behavior that the existing guest ownership
test has not reached because that test fails an earlier ownership precondition.
It does not change that precondition, the guest test, backend selection, mount
options, ownership projection, or persistent ownership policy.

The ordinary native writer is **not a trusted guest-root caller**. A completed
measurement does not qualify guest execution, guest-root authority, ownership
projection, filesystem replacement, persistent ownership, package lifecycle,
or a general security sandbox. All seven corresponding report fields remain
`false`, including when every measurement step completes.

## Fixed invocation

The separate public-fork workflow is `Native ownership backend observations`,
on `burdettadam/darling`, branch `test/sudo-ownership-backend`, using the existing
`ci-approval` environment and standard `ubuntu-26.04` hosted runner. It runs:

```sh
timeout -s KILL 60 python3 -B tools/upstream-sudo/ownership-backend/tests.py </dev/null
timeout -s KILL 180 python3 -B tools/upstream-sudo/ownership-backend/run.py \
  --work "$RUNNER_TEMP/ownership-backend-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT" </dev/null
```

The producer accepts only `--work`. Its actual-run guard requires an ordinary
UID/GID, x86_64 Ubuntu 26.04, the hosted public fork event, the exact workflow
and branch, a source SHA and run attempt, and that fresh fixed direct child of
the canonical runner temporary directory. It performs no network fetch, package
installation, submodule checkout, launcher invocation, or arbitrary command.
It is not registered as a main guest acceptance gate or replacement recipe.

The controller compiles its exact C source with `/usr/bin/cc`, records the
native loader closure with `/usr/bin/ldd`, and invokes only:

```text
/usr/bin/sudo -n -- /usr/bin/timeout -s KILL 80 \
  WORK/overlay-probe WORK/fixture ORDINARY_UID ORDINARY_GID
```

The C supervisor permits only that fresh, empty, canonical, ordinary-owned
`0700` directory and the two nonzero numeric IDs. It has no shell or command
argument. Its namespace protocol is bounded to 50 seconds, plus shorter actor
and teardown bounds; the root-owned timeout is independent of the ordinary
controller's ability to signal a root process. The controller bounds that
command to 90 seconds and the workflow bounds the complete controller to
180 seconds. A timeout or missing teardown receipt remains a failure, and the
unverified fixture is retained rather than removed through a broader fallback.

## Source and tool provenance

`run.py` compares every source file in this four-file module, the exact
experimental workflow and `.gitmodules` against bytes at `GITHUB_SHA`, before
and after execution. No other project module is imported. It also compares
the actual root-tree darlingserver gitlink against this reviewed recipe:

| Item | Reviewed value |
| --- | --- |
| Component commit | `4c6c93b349caae7735fd8b05c3daeb99193137f8` |
| Component path | `src/darlingserver.cpp` |
| Git blob | `bcb6e2d392129891f0c32b7e116bea2ad9f969d5` |
| Source SHA-256 | `d8df0899e0cbe3960e506923d09d5901498604bf53e47b8cb3dcfe8b66ab0eb8` |

The source was inspected at that exact commit during review. It is **not
downloaded or hashed on the runner**: the early checkout has no populated
submodules. The receipt explicitly distinguishes the reviewed source record
from files actually hashed during execution. A different future gitlink is
rejected until the fixed recipe has been reviewed again.

The receipt binds the exact candidate, public event digest, run ID/attempt,
compile and run arguments, source hashes, built probe hash, compiler and other
fixed tool hashes, Python executable, native loader and library hashes, kernel
identity, actual backing filesystem observations, and both mounted OverlayFS
observations. Tool identities/hashes are compared again before completion.
The compiler's own full dependency graph is not a reproducible toolchain
attestation; these are execution-input observations.

## Fixture and operation order

The ordinary controller creates a private `0700` work directory and an empty
`0700` fixture directory, retaining the fixture device/inode identity. The root
supervisor holds its directory FD. Namespace init resolves the canonical path
inside its copied mount namespace, checks the pinned identity, and makes mount
propagation private before setup. It does not select a pre-clone directory FD
as its mount namespace working directory.

Only these fixed directories are created:

| Directory | Initial native ownership/mode | Purpose |
| --- | --- | --- |
| `lower` | `0:0`, `0755` | Disposable lower layer |
| `lower/links` | `0:0`, `0777` | Ordinary native rename permission |
| `upper` | Runner UID:GID, `0700` | Initially empty upper layer |
| `work` | `0:0`, `0700` | Private OverlayFS work directory |
| `merged` | `0:0`, `0700` before mount | Private mountpoint |

`lower/links/source` and `lower/links/alias` are root-owned `0666` hardlinks
with exactly two links and these inert initial bytes:

```text
Darling copy-up lower payload.
```

Their shared inode is evidence of this fixture's deliberate construction. It
is not a pathname-derived origin rule for production ownership.

Each mount follows the reviewed production request sequence: request
`lowerdir=...,upperdir=/proc/self/fd/N,workdir=/proc/self/fd/M,index=off` using
the old mount API and flags zero; retry once without `index=off` **only** if the
first call returns `EINVAL`. The source is `overlay` and type is `overlay`.
Every attempted options string and errno is retained. A successfully mounted
FD supplies the mount ID that is matched to an actual `/proc/self/mountinfo`
record. The requested option and observed option are different fields:
`observed_index` remains `null` if mountinfo omits it. No default is inferred.

This experiment mounts directly on its private `merged` directory. It does
not reproduce Darling's subsequent `MS_MOVE` onto its prefix, its installed
lower tree, launcher transitions or guest filesystem view. These differences
are explicit scope limits rather than claims of runtime equivalence.

The first actor is forked inside the private PID namespace. Before opening any
merged file it removes supplementary groups, drops capability bounding and
ambient sets, sets all real/effective/saved GIDs and UIDs to the ordinary
runner IDs, clears permitted/effective/inheritable capabilities, and enables
no-new-privileges. Filesystem IDs are checked as well. It sets its parent-death
signal **after** the credential changes and checks that its parent is namespace
PID 1. No directory or writable fixture FD is passed to it. The parent retains
the actor's pidfd and independently checks the actor's actual `/proc` IDs,
groups, capabilities and parent while the actor waits for a release handshake.

The actor then observes both names, opens **only `source` for writing**, writes
and fsyncs `Darling copy-up modified payload.\n`, observes both names, renames
`alias` to `renamed`, and observes the resulting names. It closes all fixture
FDs and exits. The root namespace init observes its pidfd termination and reaps
it before an ordinary, non-lazy unmount. Only after unmount does the root
observer read the actual lower and upper backing trees.

The same request sequence mounts the unchanged backing directories again.
A second fully dropped actor only observes the merged names. Its lifetime is
also observed and reaped, then the second ordinary unmount and stopped backing
snapshots complete. There are no direct lower/upper mutations while mounted.
The private namespace init remains alive until the outer supervisor observes
its retained pidfd, sends SIGKILL, observes termination, verifies the SIGKILL
wait status, reaps it, and checks that no child remains.

## What completion means

`status: completed` and `measurement_completed: true` require the exact ordered
observations, both successful mount/unmount cycles, the fully dropped native
actors, the intended write and rename, independent stopped-upper copy-up
evidence for the written source, unchanged stopped lower, observed process
teardown, unchanged outer inputs, and successful bounded cleanup. The written
upper source must contain the changed bytes and be a different native object
from the unchanged lower inode. Stopped renamed upper objects must be present
as regular objects distinct from that lower inode.

Completion is separate from the values in `features`. After a successful
write, an alias containing old bytes or referring to a different reported
device/inode is a valid measured divergence. After remount, content changes,
link-count changes, and changes in the reported device/inode are retained.
Fields named `dev_ino_equal` compare those raw numeric observations only;
they do not prove durable object identity or origin. The raw stopped upper
tree comparison covers exactly the recorded fields, not hidden filesystem
metadata.

The renamed upper object's raw bytes can also differ from its merged view.
For example, metadata-only copy-up is possible under some existing kernel
settings. This probe neither requests a metacopy setting nor infers one.
It records the raw-byte equality separately; it does not require equality as
a completion condition or claim that a difference establishes metacopy.
Extended attributes and underlying storage blocks are not inventoried.

If a prerequisite operation fails, `measurement_completed` stays `false` and
support fields remain `null`/unreached, while the available native records and
errno are preserved. An unsuccessful first unmount cannot be replaced by a
later cleanup success. `blocked` uses exit 2 for an unavailable required
capability before work; failures use exit 1. Completed observations use exit 0
even when the measured alias-support fields are false.

## Backing and cleanup boundaries

Every stopped lower comparison retains device, inode, owner, mode, link count,
device number, size, bytes, mtime and **ctime**. Only read-atime is excluded:
the measurement's own reads may update it. Lower snapshots must remain equal
before the first mount, after the write/rename cycle, and after remount.
The initially empty upper and both stopped upper states are separately
retained, including ordinary and character-device whiteout observations.
These native snapshots are limited to 128 objects, depth 8, 512 bytes per
regular file and bounded paths; an exceeded bound is an instrumentation
failure, never an abbreviated positive receipt.

Cleanup is performed only after observed namespace teardown and an unchanged
outer mount inventory. It uses the held fixture FD, rechecks the canonical
root's identity, accepts only the four known top-level directories, and bounds
depth and object count. Every entry is pinned without following a symlink,
its mount ID is checked, its identity is rechecked before removal, and directory
recursion is relative to pinned FDs. An unexpected mount, symlink, object count,
root alias or unknown top-level entry stops cleanup. There is no recursive
privileged path removal or lazy-unmount fallback. The ordinary controller
removes only the verified, now-empty fixture directory. Cleanup failure is
fatal even if all preceding observations completed.

The outer mount namespace/inventory, `/usr`, `/etc`, native package database
identity/status hash, source bytes and tools are compared before and after.
This proves only the specified fixed experiment's observations. The private
namespace still contains the normal outer filesystem; this is not an isolation
boundary for arbitrary or hostile code.

## Results and ordinary controls

The workflow prints these fixed diagnostics:

| File | Contents |
| --- | --- |
| `report.json` | Candidate/run context, commands, raw native observations, completion and feature fields, qualification limits |
| `native.log` | Ordered JSON lines from the fixed native helper, including cleanup and exact stage/errno |
| `build.log` | Strict native compilation output |
| `loader.log` | The built native probe's loader closure |
| `tool-inventory.json` | Fixed tools, probe, loader and library identities and SHA-256 hashes |

`outer-mounts-before.txt` and `outer-mounts-after.txt` retain the bounded raw
outer inventories locally and are represented by hashes in the report. There
is no separate `cleanup.log` or cleanup command. No cache or artifact upload
is used.

Run the focused ordinary controls from the checkout with:

```sh
python3 -B tools/upstream-sudo/ownership-backend/tests.py
```

The 31 unittest cases include 34 compiled checks that execute the actual C
helpers using ordinary real files, hardlinks, descriptors and pidfds, plus
strict empty-group parser inputs. They
cover native read/rename observations, missing and oversized objects, atime
versus ctime, mount-ID rejection, symlink/unknown-entry/depth/object cleanup
rejection, canonical root identity, protocol deadlines and actual
alive/zombie/reaped pidfd transitions. A separate compiled regression executes
the existing `process_status` observer against the actual ordinary process's
`/proc` status. It reports the observed group/capability/no-new-privileges
preconditions: an already empty, fully dropped local context exercises
acceptance, while a default CI user with supplementary groups exercises
rejection. Neither context is silently substituted for the other.
The ordinary native executable is also
required to block before privilege or namespace work. Synthetic receipt
controls cover missing/duplicate phases, changed argv, failed prerequisites,
wrong credentials/lifetimes, first-unmount failures, absent/stale upper backing,
lower modification, raw divergences, recipe provenance, timeouts and cleanup
failure. They are parser/failure controls, not native mount successes.

Strict ordinary compilation and all local controls are required before the
separate privileged workflow. No privileged mount or namespace run is performed
in the local executor. Actual mount success, actor write/rename behavior,
remount results and native privileged cleanup remain pending that workflow's
observations; host controls cannot replace them.

### First actual run and observer repair

Public-fork run `46951523767`, job `143713860431`, candidate
`64e9bc919795aa5630b5cd3cfa7d9b0aa5a43c73`, mounted the first OverlayFS
request successfully. The native actor reported four ordinary UIDs/GIDs,
zero groups and capabilities, no-new-privileges and the expected parent-death
signal, but the independent observer rejected it before any write or rename.
The native result was stage 6 / `EPROTO`; teardown and bounded cleanup completed,
outer inputs remained unchanged, and all support fields remained `null`.

The observer had required an exact `Groups:\t\n` byte sequence. An actual
ordinary local `/proc` read with zero supplementary groups instead contained
`Groups:\t \n`. With zero capabilities and no-new-privileges also observed,
the unchanged published `process_status` interface rejected this process;
the repaired interface accepts the same real status. The repair accepts only
spaces and tabs on the single complete `Groups:` line. It rejects every group
token, duplicate or missing field, vertical whitespace and missing newline.
All other credential and lifetime requirements remain unchanged. A fresh
privileged CI run is still required to verify the complete experiment after
this repair.

## Public contract and provenance

This code is an independently written fixed test using the public Linux
interfaces and the repository's reviewed mount recipe. No restricted Apple
source, proprietary implementation or disassembly was used. No external code
or function body was copied or translated.

- [Linux OverlayFS documentation](https://docs.kernel.org/filesystems/overlayfs.html)
  describes copy-up, hardlink and inode-identity limitations, metadata-only
  copy-up, whiteouts, and restrictions on modifying backing trees while mounted.
- [clone(2)](https://man7.org/linux/man-pages/man2/clone.2.html) documents
  mount/PID namespace construction and inherited process resources.
- [PR_SET_PDEATHSIG](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html)
  documents the parent race and credential changes that clear the setting.
- [pidfd_open(2)](https://man7.org/linux/man-pages/man2/pidfd_open.2.html)
  documents retained process identity and terminal readiness before/after reaping.
- [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)
  identifies `Groups` as the supplementary-group list and documents the
  four UID/GID columns and capability/no-new-privileges fields. The empty-list
  whitespace regression comes from actual public `/proc` observations, not an
  inferred credential-policy change.
- Review also consulted Linux
  [OverlayFS rename](https://code.googlesource.com/linux/torvalds/linux/+/21e4675d9305f6ccd20b95d943882d607c8ae288/fs/overlayfs/dir.c)
  and [copy-up](https://code.googlesource.com/linux/torvalds/linux/+/21e4675d9305f6ccd20b95d943882d607c8ae288/fs/overlayfs/copy_up.c)
  at commit `21e4675d9305f6ccd20b95d943882d607c8ae288` to establish that
  metadata-only renamed upper data is a possible behavior. These sources
  informed that scope qualification only; they do not identify or attest to
  the runner's kernel implementation. The raw runtime observations decide the
  result.
