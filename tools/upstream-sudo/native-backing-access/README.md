# Native backing access experiment

This separate experiment compares two fixed native OverlayFS arrangements:

1. `baseline`: a read-only detached clone of an unmapped lower directory;
2. `mapped-lower`: the same recipe with a dedicated one-entry UID/GID mapping
   on that read-only lower clone, mapping native lower owner `0` to the ordinary
   caller's native UID/GID.

The upper and work directories remain owned by the ordinary native caller.
The merged overlay is not ID-mapped. The actor remains in the original native
user namespace. Neither lane runs Darling, a guest executable, a package
installer, or an arbitrary command.

**This is measurement, not runtime activation or qualification.** Every guest,
guest-root, credential-lifecycle, privileged-exec, ownership-projection,
trusted-origin, installation-generation, replacement, package-lifecycle,
host-export-policy and general-sandbox qualification field is always false.
No production mount choice, ID map, guest metadata value, persistent format or
backend policy is selected by these files.

## Fixed operations and boundaries

The ordinary driver requires the public `burdettadam/darling` fork, exact ref
`refs/heads/test/sudo-native-backing-access`, exact workflow identity, an exact
40-character source commit, run ID/attempt, the standard GitHub-hosted Ubuntu
26.04 x86_64 runner, and a fresh canonical run-attempt directory in
`RUNNER_TEMP`. Local and private-repository contexts fail before compilation or
privilege use. There are no downloads, caches, artifact uploads or messages.
The separate workflow uses the existing `ci-approval` environment and is not
registered as a Darling host or guest acceptance gate.

The driver strictly compiles one native helper, inventories the native tools
and loader dependencies, then invokes only that helper through fixed
`sudo -n -- timeout -s KILL 80` commands. Each lane has its own initially empty,
ordinary-owned, mode-0700 fixture root. The helper accepts only that canonical
root, the ordinary UID/GID and one of the two fixed lane names; it accepts no
command or operation program.

A privileged supervisor pins the fresh root and starts a private mount/PID
namespace. It independently observes the namespace boundaries before allowing
setup, makes mount propagation private, and prepares inert fixtures. A
separate helper creates the mapping user namespace only in the mapped lane.
Its actual one-entry maps are read back, its namespace descriptor is retained,
and its process is reaped before the actor starts. No actor enters that user
namespace.

For each lane, `open_tree(OPEN_TREE_CLONE | OPEN_TREE_CLOEXEC | AT_EMPTY_PATH)`
clones the held original lower directory. `mount_setattr` requests read-only
mount attributes in both lanes, adding `MOUNT_ATTR_IDMAP` only in the mapped
lane. The clone is attached at the private `lower-view` mount point. The helper
records the held original/view native object identities, distinct conventional
mount IDs, actual mountinfo and observed read-only flag. It then uses that exact
held view FD as OverlayFS's lower input. The upper/work inputs are held FDs too.

The OverlayFS request retains `index=off` and retries without that option only
on `EINVAL`. Missing `index` in actual mount options stays unknown. A successful
configuration request is not substituted for an actual mount observation.
No FUSE, copy, alternate map, merged-mount map or other option is attempted as a
fallback.

The data actor closes inherited data/directory descriptors and standard streams,
leaving only two protocol pipes. It clears supplementary groups and all observed
capability sets, drops real/effective/saved UID/GID, checks filesystem IDs, sets
`no_new_privs`, and establishes `PDEATHSIG` after the drop. Before sending the
actor its go-ahead, the namespace supervisor compares all IDs and parentage with
`/proc`, checks the empty groups/capabilities, verifies the original user
namespace and retains a live pidfd. Every data open occurs after this handshake.
No privileged pre-opened data FD supplies an access result.

The thirteen operations, in fixed order, are:

| Operation | Fixed fixture and purpose |
|---|---|
| Merged read | Lower `0:0`, mode `0400`, known bytes |
| Merged search/read | Lower `0:0` directory `0700` containing a `0400` file |
| Merged write | Separate lower `0:0`, mode `0600`; fixed pwrite, truncate, fsync and readback |
| Merged read after write | Independently reopen the preceding merged name |
| Mode-zero read | Lower `0:0`, mode `0000`; must remain denied |
| Unmapped-owner read | Different native UID/GID, mode `0400`; must remain denied |
| Public lower read | Lower `0:0`, mode `0444`; must remain readable |
| Existing upper read | Existing caller-owned upper file, mode `0600` |
| Original lower read | Unmapped original `0400` file; must remain denied |
| Direct lower-view read | Observe the clone itself independently of overlay access |
| Direct lower-view write | Must be denied; the lower clone is read-only |
| Native host restrictive read | Separate unmapped `0:0`, mode `0400` fixture |
| Native host public read | Separate unmapped `0:0`, mode `0444` fixture |

The unmapped owner is `65534` unless it equals the caller, in which case it is
`65533`, independently for UID and GID. Fixture ancestry is traversable by the
actor; a blocked parent directory cannot masquerade as successful restrictive
file controls. The native host fixtures are outside the lower clone. They test
native unmapped access, **not actual guest `/Volumes/SystemRoot` routing**.

All access errors retain the operation stage and native errno. Mode-zero,
unmapped-owner and host restrictions are required controls, alongside genuinely
readable public files. A denial of the mapped positive read/write operation is
recorded as a false feature result, not a skipped test or a successful mapping.

## Source invariance and lifetime

