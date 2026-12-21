# Darwin credential pair contracts

This standalone CTest suite records `setreuid` and `setregid` behavior through
public APIs on a disposable macOS runner. It does not change Darling's Libc
wrappers, syscall dispatch, or server credential implementation. Its purpose is
to supply reproducible evidence before those layers implement paired updates.

## Fixture and isolation

The workflow builds our own executable, signs that executable, and installs a
temporary copy owned by UID/GID 0 with mode `6755`. CTest launches the copy as the
ordinary runner user. The program verifies the file metadata and its actual
real/effective IDs before making any credential changes. Apple's public
[`execve` manual][execve] documents that this launch also initializes both saved
IDs to 0. Running the probe itself through `sudo` would establish a different
fixture and is rejected by the real-ID checks.

Each pair call runs in a separate child of this unchanged initial process.
Privileged cases begin with `(real, effective, saved) = (R, 0, 0)`, where `R`
is the invoking user's UID or primary GID. Unprivileged cases first use
`seteuid` or `setegid` to establish `(R, A, 0)`. Group cases additionally drop
the effective UID to the invoking UID before testing unprivileged permissions.
`A = 61001` and `B = 61002` are numeric fixture IDs; no accounts or groups are
created. Invocations whose real IDs collide with either constant are rejected.

The executable only changes its disposable processes' credentials. It does not
write files, launch external programs, modify accounts, or change system
configuration. The workflow uses `sudo` only to install and remove the temporary
set-ID executable. Child alarms and a CTest timeout make incomplete observations
fail. A setup failure is a failure, rather than a skipped test.

## Cases and assertions

The following matrix runs once for user IDs and once for group IDs. A dash
means the public `-1` argument. For the first seven cases, the initial pair is
`(R, 0)` with effective UID 0. The remaining cases start at `(R, A)` without an
effective root UID.

| Case | Arguments | Expected real/effective IDs | Result |
| --- | --- | --- | --- |
| root-no-op | `(-, -)` | `(R, 0)` | success |
| root-effective-to-real | `(-, R)` | `(R, R)` | success |
| root-explicit-current-real | `(R, -)` | `(R, 0)` | success |
| root-real-only | `(A, -)` | `(A, 0)` | success |
| root-effective-only | `(-, A)` | `(R, A)` | success |
| root-both-different | `(A, B)` | `(A, B)` | success |
| root-both-same | `(A, A)` | `(A, A)` | success |
| unprivileged-no-op | `(-, -)` | `(R, A)` | success |
| unprivileged-swap | `(A, R)` | `(A, R)` | success |
| unprivileged-real-to-effective | `(A, -)` | `(A, A)` | success |
| unprivileged-effective-to-real | `(-, R)` | `(R, R)` | success |
| unprivileged-unrelated-real | `(B, -)` | group IDs unchanged; UID state recorded | `EPERM` |
| unprivileged-unrelated-effective | `(-, B)` | group IDs unchanged; UID state recorded | `EPERM` |
| unprivileged-partial-rejection | `(A, B)` | group IDs unchanged; UID state recorded | `EPERM` |
| unprivileged-saved-only | `(-, 0)` | observation only | observation only |

The real/effective assignments, `-1`, swap, and privilege checks derive from
Apple's archived [`setreuid`][setreuid] and [`setregid`][setregid] manuals.
The unchanged group IDs on failure are specified by the public
[POSIX `setregid`][posix-regid] contract. POSIX [`setreuid`][posix-reuid] and the
Apple pair pages do not state the corresponding UID failure guarantee
explicitly, so post-failure UID state is recorded as an unreviewed observation;
the documented `EPERM` result is still asserted. The saved ID is not asserted
after any pair call: Apple's pair manuals omit that update
rule, and its [Secure Coding Guide][access-control] describes it as complicated
and system dependent. That guide documents `seteuid` as preserving real and
saved IDs; the [`setuid` manual][setuid] supplies the effective-ID permission
checks used by the observations.

After each pair call, four more children independently normalize the effective
ID to the resulting real ID and then challenge targets `0`, `R`, `A`, and `B`
with `seteuid` or `setegid`. Group challenges first drop effective root UID.
Normalizing avoids confusing acceptance of the current effective ID with
acceptance of a saved ID. A target equal to the real ID is explicitly marked
`target_is_real=1`, since that result cannot distinguish a saved ID.

Every setter logs its arguments, return value, `errno`, and all four observable
real/effective IDs. `errno` is cleared before each call; its value on success is
recorded without being treated as an error. Saved-ID challenges have the label
`qualification=unreviewed`; their success or failure is evidence for review,
not an expected saved-ID transition. The saved-only pair case likewise makes
no assertion about acceptance. A broken fixture, abnormal child exit, invalid
API return shape, or failed documented assertion still fails the test.

## Running and interpreting the suite

Use the dedicated `test/darwin-credential-contracts` branch's
`darwin-credential-contracts.yaml` workflow. It only runs in the public
`burdettadam/darling` repository at that branch, behind `ci-approval`. Its
`macos-26-intel` and `macos-26` labels are standard public runners listed in
[GitHub's runner documentation][runners]. It has no cache or artifact upload.
The workflow contains the complete configure, build, fixture-installation,
CTest, and cleanup commands. The CMake project is independent of a Darling
build; `PAIR_FIXTURE`, `PAIR_REAL_UID`, and `PAIR_REAL_GID` are required inputs.
`ctest -N` discovers `darwin_credential_pairs` after configuration.

The job log records the macOS product/build version, Darwin kernel version,
architecture, fixture verification, all 30 cases, and each independent
challenge. A successful run establishes the asserted contracts for that
recorded platform. It does not establish older Darwin behavior, exhaust all
credential states, identify kernel internals, or qualify the sudo replacement.
Review the raw calls before deriving any saved-ID rule. Adopting an undocumented
security behavior still requires the explicit review required by `AGENTS.md`.

## Provenance

The test harness was written independently from the public contracts linked
above. No third-party implementation, restricted Apple source, disassembly, or
Apple binary inspection informed the code. Future evidence comes only from
executing this source against documented APIs, with inputs and platform details
recorded in the job log. There are no observations to claim until that run has
completed and been reviewed.

[execve]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
[setreuid]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setreuid.2.html
[setregid]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setregid.2.html
[setuid]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setuid.2.html
[access-control]: https://developer.apple.com/library/archive/documentation/Security/Conceptual/SecureCodingGuide/Articles/AccessControl.html
[posix-reuid]: https://pubs.opengroup.org/onlinepubs/9699919799/functions/setreuid.html
[posix-regid]: https://pubs.opengroup.org/onlinepubs/9699919799/functions/setregid.html
[runners]: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
