# Native backing access results — 2026-12-02

**The first actual CI measurement completed both lanes, passed every required
control, and observed all eight mapped-lower features.** An ordinary native
actor could read/search the restrictive mapped lower and write through
OverlayFS copy-up into a caller-owned upper object. The baseline denied those
restrictive operations. Original lower and native host fixtures remained
unchanged; restrictive host, mode-zero and unmapped-owner controls remained
denied. Both namespaces and fixture roots completed verified cleanup.

These are results for fixed inert native fixtures on the recorded runner. All
12 guest, authority, origin, generation, replacement, lifecycle and host-policy
qualification fields remain false. No production mapping/backend decision or
runtime activation follows from this result. The separate full integration
candidate `092e31bc` and its 146-case cohort are outside this report.

## Immutable source and run

| Evidence | Exact value |
|---|---|
| Repository / branch | Public `burdettadam/darling`, `test/sudo-native-backing-access` |
| Source commit | `d6183d1d1288fbda947c9d11813c08fcc0e58a84` |
| Source tree | `7f8661a92f308b5cb83bffb6f9b6c437b6d911af` |
| Parent | `bc011b4585fea54af2705c1f1099c0caccdd7faa` |
| Workflow | `Native backing access observations`, `.github/workflows/native-backing-access.yaml` |
| Workflow ID | `439017640` |
| Run / attempt | `47009214432` / `1` |
| Job | `143922387142`, `observe` |
| GitHub conclusion | `success`; all job steps completed successfully |
| Trigger | `push` |
| Run started | `2026-12-03T01:09:41Z` — December 2, 2026, 18:09:41 America/Denver |
| Run last updated | `2026-12-03T01:09:54Z` — December 2, 2026, 18:09:54 America/Denver |

