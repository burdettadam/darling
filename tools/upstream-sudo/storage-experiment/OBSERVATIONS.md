# First mounted storage experiment

The installed distribution backend does not satisfy the proposed Darling
storage requirements in either tested configuration. These are measured gaps
against [our requirements](README.md), not claims that fuse-overlayfs violates
its own contract. No production storage format or broker is selected.

## Exact inputs

- [Run 46732162422, job 142946184953](https://github.com/burdettadam/darling/actions/runs/46732162422/job/142946184953),
  executed 2026-12-01 at approximately 19:57 UTC.
- Fixture/workflow source:
  [`0e20eb7431654f15520642dca2852069f7a44620`](https://github.com/burdettadam/darling/commit/0e20eb7431654f15520642dca2852069f7a44620),
  tree `d415ac3f804457e207a191c2f8c68cd5e13fd618`.
- Public `ubuntu-26.04` runner; kernel `7.0.0-1020-azure`; native UID/GID
  `1001:1001`. Native access/xattr probes cleared supplementary groups.
- Distribution binary and source package: `fuse-overlayfs 1.14-1build2`,
  installed from `resolute/universe amd64v3` according to apt policy.
  Executable `/usr/bin/fuse-overlayfs` reported `1.13-dev`; this discrepancy is
  preserved, not normalized. FUSE library/fusermount3 `3.18.2`, kernel interface
  `7.45`.
- Executable SHA-256:
  `d2efb9164d97bf309a898563fd659d9312e07986c38702a9a012a7d709a70a5c`.
- Both lanes used fresh lower/upper/work directories, a native-root foreground
  daemon in a private mount namespace and `allow_other`. The second added
  `xattr_permissions=2`. Both actual mount records included
  `default_permissions,allow_other,user_id=0,group_id=0`.

The inspected `9afb0e41dae1d5ea782ff1aa2806729f746d60fc` source tree was not built
or tested in this run. These results apply to the recorded distribution binary
and options, not every version or mode of fuse-overlayfs.

## Counts from the original fixture

Each cell is **checks / failed checks**. Counts use the numbered CTest verbose
records once; `--output-on-failure` repeats failed-test output and is excluded.
The two backing/access rows are separate executions around the genuine restart.

| Phase | Native | Default | Override-stat |
|---|---:|---:|---:|
| Seed | 46 / 0 | 46 / 0 | 63 / 0 |
| Upper initialization | — | 3 / 0 | 5 / 0 |
| Object exercise | 119 / 0 | 119 / 4 | 119 / 5 |
| Native access / merged xattr probe | — | 9 / 0 | 21 / 4 |
| Backing inspection, first / second unmount | — | 7 / 0 each | 29 / 3 each |
| Raw protected-backing access, first / second | — | 9 / 0 each | 12 / 0 each |
| Outside host-file denial, first / second | — | 9 / 0 each | 9 / 0 each |
| Restart validation | 49 / 0 | 49 / 8 | 49 / 10 |
| **Total** | **214 / 0** | **276 / 12** | **357 / 25** |

Both mounted CTests failed, and both completed normal unmount, owned-daemon reap
and private-tree removal. The job failed through CTest exit 8. Failure counts
are assertion events, not independent defect counts.

## Concrete observations

1. **Open-but-unlinked descriptor state.** Both mounts reported link count `1`
   after the final name was removed; the native control reported `0`. The
   default descriptor retained `501:20`, mode `0640`. The override descriptor
   instead reported `0:0`, mode `0755`, although before unlink it reported
   `501:20`, mode `0640`. Identity and data checks continued to pass.
2. **Hard-link metadata and restart.** Immediately after changing `persistent`,
   its lower alias still reported `0:0`, mode `0644`, while the changed name
   reported `501:20`, mode `0640`. Later in that mount they agreed. After restart
   the alias again reported the old metadata, and subsequently looking up the
   renamed path also returned old metadata. Two content comparisons failed in
   each restarted lane. The recorded matching inode numbers therefore did not
   prove consistent metadata and data across names and restart.
3. **Symlink ownership.** Default mode preserved the requested link owner
   `502:21`. Override mode's successful ownership call left the visible link at
   `0:0`, both immediately and after restart. The target remained separately
   checked.
4. **Override-record exposure.** As native UID 1001, `getxattr` returned a
   seven-byte override record, `listxattr` exposed its name, and both set/remove
   returned success on separate logical `0666` probe files. This fails the
   proposed private-metadata requirement; it does not establish a complete
   privilege-escalation path.
5. **Copied-up backing ownership.** In override mode, the two inspected regular
   aliases and directory belonged to native `0:0`, mode `0755`, after each
   unmount; the required invoking-user owner was UID 1001. Their logical xattr
   records were present. Merely preserving those records did not preserve the
   proposed native-owner manageability. The upper root itself remained native
   `1001:1001`, mode `0700`.
6. **Preserved native access boundary.** Native UID 1001 could not open the
   logical root-owned `0400` file through either mount. It could read the
   override lane's prepared raw backing file (`1001:1001`, mode `0600`). A
   separate native-root-owned `0400` file outside managed storage stayed
   unreadable in both lanes. This demonstrates the distinction between readable
   backing storage and the missing guest-credential access bridge.

## Follow-up assertion and remaining work

The original fixture printed the override descriptor's changed UID/GID/mode
after final unlink but asserted only its identity and link count at that point.
The follow-up calls the existing metadata checker there, adding three assertions
for UID, GID and mode while retaining the link-count assertion. Its native
control now has **217 checks** (exercise 122). Those expanded counts are not the
counts of the original mounted run above; a new mounted run is required.

Keep the failures while evaluating reusable storage fixes. A broker must still
bind an authenticated caller snapshot and a pinned mount-domain/object to one
operation, protect internal metadata from guest APIs, and preserve host access
restrictions. Neither returning native owners nor enabling override-stat alone
can supply that contract. Runtime broker changes remain unimplemented.
