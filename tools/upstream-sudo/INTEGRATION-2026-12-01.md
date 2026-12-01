# Matched runtime integration, 2026-12-01

**Result: upstream sudo builds and runs far enough to expose general guest API
failures. Replacement is not qualified.** No upstream PR or issue was opened.

## Source and execution

The [full public-fork run][run] used Darling root
[`41436185eced37b0de1ddc1adf2fc392db05d9c2`][root], `COMPONENTS=cli`, x86_64,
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
| Existing host CTests | 103 of 105 passed. `debian_packaging` and `rpm_packaging` failed. |
| Upstream sudo recipe | All 7 CTests passed, including the actual unchanged-source build, staging and signing. |
| Fresh-prefix ordinary-user contracts | All 4 cases executed and failed their required assertions; counts below. |
| Separate fresh-prefix sudo diagnostics | Executed after the first runtime shut down. Ordinary sudo and bootstrap diagnostics expose ownership/access failures. |
| Shutdown and survivor checks | Completed successfully for both prefixes. |
| Successful authentication and command execution | Not reached. Policy access fails first. |

The build workflow step is red because it also requires all host CTests. That
aggregate failure must not be described as a compiler or linker failure.
The recipe and guest stages retain their independent results.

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

## Next comparison

The next integration revision adds the ordinary file-object lifecycle CTest
and prints the generated sudo credential feature macros. This run did not
retain those macros, so the exact selected `setresuid`/`setreuid`/`seteuid`
fallback must not be inferred solely from sudo's source conditionals.

Keep the packaging correction separate from the credential/API branches. The
full [replacement gate](SERIES.md#replacement-acceptance-gate) still requires
coherent identity and tokens, fork/exec/taint, persistent ownership and access,
real positive and negative PAM tests, policy enforcement, sessions, signals,
PTY behavior and fresh/existing-prefix packaging validation on one matched
source/runtime cohort.

[run]: https://github.com/burdettadam/darling/actions/runs/46712398156/job/142875146699
[root]: https://github.com/burdettadam/darling/commit/41436185eced37b0de1ddc1adf2fc392db05d9c2
