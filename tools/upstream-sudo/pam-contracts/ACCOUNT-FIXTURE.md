# Disposable guest account and session fixture

The selected Libinfo file backend already reads `/etc/passwd` for ordinary
callers and `/etc/master.passwd` for effective guest UID 0. OpenDirectory's local
backend uses that normal lookup and the existing `crypt` function when verifying
a password. The fixture therefore uses the existing account files and APIs;
there is no new password backend and no host account is changed or authenticated.

`prepare-account.py` reads the account files of an initialized, stopped,
integration-owned prefix and creates a separate stage. It does not install,
restart or change the prefix. The command-line entry point requires both input
prefix and output stage to live under `SUDO_DARLING_EXPERIMENT`.

```sh
python3 tools/upstream-sudo/pam-contracts/prepare-account.py \
  --prefix "$SUDO_DARLING_EXPERIMENT/pam/prefix" \
  --output "$SUDO_DARLING_EXPERIMENT/pam/account-stage" \
  --uid 60010 --gid 60020
```

The UID and the next three UIDs, group ID, all account names and the reserved
unknown-account name must be absent from the prefix. A group ID already used as
an existing user's primary group also conflicts. New service, password and home
paths must not exist, and their parents must not be symlinks. The output stage
must be separate from the prefix. Existing records remain
byte-for-byte unchanged. The stage supplies these disposable records:

| Account role | Account input |
|---|---|
| Valid | Real randomly generated password hash, `/bin/sh`, ordinary UID and home. |
| Locked password | `*` in the master password field; no usable hash. This tests password unavailability, not a directory account-lockout policy. |
| Denied shell | The valid fixture hash with `/usr/bin/false`; the existing OpenDirectory PAM account check rejects this shell. |
| Unknown | Reserved name and `first_uid + 3`, deliberately absent from both account files. |

The host's existing `crypt` library generates the fixture hash through its public
interface, using the two-character salt format documented by the selected guest
Libc. Both passwords are newly generated, disposable eight-character inputs;
the correct one is checked against the resulting hash and the wrong one is
checked to differ. No cryptographic implementation is supplied. This selects a
compatible test fixture format, not a production password-storage policy. The
ordinary passwd file contains only `*`; the hash appears only in the private
master file. Passwords are saved in mode-0600 files, never arguments,
environment values or console output.

## Service and session scope

The stage contains a separate `/etc/pam.d/darling-sudo-test` profile:

```text
auth required pam_opendirectory.so.2
account required pam_opendirectory.so.2
password required pam_deny.so.2
session required pam_uwtmp.so.2
```

The existing default `other` profile is untouched. By default the normal `sudo`
service is untouched as well. Explicit `--include-sudo-service` also stages the
same profile at `/etc/pam.d/sudo`, provided that path does not already exist;
the manifest includes it in `files` and `must_be_absent`. Both copies require
the same real modules and have the same terminal-session limitation.
The profile requires a real password check and OpenDirectory account check. Its
session component is the existing `pam_uwtmp` implementation: it writes a user
session record and closes it or restores the previous terminal record. It needs
a real terminal name supplied as `PAM_TTY` and working guest utmpx storage. This
is a terminal-session fixture; it does not claim support for sudo commands
without a terminal, directory lockout policies, account expiration, password
changes or launchd session switching.

Required installed components are:

- `/usr/lib/libpam.2.dylib` and its ordinary libSystem dependencies.
- `/usr/lib/pam/pam_opendirectory.so.2`, including its existing Foundation,
  OpenDirectory, ConfigurationProfiles and Objective-C dependencies.
- `/usr/lib/pam/pam_uwtmp.so.2`, the normal Libc utmpx implementation and writable
  guest accounting storage.
- `/usr/lib/pam/pam_deny.so.2` for the deliberately unsupported password-change
  stack.

The profile does not use `pam_permit`, `nullok`, disabled account checks,
`pam_unix`'s empty account/session methods or a fabricated test module.

## Execute the real account and session matrix

Build and sign `pam-contract.c` with the matched guest SDK, linking `-lpam
-lutil` as in [AUTHENTICATION.md](../AUTHENTICATION.md). The installed fixture
binary must enter through the validated guest privilege path with an ordinary
real UID and effective UID zero. This is needed for the existing private
password-file backend and session accounting. The extended driver rejects an
unprivileged invocation or a root-to-root bootstrap; it does not supply the
privilege mechanism.

Supply these guest arguments through the bounded integration runner:

```text
/opt/darling-pam-contracts/pam-contract darling-sudo-test darling-sudo-test-auth
  /opt/darling-pam-contracts/correct-password
  /opt/darling-pam-contracts/wrong-password
  --fixture-accounts --utmpx-session
```

The argument block shows one invocation split across lines for readability.
Only password-file paths appear in arguments. The standalone CMake project
supports `PAM_FIXTURE_ACCOUNTS=ON` and `PAM_UTMPX_SESSION=ON` to append these
flags. Use `PAM_SERVICE=darling-sudo-test` and the actual selected account stem.