The helper records complete bounded inventories of the fixed original lower,
upper and native host trees before assembly and after normal unmount. Source
invariance compares native type, device/inode, owner/group, mode, link count,
size, bytes, mtime and ctime. Read atime is excluded because observations can
change it. Native host and original lower invariance are required controls.
Upper changes are separate observations: a successful copy-up feature requires
actual changed upper bytes and an object distinct from the original lower.
The resulting native upper owner is reported independently.

If normal overlay unmount fails, no stopped-backing observation is claimed.
The outer supervisor still requires exact pidfd-observed SIGKILL termination of
the namespace init, reaping, no remaining children, and an unchanged outer mount
inventory. Only then may its bounded FD-relative walker clean the pinned
fixture. That walker refuses symlinks, mount crossings, unexpected top-level
names, excessive depth and excessive object counts. It does not recursively
remove an arbitrary pathname. The ordinary driver removes only the verified,
now-empty fixture root. A failed lifetime/cleanup proof leaves an explicit
failure rather than claiming cleanup.

The ordinary outer snapshot additionally compares selected namespace and
`/usr`, `/etc`, package-database identities, package status bytes, tool objects
and candidate source hashes. This is a bounded observation of those inputs;
it is **not a complete host filesystem inventory**.

## Capability and report semantics

`report.json` keeps the two lanes separate. `measurement_completed` means all
fixed observations were delivered with the required lifecycle evidence.
`controls_passed` separately records source invariance and negative/public
controls. Feature booleans describe native outcomes only. A completed lane can
therefore have false positive-access features; it does not hide divergence.
`lower_mapping_access_observed` is true only when both lanes pass their controls
and every mapped-lane feature was actually observed.

A required namespace, mount-clone, map-writing, attribute or OverlayFS operation
may be unavailable. The report preserves the exact stage/errno and marks the
lane blocked, with unmeasured features null. An errno such as `EINVAL` alone is
not proof that the entire filesystem or kernel lacks a feature. No alternate
production arrangement is selected. Malformed evidence, changed source inputs,
failed controls and incomplete cleanup produce failure. Workflow logs retain
both native logs, the report, compiler log and tool inventory; nothing is
uploaded as an artifact.

The experiment deliberately does not establish immutable image contents,
copy-up origin, alias preservation, installation generations, multi-owner
native access, full guest authorization, or access to mode-zero files. A
single invertible map cannot collapse several native owners onto one caller.
Even successful native access would require coherent guest authorization before
any runtime activation. Explicit intended guest UID/GID/mode declarations stay
independent of every native or mapped ownership observation here.

## Exact source binding

The candidate root starts from `bc011b4585fea54af2705c1f1099c0caccdd7faa` and
retains server gitlink `835fcaa7e2b5b672a7b31f15151c9819e689e10b`. Review inspected
that component's `src/darlingserver.cpp`, blob
`18bc4bb87c00a84f0ef56c78058a526f25997c47`, SHA-256
`d2067f038fe51abf42ad638b37237c3ae667ec9578c9d61b15d1abf0a74ff640`.
Its Root path provides the held lower/upper/work inputs and existing index retry.

The experiment adds its own read-only detached lower and optional fixed mapping;
it does not execute the production function or reproduce directory mirroring,
subsequent `MS_MOVE`, installed image setup or guest runtime. The driver verifies
the exact server gitlink and hashes committed bytes of this module, its workflow
and `.gitmodules` before/after execution. It does **not** check out or hash server
component source on the runner. The receipt records the reviewed source reference
and that runner limitation separately.

The supervisor/actor/status/snapshot/cleanup foundations are reused from this
project's `ownership-backend/probe.c` at the pinned root base. That existing
experiment and its workflow remain unchanged. New Linux operations and controls
were written from the public UAPI contracts; no external implementation code,
restricted Apple source or other restricted material was used.

Primary sources:

- [OverlayFS permission model and idmapped layers/overlay](https://docs.kernel.org/filesystems/overlayfs.html)
- [Linux idmapping translations](https://docs.kernel.org/filesystems/idmappings.html)
- [mount_setattr(2)](https://man7.org/linux/man-pages/man2/mount_setattr.2.html)
- [open_tree(2)](https://man7.org/linux/man-pages/man2/open_tree.2.html)
- [move_mount(2)](https://man7.org/linux/man-pages/man2/move_mount.2.html)
- [User namespace mapping constraints](https://man7.org/linux/man-pages/man7/user_namespaces.7.html)

Current documentation can describe capabilities newer than a particular runner.
The actual syscalls, topology and errors determine the experiment's observation.

## Ordinary controls

Run without privilege:

```sh
python3 -B tools/upstream-sudo/native-backing-access/tests.py
cc -std=c11 -Wall -Wextra -Werror -O2 \
  tools/upstream-sudo/native-backing-access/probe.c -o /tmp/native-backing-probe
```

The focused suite has 19 Python cases, including 51 compiled checks of actual
native helper bodies. It exercises real file descriptors, reads/writes, mode-zero
and final-link errors, descriptor scrubbing, `/proc` parsing, immutable metadata
comparison and bounded cleanup. Only the mount and selected mount-UAPI endpoints
are substituted in that fixture; its `close_range` call remains real. This
verifies exact arguments, failure ordering, borrowed-FD ownership and the
existing retry rule without performing a privileged mount.

Synthetic receipts independently test ordering, source/mount binding, the actor
handshake, separate capabilities/features, map bounds, public/negative controls,
copy-up evidence, malformed results and cleanup refusal. They are parser controls,
not native capability results. The suite refuses a root caller. No privileged
measurement was executed locally; actual namespace/mapping/OverlayFS behavior
remains pending the separately reviewed CI run.
