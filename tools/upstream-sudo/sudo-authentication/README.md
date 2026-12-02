# Authenticated execution through unchanged sudo

This suite invokes the selected unchanged upstream sudo as an ordinary guest
caller, supplies a disposable password through a real terminal, and observes
the command's identities and real PAM session accounting. It is distinct from
the direct PAM API fixture in `../pam-contracts` and the authentication-disabled
policy/command fixtures. No guest success is claimed by adding this suite or
by passing its host controls.

## Cases and observable evidence

| CTest case | Required result |
|---|---|
| `guest-sudo-auth.correct-password` | One actual password prompt; correct input permits the root command, which observes the active real PAM session. Sudo returns zero and the session is recorded as dead afterward. |
| `guest-sudo-auth.wrong-password` | A successful authenticated positive control first; then the same user and policy with the wrong password prompts once, reports one incorrect-password attempt, returns one, and never runs the command or leaves an active session. |
| `guest-sudo-auth.locked-account` | A successful authenticated positive control first; then the permitted caller whose private password field is `*` supplies a password and is explicitly rejected. No command or active session is permitted. This is password unavailability, not a directory lockout policy. |
| `guest-sudo-auth.unknown-account` | A successful authenticated positive control first; then the reserved absent invoking UID is explicitly rejected by sudo before PAM. There is no prompt, command or session. The raw PAM fixture separately checks `PAM_USER_UNKNOWN` for an unknown name. |
| `guest-sudo-auth.session-close` | A successful password-authenticated command pauses while both it and the parent observe the real root session. After release, sudo exits and its corresponding accounting record must be dead, with no active record left on the invoking terminal. |

Every case executes the positive path. A missing module, broken backend,
conversation error, failed privilege drop or authentication-disabled policy
therefore fails the case. A generic nonzero status cannot qualify a password
denial. The selected sudo version's explicit C-locale diagnostics distinguish
incorrect-password rejection from unrelated errors. `-k` and the policy's zero
timestamp timeout require a fresh authentication; the driver also rejects
success without exactly one password prompt.

The real session observation uses the original invoking PTY supplied to PAM.
Sudo changes `PAM_USER` to the root runas account before session setup, so the
record must identify `root` and the sudo process. The ordinary command checks
that record through public utmpx APIs while executing as UID/GID zero and checks
`SUDO_UID`/`SUDO_GID` against the actual caller. The parent independently checks
the active entry before allowing the command to finish, then checks the public
dead-process record after sudo exits. A successful `pam_close_session` return
alone cannot satisfy this check. The terminal must begin without an active
record; each attempt allocates its own PTY.

## Prerequisites and privilege boundary

Use an integration-owned disposable guest prefix and a matched installed
runtime. Record its source revisions, installed images, service/module hashes,
account stage and active policy under the same candidate receipt. The separate
ownership/set-ID and live-runtime gates must pass independently; this driver
does not implement or qualify those mechanisms.

Prepare and install the accounts through the reviewed
[`prepare-account.py` workflow](../pam-contracts/ACCOUNT-FIXTURE.md). Required
manifest values are the valid account stem, `first_uid`, `gid`, and
`unknown_uid = first_uid + 3`. The locked account is `first_uid + 1`; the denied
shell account remains part of the raw PAM matrix. Startup, shutdown, stopped
runtime verification, installation and exact restoration belong to the caller.

Install these two signed images through the selected guest ownership mechanism:

- `/opt/darling-sudo-auth/sudo-auth-contract`: the genuine root-owned set-ID
  fixture entry, entered by an ordinary guest user. The integration fixture
  uses mode `4755`; its actual guest metadata must be independently checked.
- `/opt/darling-sudo-auth/session-probe`: an ordinary root-owned mode-`0755`
  command. It never changes identities or launches another program.

The driver requires real UID nonzero and effective UID zero. It reads only the
two fixed private fixture paths `/opt/darling-pam-contracts/correct-password`
and `/opt/darling-pam-contracts/wrong-password`; other input paths are rejected.
Files must be regular, private, nonempty, bounded, distinct, and not final
symlinks. Credentials never appear in arguments, environment values or logs.

For each attempt, a child creates a controlling terminal and uses the existing
documented `setgroups`, `setgid` and privileged `setuid` interfaces to construct
the disposable caller. It then requires real/effective UID and GID, and the
complete supplementary group list, to equal that ordinary caller's values. It
also requires that `setuid(0)` fails with `EPERM`. Immediately before `execve`
it writes those identities to a private close-on-exec pipe. Sudo receives a
small explicit environment with a standard `PATH`, `LC_ALL=C` and `TERM=dumb`.
No fake sudo bootstrap or saved-ID restoration establishes the entry state.

The parent responds to the exact requested prompt only after the actual
terminal's `ECHO` and `ECHONL` flags are off. It writes one password and newline,
then allows no further password prompts. Even if a broken command echoes a
password, the driver prints none of the captured terminal data. Logs contain
only fixed assertion messages, nonsecret identities and counts/statuses. Parent
and child copies of password buffers are cleared. Each attempt has a 15-second
deadline and cleans up its own child/process group on failure; the external
bounded runner and owned-runtime cleanup remain mandatory.