The five transactions require a correct-password success, a wrong-password
`PAM_AUTH_ERR`, a locked-password `PAM_AUTH_ERR`, an unknown-name
`PAM_USER_UNKNOWN`, and a successful authentication followed by
`PAM_PERM_DENIED` for the denied shell. Each transaction checks its own
conversation and teardown; denied transactions never establish credentials.
Missing modules or a broken backend fail the positive transaction and cannot
qualify password denial.

The driver opens a real PTY and passes its actual terminal name as `PAM_TTY`.
It reads the public utmpx interface before session setup, immediately after open,
and after close. Open must expose a `USER_PROCESS` entry for the requested user
and fixture PID. Close must restore a prior `USER_PROCESS` entry, if present; otherwise
it must remove the active entry and expose a corresponding `DEAD_PROCESS`
record. Dead records are matched by ID and PID, because user and terminal fields
are not meaningful for that record type. Session return codes alone are not
enough to pass. Both PTY descriptors close on every completed path.
An unexpected preexisting `LOGIN_PROCESS` record is outside this fresh-PTY
fixture's scope and fails before PAM setup; the selected module preserves that
record type instead of changing it to `USER_PROCESS`.

The final marker includes `account_matrix=requested session_accounting=utmpx`.
A zero-failure marker without those fields does not qualify this extended
fixture. Save the full bounded run log and final exit status with the same
candidate receipt as the account stage, installed profile and module images.

## Installation and restoration boundary

The fixture stage has `installed=false` and `authentication_qualified=false`.
Its manifest records requested **guest** UID/GID/mode values. Native staging
ownership is not guest ownership evidence. Install using the selected guest
ownership mechanism only after the owned runtime has stopped, and verify the
guest view before testing. Neither this tool nor its host tests implement or
relax that ownership boundary.

The launcher first needs to initialize the fresh prefix, because startup creates
the base account files. Shut it down and verify no owned processes remain before
preparing or installing the fixture. Compare the original account-file hashes
with `source_sha256` immediately before installation; a mismatch requires a new
stage. Check every `must_be_absent` destination again and reject existing files
or symlink parents. `source_native_metadata` records the original host-view
modes and IDs for restoration; it does not establish guest identity. Record the
original guest metadata separately through the selected ownership mechanism.
Keep the signed binary, service/module hashes and source/runtime receipt
with the run. The real PAM driver must be entered through the validated guest
privilege path; a shim bootstrap is not qualification.

After the run, stop and verify the owned runtime again. Restore the exact three
account snapshots from `originals/` and their recorded metadata; remove only the explicitly created service,
password fixtures and new home directories from the host. Before restoring,
confirm that the installed account-file hashes still match this stage so another
writer's changes cannot be overwritten. The original snapshots and staged
credentials stay within the private disposable work directory and are removed
with it after restoration. A complete fresh-prefix cleanup may instead discard
that entire owned prefix after shutdown. No guest-side deletion is needed.

## Evidence and provenance

`test-account.py` verifies real crypt round trips, private modes, exact source
preservation and backups, collision checks, malformed input rejection and
symlink rejection without installing any account. These are preparation checks,
not guest authentication results.

The implementation follows the selected public sources and manuals:

- [Libinfo file account backend](https://github.com/darlinghq/darling-Libinfo/blob/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj/file_module.c).
- [Existing OpenDirectory local backend](https://github.com/burdettadam/darling/blob/c5a461469684328fa5fb47a4b9c9c4e192cbf0ba/src/frameworks/OpenDirectory/CFOpenDirectory/src/CFOpenDirectoryLocal.c).
- [Selected guest crypt manual](https://github.com/burdettadam/darling-Libc/blob/9f761b94f48513692bb0dd7c30b948ceb7bd6843/gen/crypt.3).
- [Public guest utmpx interface and accounting semantics](https://github.com/burdettadam/darling-Libc/blob/9f761b94f48513692bb0dd7c30b948ceb7bd6843/gen/NetBSD/endutxent.3).
- [Existing OpenDirectory PAM module](https://github.com/darlinghq/darling-pam_modules/blob/241bbee0da845d1dfebc747b16a62aaed22f165b/modules/pam_opendirectory/pam_opendirectory.m),
  [account checks](https://github.com/darlinghq/darling-pam_modules/blob/241bbee0da845d1dfebc747b16a62aaed22f165b/common/Common.c)
  and [session accounting module](https://github.com/darlinghq/darling-pam_modules/blob/241bbee0da845d1dfebc747b16a62aaed22f165b/modules/pam_uwtmp/pam_uwtmp.c).

Only public account interfaces, file formats and module behavior informed this
independently written preparation code. No existing module or cryptographic
implementation was copied or changed. No restricted Apple source or binary
inspection was used.
