# Native managed-volume identity discriminator

This fixed-data Linux control measures one proposed indexed OverlayFS
configuration. It observes actual opaque kernel file handles and actual data
operations across copy-up, aliases, directory and symlink rename, held file
descriptors, unlink, name reuse, and a normal unmount/remount. It implements no
guest metadata store, guest permission decision, production launcher change,
immutable installed-image publisher, or package transaction.

The existing [index-disabled experiment](../ownership-backend/README.md) and
its [recorded alias divergence](../OWNERSHIP-BACKEND-RESULTS.md) remain unchanged.
Those historical observations are not substituted for this configuration's
own measurements.

## Fixed execution and source binding

The separate workflow is **Native managed volume identity**, on the public
`burdettadam/darling` fork and `test/sudo-managed-volume-backend` branch. It uses
the standard Ubuntu 26.04 hosted runner, the existing `ci-approval` environment,
read-only repository permission, a pinned checkout action, and a five-minute
job limit. This module neither dispatches nor publishes that workflow.

The only controller invocation is:

```sh
timeout -s KILL 180 python3 -I -B tools/upstream-sudo/managed-volume-backend/run.py \
  --work "$RUNNER_TEMP/managed-volume-backend-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
```

The controller requires an ordinary native UID/GID, the matching public hosted
event, exact workflow and branch, x86_64 Ubuntu 26.04, a canonical runner
temporary directory, and that fresh fixed direct child. It binds all four
module files, `.gitmodules`, and the actual workflow to committed bytes at
`GITHUB_SHA`, before and after execution. The candidate recipe belongs to this
probe; it is not described as the current production launcher recipe.

There is no network fetch, package installation, submodule initialization,
Darling execution, arbitrary command argument, or alternative input fixture.
The fixed native helper invocation is:

```text
/usr/bin/sudo -n -- /usr/bin/timeout -s KILL 80 \
  WORK/managed-volume-probe WORK/fixture ORDINARY_UID ORDINARY_GID
```

The controller bounds this command to 90 seconds. The root-owned timeout is
independent of the ordinary controller's ability to signal the native helper.
The helper's own namespace protocol has a 50-second deadline, shorter actor
and pipe deadlines, and exact-process pidfd teardown. Missing support returns
an explicit blocked result; there is no feature-removing mount retry.

`-I -B` isolates Python imports from user site configuration and environment
path injection. The native subprocess environment is reduced to the fixed
system command path and locale. The compiler, binary, loader closure,
interpreter, fixed tools, source bytes and input/output receipts are recorded.
These are observed execution inputs, not a reproducible compiler/header
dependency attestation.

## Namespace and fixture boundary

The controller creates an ordinary-owned `0700` fixture and retains its native
device/inode identity. The native helper accepts only that fresh canonical
`managed-volume-backend-RUNID-ATTEMPT/fixture` shape, matching ordinary numeric
UID/GID, full native identity UID/GID maps, and native real/effective/saved
UID/GID zero for its supervisor.

The supervisor creates a private mount and PID namespace. Namespace init
reopens and verifies the fixture inside that namespace, makes mount propagation
private, and constructs only these objects through held directories:

| Object | Initial native metadata and purpose |
| --- | --- |
| `lower` | Root-owned `0700`; the original lower remains held across both cycles |
| `lower-ro` | Root-owned bind mountpoint for a separately verified read-only view of that same lower |
| `upper` | Ordinary actor UID/GID, `0700`, initially empty |
| `work` | Root-owned `0700` OverlayFS work directory |
| `merged` | Root-owned `0700` mountpoint before OverlayFS covers it |
| `lower/links` | Root-owned `0777`, allowing the fixed ordinary namespace mutations |
| `links/source`, `links/alias` | Two deliberately constructed root-owned `0666` hard links to one inert regular file |
| `links/directory/leaf` | Root-owned `0444` inert file below a root-owned `0777` directory |
| `links/symlink` | Root-owned symlink with target text `source` |
| `links/orphan` | Root-owned `0666` inert file for copy-up, held unlink and name reuse |

