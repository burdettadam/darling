# Direct sudo command contracts

These seven guest CTests invoke the selected, unchanged upstream sudo directly
from an ordinary guest identity. No existing sudo shim or privileged launcher
starts the cases. The command probe never changes credentials: it observes the
identity and behavior supplied by sudo.

| Case | Observation |
|---|---|
| `argv` | Empty, spaced, leading-dash, punctuation, literal substitution and newline arguments retain their exact bytes. |
| `environment` | `env_reset` removes an unlisted variable, the selected `env_keep` variable survives, and sudo records the invoking UID, GID and account. |
| `pipe` | Stdin reaches the command including EOF; stdin and stdout are not terminals. |
| `pty` | The command receives terminal descriptors, an accessible controlling terminal and the foreground process group. |
| `exit` | The command's deliberate exit status 37 is returned by sudo. |
| `signal` and `signal-pty` | After the command announces readiness, SIGTERM sent to the sudo parent reaches the command. Its handler returns 73, which sudo preserves. The terminal case also requires the same terminal and foreground checks as `pty` before announcing readiness. |

Every case also verifies the runas real/effective UID and GID. Failure output,
wrong status, a missing completion receipt, timeout or excessive output fails the
test. A policy denial or a PAM/session setup error cannot be confused with the
command's expected nonzero status because the case-specific completion receipt
must also be present. Signals are sent only to processes created by this driver.
The driver has a 12-second deadline; the existing guest wrapper and CTest add
outer deadlines and preserve both guest and launcher status.

## Integration

Build `command-contract.c` and `command-probe.c` with the existing
`tools/upstream-sudo/darling-clang` recipe, matching installed guest libraries
and source SDK. Link the driver with `-lutil` for `openpty`, ad-hoc-sign both, and
stage them before starting the disposable prefix. Default guest paths are
`/opt/darling-command-contracts/command-contract` and
`/opt/darling-command-contracts/command-probe`.

The isolated command policy must permit the invoking numeric UID to run only
the probe as the requested UID/GID, with `env_reset` and
`env_keep += "DARLING_TEST_KEEP"`. The policy fixture generator accepts
`--command-probe` for this purpose. These command cases use `sudo -n`; their
NOPASSWD fixture is command coverage, not password authentication coverage. A
real account, credential/session service and the independent PAM suite remain
required for replacement qualification. No `pam_permit` or fake session module
is provided here.

Register the already-built images:

```sh
cmake -S tools/upstream-sudo/command-contracts -B "$work/command-ctest" \
  -DGUEST_RUNNER="$DARLING_SRC/tools/upstream-sudo/contracts/run-contract.sh;darling" \
  -DSUDO_GUEST_BINARY=/opt/sudo-upstream/bin/sudo \
  -DCOMMAND_CONTRACT_GUEST_BINARY=/opt/darling-command-contracts/command-contract \
  -DCOMMAND_PROBE_GUEST_BINARY=/opt/darling-command-contracts/command-probe \
  -DCOMMAND_TARGET_UID=0 -DCOMMAND_TARGET_GID=0
(cd "$work/command-ctest" && ctest --output-on-failure)
```

Repeat the same suite with `SUDO_GUEST_BINARY=/usr/bin/sudo` when the normal
installation layout is prepared. The caller owns startup, installation,
shutdown, survivor checks and host-side cleanup. Tests never delete guest files.

`python3 tools/upstream-sudo/command-contracts/tests.py` compiles the two programs
as host binaries and runs explicit driver controls. Its forwarding facade does
not authenticate or change IDs. Those tests verify that real command/terminal
observations and deliberate bad results are classified correctly; their success
does not qualify Darling, upstream sudo, PAM, guest credentials or packaging.

## Provenance

The expectations are independently written from the pinned upstream
[sudo manual](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/docs/sudo.man.in)
(command environment, process model, signals and exit status), the public POSIX
interfaces for `exec`, `waitpid`, `isatty`, `tcgetpgrp`, `sigaction` and `sigsuspend`,
and Darling's existing public `openpty` declarations. No external test fixture,
restricted Apple material or binary inspection was used. No production API,
ownership backend, process-lifecycle implementation or sudo source is changed.
