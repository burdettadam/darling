# Matched runtime integration, 2026-12-01

**Result: upstream sudo builds and runs far enough to expose general guest API
failures. Replacement is not qualified.** No upstream PR or issue was opened.

## Source and execution

The [latest full public-fork run][run] used Darling root
[`52c3a1947b6703e95482af48ba59d087d1832862`][root], `COMPONENTS=cli`, x86_64,
and a normal complete source build and install on a standard Ubuntu 26.04
runner. The run retained the recursive gitlink receipt, installed-image hashes,
and the verified sudo input manifest in its log.

The runtime used the baseline server
`b116ade177273bb4edbf8d717cd234a8b87d1191`, XNU
`721dad4c7d1d5f7b95ad7a74d7b7148deb97ea73`, Libc
`9f761b94f48513692bb0dd7c30b948ceb7bd6843`, and the libutil header fix
`1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955`. The new credential state,
operations, token readers, client and fork-reservation branches were **not**
selected. These results are the baseline against which that cohort must be
tested, not evidence that those component changes passed a guest run.

Unchanged upstream sudo was v1.9.17p2, commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The recipe used the matching
source SDK, installed runtime, linker and signer, with PAM enabled.

## Results

| Gate | Observed result |
|---|---|
| Full CLI build and normal install | Passed. The earlier `hdiutil`/DiskArbitration link failure is resolved. |
| Existing host CTests | All 105 passed, including the repaired Debian and RPM packaging checks. |
| Upstream sudo recipe | All 7 CTests passed, including the actual unchanged-source build, staging and signing. |
| Ordinary file-object lifecycle | All 74 checks executed; 5 failed. The failures remain required assertions. |
| Fresh-prefix ordinary-user contracts | All 4 cases executed and failed their required assertions; counts below. |
| Separate fresh-prefix sudo diagnostics | Executed after the first runtime shut down. Ordinary sudo and bootstrap diagnostics expose ownership/access failures. |
| Shutdown and survivor checks | Completed successfully for both prefixes. |
| Successful authentication and command execution | Not reached. Policy access fails first. |

The build workflow step passed. The workflow is red because the file, privilege
and sudo diagnostics failed. The recipe and guest stages retain their
independent results.

The [preceding full run][previous-run] at root `41436185` completed the build and
all 7 sudo recipe tests but passed only 103/105 host CTests. The separate
[packaging repair][packaging] corrects the component-list expectations and
removes both host-test failures in this run. The baseline credential components
are unchanged, so the repeated guest failures below are not regressions from
the experimental server/XNU branches.

| Guest fixture | Checks | Failed assertions |
|---|---:|---:|
| Ordinary executable | 57 | 14 |
| Set-user-ID executable | 57 | 22 |
| Set-group-ID executable | 57 | 24 |
| Both set-ID bits | 57 | 28 |

The failures include unrelated-ID changes being accepted, real IDs changing
with effective IDs, missing executable set-ID transitions, incorrect taint,
unstable reported file ownership and denied guest-root access to the guest
private file. These counts include consequences of earlier failed transitions;
they are not counts of independent bugs. None is treated as an expected pass.

## File-object lifecycle evidence

The new ordinary-user fixture reported `FILE_IDENTITY_RESULT checks=74
failures=5`. It exposed these actual return-value errors:

| Operation | Observed | Required |
|---|---|---|
| Give an owned file to another UID through its descriptor | Success | `EPERM` |
| Give the same object to another UID through a hard-link pathname | Success | `EPERM` |
| `fchown` with an invalid descriptor and unchanged UID/GID sentinels | Success | `EBADF` |
| `chown` of a missing pathname with unchanged UID/GID sentinels | Success | `ENOENT` |
| Relative ownership change with an invalid directory descriptor | Success | `EBADF` |

The remaining checks passed, including path/descriptor agreement, hard links,
rename, chmod, removal of all names while a descriptor remains open, and name
reuse while that old object is still live. The success results from the rejected
ownership-change cases did not actually change the reported metadata. This
evidence does not qualify persistent guest ownership or a new storage backend;
it identifies incorrect behavior in the current ownership-operation stubs.

## Concrete sudo failures

The host verified the installed sudo image as owner/group `0:0`, mode `4755`,
and sudoers as `0:0`, mode `0440`. The ordinary guest user was UID/GID 1001.
From that guest, the same files were reported as owned by `1001:1001`.
Unchanged sudo rejected its configuration ownership and executable ownership.

Using Darling's old sudo shim solely for the separate bootstrap diagnostic
changed the reported identity to `0:0`; the reported file owners changed to
`0:0` too. Upstream sudo and `visudo` then failed to open sudoers with
`Permission denied`. This establishes two distinct problems: file ownership
queries depend on the observer's identity, and guest root does not acquire the
corresponding guest-file access. Changing mode bits or weakening sudo's policy
ownership checks would not implement those contracts.

The independent bootstrap credential program ran 48 checks and reported 6
failures. `seteuid(1)` changed the real UID and apparent file owner;
`setegid(1)` did the same for groups. Its `setreuid(0,1)` case also observed an
incorrect real UID and apparent owner. The initial bootstrap does not count as
normal set-ID execution or successful authentication.

## Sudo credential configuration

The actual generated `config.h` has `HAVE_SETRESUID` undefined and defines both
`HAVE_SETREUID` and `HAVE_SETEUID` as 1. This establishes the configured paired
UID path in the pinned sudo source, rather than assuming it from conditional
source text. The receipt also records that the queried `HAVE_SETRESGID`,
`HAVE_SETREGID`, `HAVE_SETEGID` and `HAVE_SETGROUPS` names are not present in this
configuration header. Their absence is not proof that the corresponding group
APIs are unavailable or unused; the source's actual group calls must be checked
separately. The selected `HAVE_SETREUID` branch in the pinned
[`plugins/sudoers/set_perms.c`][sudo-perms] calls `setregid` for paired group
changes and `sudo_setgroups` for supplementary groups. Both are therefore
relevant implementation dependencies despite those absent macro names.

## Next comparison

The next experimental cohort selects the server-backed credential and taint
changes with matching XNU clients, closes the unchecked legacy setter, and
declines the shared-memory Mach queue in favor of the existing RPC path. It
also adds four ordinary Mach IPC CTests. Those components and tests are not
part of the baseline results above. Their full build and guest behavior must be
recorded independently before claiming any improvement.

Keep the packaging correction separate from the credential/API branches. The
full [replacement gate](SERIES.md#replacement-acceptance-gate) still requires
coherent identity and tokens, fork/exec/taint, persistent ownership and access,
real positive and negative PAM tests, policy enforcement, sessions, signals,
PTY behavior and fresh/existing-prefix packaging validation on one matched
source/runtime cohort.

[run]: https://github.com/burdettadam/darling/actions/runs/46724368988/job/142918128134
[root]: https://github.com/burdettadam/darling/commit/52c3a1947b6703e95482af48ba59d087d1832862
[previous-run]: https://github.com/burdettadam/darling/actions/runs/46712398156/job/142875146699
[packaging]: https://github.com/burdettadam/darling/commit/f65aa3882c974f91f4bf14339633bd8b68ce5e5d
[sudo-perms]: https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/plugins/sudoers/set_perms.c#L849-L1165