The raw lower's restrictive root prevents the ordinary actor from traversing
its alternate writable path. Each actor actually attempts reads through both
the raw lower and the read-only bind; both must be denied. The read-only bind
is additional protection and does not, by itself, prove immutability through
all aliases. Complete before/after lower observations verify this fixture's
unchanged bytes, targets and recorded metadata, excluding read-atime.

This is a controlled native lower fixture. It does not establish a versioned
production image, anti-rollback, package admission, or migration protocol.

## Candidate mount and observations

Both cycles use the same held namespace-local lower, upper, work and target
objects. The single requested option set is:

```text
lowerdir=/proc/self/fd/N,upperdir=/proc/self/fd/N,workdir=/proc/self/fd/N,
index=on,nfs_export=on,uuid=on,metacopy=off,redirect_dir=on,xino=on
```

The line break above is presentational. The real options are one bounded
string, with actual retained descriptor numbers and no fallback. The probe
records the mount call, raw options and errors, then independently reads the
mounted descriptor's filesystem type, mount ID, filesystem ID, object identity
and matching mountinfo record. Requested options and observed options remain
separate. A kernel may omit a default from mountinfo; omission stays unknown,
and an explicit contradiction is rejected. Required behavior comes from the
actual operations and handle observations, not an assumed default.

The helper never calls `open_by_handle_at`. Every handle is obtained from the
held object using the same `name_to_handle_at(..., AT_EMPTY_PATH)` interface.
It records errno, fixed flags, handle type, returned size, reported buffer size,
the requested capacity, the native header's `MAX_HANDLE_SZ`, exact bytes and
mount ID. Both the allocated handle buffer and its request are
`min(MAX_HANDLE_SZ, 256)` bytes. The 256-byte receipt cap is an independent
upper bound; it must not override a smaller native ABI maximum. There is one
call, with no size, flag or API retry. An unavailable or oversized handle
remains unavailable; no pathname, inode, hash, owner or different flag set
replaces it. The parser rejects an inconsistent request or a successful result
larger than the requested capacity. Mount IDs are compared only within a
retained mount lifetime and are never described as persistent identifiers.

The controller recomputes handle relationships from successful primitive
records. Two failed or empty captures cannot compare equal. It also retains
metadata before and after encoding: directory-handle encoding may itself
cause copy-up. Once encoding is done, the data read and its metadata must remain
stable. A paused actor lets namespace init inspect the upper after the initial
handle captures and before the first writable data open. This distinguishes
observed copy-up from an assumption that handle encoding is side-effect-free.

## Required cases fixed before execution

An ordinary actor supplies the operations after dropping all real/effective/
saved/filesystem IDs to the specified ordinary account, supplementary groups,
and capability sets. Namespace init independently observes its process status
and lifetime before releasing it. No inherited lower, upper, work or writable
fixture descriptor survives into the actor.

1. **Lower aliases and writable copy-up.** Capture both original hard-link
   handles and bytes, open one for ordinary write, overwrite and fsync it, and
   capture both aliases again. The expected candidate behavior includes shared
   identity and changed bytes through both names.
2. **A readable FD held before copy-up.** Open and retain it before the writable
   open. Read it afterward and record its actual bytes independently of its
   handle and fstat data. Equal handles cannot hide stale data. Reads run to
   bounded EOF rather than assuming that fstat's size describes the FD's bytes.
   A newly opened post-copy-up descriptor supplies a separate comparison.
3. **Rename.** Rename the second hard link, require the old name to disappear,
   and compare the remaining pair's object records.
4. **Directory and symlink.** Create a real file beneath the lower directory,
   observe its copy-up, rename that directory, and inspect both its lower leaf
   and created file. Rename the symlink and retain the link object's handle and
   target text; do not replace it with the target file's identity.
5. **Held unlink and name reuse.** Copy up and modify the separate orphan,
   capture a successful pre-unlink handle, unlink its name while its data FD
   remains open, and recreate the name as a different file. Require retained
   FD metadata/data and a distinct successful replacement handle. This proves
   name reuse while the old object is alive, not actual inode-number reuse.