## Separate password-required policy

Stage the authenticated policy with:

```sh
python3 tools/upstream-sudo/sudo-authentication/prepare-policy.py \
  --account-manifest "$account_stage/manifest.json" \
  --output "$auth_policy_stage" \
  --pam-service darling-sudo-test
```

The stage contains a private manifest and `sudoers` with requested guest owner
`0:0`, mode `0440`, and a digest tied to the account-stage manifest. Only the
valid and locked caller IDs may run the fixed session probe as UID/GID zero,
with `PASSWD`. Authentication, PAM credential/session calls and sudo's PTY stay
enabled. Sudo's separate `set_utmp` facility is disabled to isolate the real PAM
module's accounting on the original terminal. Password retries are limited to
one, timestamps cannot bypass authentication, and target/root-password modes
are disabled. The authentication-disabled policy must be replaced while the
runtime is stopped and restored afterward through the caller's guarded policy
transaction.

The default service is the separately installed `darling-sudo-test` profile.
To exercise the explicitly staged `/etc/pam.d/sudo` alias, use
`--pam-service sudo` and prepare the account stage with
`--include-sudo-service`. Both profiles use real `pam_opendirectory` auth/account
and `pam_uwtmp` session operations. The account fixture documents module and
utmpx storage dependencies. This suite qualifies only terminal sessions; it
does not establish a working nonterminal PAM service, password changes,
directory expiration/lockout policy or launchd session switching.

## Build and register

Use the matching source SDK and cross compiler, then ad-hoc-sign both images.
Both sources request `_DARWIN_C_SOURCE` so documented Darwin file and terminal
extensions are exposed under the strict POSIX compilation mode. Link
`sudo-auth-contract.c` with `-lutil`; `session-probe.c` uses ordinary system
libraries. No direct `-lpam` is needed: unchanged sudo is the PAM client.

The standalone CMake project registers already-built, already-installed images:

```sh
cmake -S tools/upstream-sudo/sudo-authentication -B "$auth_ctest" \
  -DGUEST_RUNNER="$recipe/contracts/run-contract.sh;$launcher" \
  -DSUDO_GUEST_BINARY=/opt/sudo-upstream/bin/sudo \
  -DSUDO_AUTH_GUEST_BINARY=/opt/darling-sudo-auth/sudo-auth-contract \
  -DSUDO_AUTH_PROBE_GUEST_BINARY=/opt/darling-sudo-auth/session-probe \
  -DPAM_FIXTURE_USER=darling-sudo-test-auth \
  -DPAM_FIXTURE_UID=60010 -DPAM_FIXTURE_GID=60020 -DPAM_UNKNOWN_UID=60013 \
  -DPAM_CORRECT_PASSWORD_FILE=/opt/darling-pam-contracts/correct-password \
  -DPAM_WRONG_PASSWORD_FILE=/opt/darling-pam-contracts/wrong-password
```

Use `/usr/bin/sudo` for normal-layout qualification. All five tests run serially,
require their exact zero-failure marker and reject `FAIL:`. The outer guest
timeout is 60 seconds and CTest's is 90 seconds. A summary has the form
`SUDO_AUTH_CONTRACT_RESULT case=wrong-password checks=N failures=0`; the
integration collector must bind the actual JUnit result and installed-input
receipt to the same runtime phase. A stage manifest or CTest discovery is not
an executed guest result.

## Host controls and provenance

`python3 tools/upstream-sudo/sudo-authentication/tests.py` builds the real driver
and probe with an explicit test-only interposition object and a transport
stand-in. The 24 controls use real host PTYs but simulate identities, account
lookups and utmpx records. They never change host credentials, call host PAM,
run host sudo or write the host accounting database. The production program has
no environment switch to enable those substitutes. Control-only paths and
synthetic credentials never qualify authentication.

The controls reject a bypassed prompt, echoed input, backend/conversation
errors, incorrectly accepted passwords/locked accounts, a generic unknown-user
error, an unexpected existing unknown account, incorrect command status,
failed or incomplete credential drops, missing/wrong session records and
missing session cleanup. They also check that a deliberate synthetic password
echo never reaches the driver's logs and that arbitrary private-file paths are
rejected. `test-policy.py` separately validates policy preparation and can use
the pinned native visudo/testsudoers tools; native parser results are policy
evidence only.

This independently written fixture follows the public interfaces and selected
open-source implementation contracts:

- [Pinned sudo invocation manual](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/docs/sudo.man.in)
  and [sudoers manual](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/docs/sudoers.man.in).
- [Pinned sudo PAM client](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/plugins/sudoers/auth/pam.c),
  its runas session identity and cleanup, and
  [ordinary caller lookup](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/src/sudo.c).
- [Selected public utmpx contract](https://github.com/burdettadam/darling-Libc/blob/9f761b94f48513692bb0dd7c30b948ceb7bd6843/gen/NetBSD/endutxent.3)
  and the PAM module/account sources linked from `ACCOUNT-FIXTURE.md`.

No authentication backend, session module or crypto implementation is copied,
modified or supplied here. No restricted Apple source or binary inspection was
used, and no new third-party dependency is introduced.