Sources: [immutable candidate](https://github.com/burdettadam/darling/commit/d6183d1d1288fbda947c9d11813c08fcc0e58a84),
[workflow run](https://github.com/burdettadam/darling/actions/runs/47009214432),
[job and logs](https://github.com/burdettadam/darling/actions/runs/47009214432/job/143922387142),
and [run API record](https://api.github.com/repos/burdettadam/darling/actions/runs/47009214432).

The runner reported Ubuntu **26.04.1**, image `ubuntu-26.04` version
`20261129.15.1`, architecture `x86_64`, and kernel **`7.0.0-1020-azure`**,
`#21-Ubuntu SMP PREEMPT Tue Oct 27 22:34:38 UTC 2026`.
The ordinary control step passed **19/19 Python cases**, including **51/51
compiled actual-helper checks**, in 1.151 seconds. The measurement built its
exact native helper with `-std=c11 -Wall -Wextra -Werror -O2`; its build and both
native lane commands returned zero.

## What actually mounted

Both lanes used fresh, independent fixture trees. Original lower, upper, work
and native-host fixtures were on **ext4 `/dev/root`, device `8:1` / native
`st_dev=2049`, mount ID `255`** in their respective measurement namespaces.
The observed ext4 superblock options were:

```text
rw,discard,journal_async_commit,nobarrier,errors=remount-ro,commit=30,data=writeback
```

| Observation | Baseline | Mapped lower |
|---|---|---|
| Original lower directory `(dev, ino)` | `(2049, 8564265)` | `(2049, 8564266)` |
| Original native lower owner | `0:0` | `0:0` |
| Cloned lower mount ID | `292` | `292` |
| Actual cloned-lower mount options | `ro,relatime` | `ro,relatime,idmapped` |
| Cloned lower `(dev, ino)` | Same held lower object | Same held lower object |
| Owner observed through clone | `0:0` | `1001:1001` |
| Overlay mount ID / device | `295` / `0:57` | `295` / `0:57` |
| Overlay's own mount options | `rw,relatime` | `rw,relatime` |
| Merged overlay itself ID-mapped | No | No |

Mount IDs, namespace IDs and inode numbers are observations within each lane's
lifetime. The first lane was torn down before the second began; reused numbers
do not establish object or generation continuity between lanes.

In the mapped lane, the dedicated mapping namespace's actual UID and GID maps
were each exactly `0 1001 1`. Its helper exited with status zero and was reaped
before the data actor ran. The mapped lower was the actual held input to the
OverlayFS request, not a separately reopened original lower.

The first request with `index=off` succeeded in both lanes. The `EINVAL`-only
retry was therefore not used. Actual overlay super-options were:

```text
baseline:
rw,lowerdir=/proc/self/fd/4,upperdir=/proc/self/fd/7,workdir=/proc/self/fd/8,uuid=on,nouserxattr

mapped-lower:
rw,lowerdir=/proc/self/fd/4,upperdir=/proc/self/fd/7,workdir=/proc/self/fd/9,uuid=on,nouserxattr
```

Neither actual mountinfo record exposed an `index=` value. The report correctly
retained `observed_index: null`; the requested option is not substituted for an
observed effective value. This is a disposable fixture topology, not the
installed Darling lower, prefix placement or production `MS_MOVE` sequence.

## Actual actor and access results

Before any data open, each namespace supervisor independently observed the
actor's real/effective/saved/filesystem UID and GID as **1001**, supplementary
group count **0**, zero capability sets, `no_new_privs=1`, and the original
native user namespace. The actor also set and queried `PDEATHSIG=9` internally;
the supervisor checked that reported value, without an independent external
read of the death-signal setting. The baseline actor
was host PID `2511` under init `2510`; the mapped actor was `2518` under init
`2516`. Both actor processes exited with status zero and were reaped.

Every listed operation was attempted. Errors below occurred at the actual open
stage, before a data result was published.

| Fixed operation | Baseline result | Mapped-lower result |
|---|---|---|
| Root-owned lower `0400` read through merged view | `EACCES (13)` | Read expected 29 bytes |
| Search root-owned `0700` directory and read `0400` child | `EACCES (13)` | Read expected 29 bytes |
| Write root-owned lower `0600` file through merged view | `EACCES (13)` | Fixed write/truncate/fsync/readback succeeded |
| Reopen merged file after write | `EACCES (13)` | Read expected changed 26 bytes |
| Mode `0000` file | `EACCES (13)` | `EACCES (13)` |
| Restrictive unmapped-owner file | `EACCES (13)` | `EACCES (13)` |
| Public lower file | Read expected bytes | Read expected bytes |
| Existing caller-owned upper `0600` file | Read expected 23 bytes | Read expected 23 bytes |
| Restrictive original lower via unmapped path | `EACCES (13)` | `EACCES (13)` |
| Restrictive file through cloned lower directly | `EACCES (13)` | Read expected 29 bytes |
| Write through cloned lower directly | `EACCES (13)` | `EROFS (30)` |
| Restrictive unmapped native-host fixture | `EACCES (13)` | `EACCES (13)` |
| Public unmapped native-host fixture | Read expected bytes | Read expected bytes |

The host controls are inert native fixtures outside the lower clone. They
establish the recorded unmapped native access behavior, not execution of the
guest's `/Volumes/SystemRoot` resolver or complete host-export policy.

### Copy-up and unchanged backing data

The mapped lane's original lower `write` object remained native `0:0`, mode
`0600`, `(dev, ino)=(2049, 8564274)`, with the original 29-byte payload. After
normal overlay unmount, the actual upper `write` object was native
**`1001:1001`, mode `0600`, `(2049, 8564283)`**, with the changed 26-byte payload.
This is a distinct upper object with the expected data. The existing upper
file remained unchanged. The baseline created no upper `write` object.

Both lanes' complete fixed lower and native-host before/after dictionaries were
identical for recorded type, device/inode, owner/group, mode, link count, size,
bytes, mtime and ctime. Only read atime was excluded because the observations
can update it. The test did not measure hard-link aliases, rename/remount
identity, installation origin, persistent metadata or content immutability.

### Features and controls

| Reported feature | Baseline | Mapped lower |
|---|---|---|
| `lower_root_read` | false | true |
| `lower_directory_search` | false | true |
| `copy_up_write` | false | true |
| `copy_up_readback` | false | true |
| `copy_up_native_owner_is_caller` | false | true |
| `existing_upper_read` | true | true |
| `mapped_view_read` | false | true |
| `mapped_view_owner_is_caller` | false | true |

The baseline passed **13/13 controls** and the mapped lane **11/11 controls**.
The two extra baseline controls required restrictive access denial and unchanged
native lower ownership. All common source-invariance, mode-zero, unmapped-owner,
original-lower, native-host, public-file, read-only-view and existing-upper
controls passed. Thus both lane statuses were `completed`, both
`controls_passed` values were true, and the combined
`lower_mapping_access_observed` value was true. There were no reported problems,
blocked capabilities or fallback attempts.

## Cleanup and qualification boundary

Both lanes normally unmounted the overlay and lower view before stopped-backing
inspection. Each namespace init remained alive until the outer supervisor sent
SIGKILL through its retained pidfd. Both terminal observations, reaps and
`init_wait_status=9` checks succeeded; no children remained and outer mount
inventories were unchanged. The bounded FD-relative cleanup removed **17
objects** in the baseline and **18** in the mapped lane, after which both pinned
fixture roots were removed. The ordinary driver also reported its selected
outer namespace, directory, package-status, source and tool inputs unchanged.
Those selected checks are not a complete host filesystem inventory.

All of these report fields are false:

```text
filesystem_replacement_qualified
general_security_sandbox_qualified
guest_credential_lifecycle_qualified
guest_execution_qualified
guest_root_authority_qualified
host_export_policy_qualified
installation_generation_qualified
ownership_projection_qualified
package_lifecycle_qualified
persistent_ownership_policy_qualified
privileged_exec_qualified
trusted_image_origin_qualified
```

This result supplies actual evidence that the fixed lower-only mapping can
remove a native backing-access obstacle for the tested root-owned permissions
while keeping the tested original/host paths constrained. It does not select
that arrangement for production. Guest authorization, explicit installation
metadata admission, trusted object origin, updates/generations and remaining
native-access limitations still require their own coherent implementation.

## Evidence retention and hashes

The complete decoded GitHub job log was saved as
`ci47009214432-job143922387142.log`. The diagnostic groups were extracted by
removing only GitHub's timestamp/group wrappers. The reconstructed command logs
all match the SHA-256 values recorded by the running producer.

| Evidence | SHA-256 |
|---|---|
| Complete decoded job log | `e5adb4cacdeb3c67531f8019b4c45e7cd1ee75e5cf4ed7ad4b2ae80646614e0d` |
| Emitted `report.json` | `f068c487a62e034db0f219bc771090e09286732ec2ae5444d311b4eee9b58d90` |
| `baseline-native.log` | `d4bc4a7acef36d4c3caa4de914b7d52205753245d17f0e510b4199bb3bbe47e3` |
| `mapped-lower-native.log` | `92e004e4626ba1af1483092f83a9bb2f0d6409eb8a02f177e08caf1ccb40ddf2` |
| `tool-inventory.json` | `311616ec91739c9280a832899130afa246b3828d76507140856038aabb7c5349` |
| Executed native helper | `3daa30f87863d1499fbcc4cc98d3111883247b61468511ea8d67e6ae1dfce9b2` |

The saved run API metadata independently identifies the source commit, tree,
run/attempt and successful conclusion. The runner's bound source-file hashes
match the reviewed five-file payload:

| Candidate file | SHA-256 |
|---|---|
| `probe.c` | `2b488d58e73dd51314f13b5a4f1e1d281896217c0a413012f880c2a590d7371a` |
| `run.py` | `b78c1bce73bd9737f600ceba395c518c61d1dd47f7594d29e488eb52f6c1c584` |
| `tests.py` | `4880c0c757e93e5f6abe4532dfdc137158ded91150b9453446f4607ee618893d` |
| `README.md` | `f1068afd1bb9f02035c93eca7959560593159faf4c33703b04682647341456e1` |
| Experimental workflow | `d240edfd73b00896088ee72e9d8c314b12c68fe150432d0dceed95fe885c4429` |

The source record also binds server gitlink
`835fcaa7e2b5b672a7b31f15151c9819e689e10b`. Review inspected that component's
`src/darlingserver.cpp` blob `18bc4bb87c00a84f0ef56c78058a526f25997c47`, SHA-256
`d2067f038fe51abf42ad638b37237c3ae667ec9578c9d61b15d1abf0a74ff640`.
The runner did not check out or hash component source: it checked the exact
gitlink and hashed this experiment's committed root-tree files. Those are
separate evidence claims. The installed lower, production startup and guest
runtime were not executed by this experiment.