6. **Normal unmount/remount.** Close all actor and merged FDs, observe actor
   exit/reaping, and unmount normally with no symlink following. Remount the
   same retained layers and observe the regular aliases, renamed directory,
   leaf, created file, renamed symlink and replacement name. Compare object
   handles, bytes and relevant metadata with the first cycle. Repeat the
   original lower and stopped-upper observations.

Re-encoding the already unlinked FD is recorded separately as an **optional
observation**. A successful result can be compared; a raw failure remains
visible. An admitted-record design can retain its pre-unlink object key, so
inability to re-encode or reopen an unlinked object alone is not a failure of
that lifetime model. The retained FD/data and replacement-name checks remain
required. This distinction is set before any native result is obtained.

## Outcome and cleanup

The controller distinguishes a complete native protocol from satisfying the
candidate's required identity and data behavior. A complete sequence can reveal
a contradiction and return **failed, exit 1**. Missing required capabilities or
handle support return **blocked, exit 2**. Neither becomes a successful support
result merely because the native helper exited zero. Malformed, truncated,
duplicate or out-of-order records and failed lifetime/cleanup proofs are
failures. Parent protocol errors are recorded separately from an actor's own
operation errno.

Namespace init remains alive until the supervisor observes and kills its exact
pidfd. The supervisor requires terminal status, SIGKILL wait status, reaping,
no remaining children, unchanged outer mount inventory, and the original
fixture pin before cleanup. The cleanup walker is bounded and descriptor
relative, refuses mount crossings and unexpected object types, and removes
symlinks only as held no-follow leaves. A failed initial unmount or unverified
teardown cannot be hidden by later cleanup. The controller removes only the
verified empty fixture; otherwise the residue and failed evidence remain.

The workflow preserves these bounded files when they exist:

- `report.json`, `native.jsonl`, `native.stderr`
- `build.log`, `loader.log`
- `tool-inventory.json`, `source-inventory.json`
- `outer-mounts-before.txt`, `outer-mounts-after.txt`

All guest execution, guest-root authority, ownership projection, persistent
ownership policy, production filesystem replacement, package lifecycle and
security-sandbox qualification fields remain false, including when every native
candidate check succeeds.

## Host controls and provenance

Run the ordinary controls with:

```sh
timeout -s KILL 60 python3 -I -B tools/upstream-sudo/managed-volume-backend/tests.py
```

These controls exercise guarded invocation, receipt parsing and failure
retention with labeled synthetic receipts, and compile the actual C helper for
ordinary guard/primitive tests. A focused host-only syscall replacement checks
that the actual observation function retains metadata changed during handle
encoding without rejecting the subsequent stable read. It is not an OverlayFS
measurement. Missing tools, skipped controls and an empty suite must return
blocked rather than a green result.

The handle ABI regression also compiles the actual production `capture_handle`
body with a host-only syscall replacement. That replacement independently
applies the documented `EINVAL` rule when the request exceeds
`MAX_HANDLE_SZ`, and records the request, flags and number of calls. This
exposes the original 256-byte request in source
`9999b56f85bdcaf4bc00bf5ef7a0ad8549bdc8be`: with the 128-byte native header
maximum it is rejected before a handle can be returned. The corrected
production body requests 128 bytes under that header and makes the same single
`AT_EMPTY_PATH` call. A separate overflow control ensures that an alleged
successful size beyond the allocated capacity cannot be copied or accepted.

This observer correction does not change the 27 candidate feature requirements
or rewrite the first hosted receipt. That receipt separately observed a
symlink's native link count change from 1 to 2 across remount; unchanged
UID/GID/mode do not erase that failure. A parser regression retains both
affected metadata failures even when all synthetic handles succeed. The first
run's retained pre-copy readable FD did expose the changed bytes, which remains
an actual successful data observation. Neither the ABI seam nor that individual
data observation establishes all required native backend behavior.

The implementation follows the public [Linux OverlayFS
contract](https://docs.kernel.org/filesystems/overlayfs.html), the [opaque file
handle API](https://man7.org/linux/man-pages/man2/open_by_handle_at.2.html), and
this project's existing native-control supervisor/controller conventions.
Code and fixture data were written within this project; no third-party
implementation was imported. No restricted Apple material, Apple binary
instruction inspection, guest policy shortcut or upstream communication was
used.
