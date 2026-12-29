# Ordinary CLI fork diagnostic

## Local systemd startup check

Use [systemd](systemd/) only in a fresh, disposable, networkless Linux VM.
Build the NonRoot CLI with `-DDARLING_NONROOT_NOTIFY=ON` and libsystemd.
Stage it and the verified upstream payload in the VM
image with all set-ID bits cleared. Keep the installed files root-owned.
Check that both LaunchDaemons directories contain only regular plists
without group or world write access. Before boot compare `sudo.conf`,
`sudoers`, `sudoers.dist` and `pam.d/sudo` in the image's `private/etc`
with their staged counterparts. Use only the empty staged state directories
under `private/var/db/sudo` and `private/var/run/sudo`, including the empty
`lectured` subdirectory. Never mount live host sudo state.

Use account `ordinary` (UID 1000) and group `darling` (GID 1000).
Copy `ordinary@.service` and both instance drop-in directories to
`/usr/lib/systemd/system/`. In the image also copy the check instance's
`ownership.conf` into `ordinary@owner.service.d/` so both units see the
same read-only files. Place `ordinary.sh`, `owner-guest.sh`, `expected-refusal.sh`
and `../contracts/run-contract.sh` in `/trial/` with mode 0644.
As in the indexed check, put a copy of the staged `etc/sudoers.dist`
in `/trial/system-policy.dist` (0644). Install the signed `account` and
`pam-tty` probes from `build.sh` in `/trial/` (0755). The copy is parser input only.
Leave the installed policy permissions unchanged.
Start `ordinary@owner.service`. Its dependencies run preparation and
check first. Require both to succeed with exit status zero. The check runs
the foreground launcher and its join-only clients in one mount namespace.
It requires the launcher to reap the server and return 137 after shutdown.

The preparation unit creates a stopped prefix. The check unit sees the
original daemon definitions, policy, PAM files and plugins through read-only binds.
This preserves ownership across the NonRoot copy without changing
launchctl's checks. The check interrupts a non-PTY command after both
the CLI and guest handlers are ready. It requires the guest trap's exit
status, then runs a fresh command under the same server PID. This does
not test replay after a lost reply or a privileged command.
The guest must start shellspawn and refuse unchanged
sudo with the exact non-setuid diagnostic. At ordinary IDs visudo must
parse the distribution copy and report permission denied for the installed
policy. The probe checks plugin interfaces and opens and closes the PAM
service without dispatching a facility or accepting prompts. After shutdown
the check requires a new server on the same prefix with the same guest
identity, file modes and refusal. State is read-only throughout. Writable
state, protected startup, authentication and privileged execution remain
outside this check.

The final owner unit starts the same prefix directly under PID 1.
`--foreground -- /guest/program [args...]` runs one startup command through
shellspawn inside that unit. The unit supplies the command and bounds its
runtime with `TimeoutStartSec`. Only the owner notifies systemd, after a
zero command exit and a live server check. The notification socket conveys
no authorization. Before readiness the guest script verifies real and
effective IDs, an empty installed supplementary group list for this fixture,
and preservation of both across directory lookup and PAM cancellation.
It also checks policy parsing and the exact upstream sudo refusal.

After `READY=1`, systemd runs `ExecStartPost` in a distinct mount namespace.
That client must be refused even with identical read-only binds. Require
the owner unit to reach `active/running`. Run `sh verify-owner.sh` from
the outer VM check as the only controller of this unit. In the image,
stage the script as `/trial/verify-owner.sh`, the binary below as
`/trial/owner-job` (0755) and util-linux `/usr/bin/setpriv` with its
runtime libraries. Create a root-only FIFO at `/trial/request` (0600).
Keep the directory and these files root-owned. Build from the repository
root with libsystemd development headers and the pinned server checkout.

```sh
server=src/external/darlingserver
c++ -std=gnu++17 -O2 -ffunction-sections -Wl,--gc-sections \
    -I"$server/internal-include" -I"$server/include" \
    tools/upstream-sudo/ordinary-fork/systemd/owner-job.cpp \
    "$server/src/utility.cpp" -lsystemd -o owner-job
```

The VM checker starts a direct ordinary child using setpriv before opening
PID 1's private socket. Only this child reads the FIFO for cancellation.
The supervisor transport pins the connecting process and socket under
`/trial` and checks the UID, GID and single marker. The client allows four
seconds for dispatch and waits separately for completion without resending.
These fixture replies describe only the fixed ordinary service job.

The checker rejects reuse of an active owner, disconnects during a fresh start,
waits for cleanup and retries on the same prefix. Require distinct systemd
invocations and fresh owner and server PIDs. During the matching start
job the requester pins the main process and records the invocation ID.
Completion requires the same live child of PID 1 with ordinary IDs, an
unchanged invocation, an active running unit and no queued job. Both completed starts repeat
the guest command and isolation check. Preparation and check remain active.
Each normal stop requires both PIDs to disappear and an inactive unit
with a successful result. The unit uses `KillMode=mixed` for forced cleanup of remaining
guest processes after the launcher exits. This checks service lifetime
and isolation. A client in
another unit cannot use this interface for normal guest commands.

### Combined supervisor and ordinary guest check

Use only in a disposable VM with both fixtures and a single ordinary
account for UID 1000. Keep the installed binaries at their normal paths.
Put the ordinary build of `darling`, `darlingserver`, `mldr` and `vchroot`
in root-owned `/opt/ordinary` (0700). Under the system unit directory
install `systemd/combined/native.conf` in `ordinary@.service.d/` and
`systemd/combined/supervisor.conf` in `ordinary@owner.service.d/` (0644).
Include the matching systemd user shutdown units, including `exit.target`
and `systemd-exit.service`, for the login sessions.

After the installed timeout check resumes polkit, run
`sh /trial/verify-installed.sh` from the outer VM checker using the
script in `systemd/combined/`. It requires the installed denial and
challenge services and the fixture policy at `/challenge.policy`.
It verifies separate native executables and loaders, checks that policy
refusals leave the running guest intact, then stops the supervisor and
requires a fresh owner on restart. Continue with `verify-owner.sh`.
For the server-loss check compare the helper executable with
`/opt/ordinary/darling` from outside the unit. These bindings exercise
ordinary lifecycle only. They do not authorize protected execution.

## Managed fork profiles

Request the `fork` or `birth` profile of Managed exec validation on Linux 7.3
on `burdettadam/darling` branch `work/sudo-managed-exec`. A push on that
branch can also request it with `[ci ordinary-fork]` or `[ci ordinary-birth]`. The job requires
the usual CI environment approval. It adds Ubuntu's `busybox-static` and
`cpio` to the existing managed VM dependencies for a minimal initramfs.

The workflow builds the x86_64 CLI from the checked-out pins with
`DARLING_TEST_ORDINARY_FORK_OPERATIONS=ON` by default. Dispatching only `fork`
with `default_fork=true` leaves that option unset and requires the normal OFF
cache value and no operation definition in the compiled objects. The report
identifies the implementation. Both choices run identical guest checks.
The workflow checks the launcher, both
loader installations, Server and guest inputs in a networkless VM.
The ordinary UID 1000 shell starts four batches of eight children.
The report requires 32 distinct successful waits, Darling shutdown,
guest power-off and QEMU reaping. The fork profile also builds unchanged
upstream sudo in the isolated layout. It checks ordinary ownership across a
prefix restart, valid and invalid visudo input, and the non-setuid refusal.
The disposable package includes all six upstream executables, the utility
library, four plugin bundles, two additional dylibs and the relative sudoedit
and library symlinks. All 13 Mach-O files must match the signing receipt.
After restart the guest resolves exports from sudoers, audit_json, group_file
and system_group without calling plugin callbacks. The intercept and noexec
libraries are checked as package files only.
After restart cvtsudoers, sudoreplay, sudo_logsrvd and sudo_sendlog must each
report the pinned version with -V. No log service is started.
The installed visudo also edits a disposable document with no authorization
rules. Its editor checks the temporary pathname, an empty environment value
and a multiline value. While the editor is running, a competing visudo must
exit with status 1. The isolated package requires the sudo.conf ownership
warning followed by the exact busy diagnostic. For a published generation,
set `DARLING_EDITOR_INSTALLATION=published` in the ordinary guest shell
before running the command checks. The editor requires a regular root-owned
sudo.conf with guest mode 0644 and only the exact busy diagnostic.
After the first edit, a new
visudo edits the replacement file. The guest verifies both sets of bytes,
successful reparsing and temporary file cleanup after each edit. The runner compares both installed policy files
with their original bytes.
After restart the same ordinary user runs the file identity contract under
`/opt`, including descriptor lifetime through unlink and pathname reuse.
The shared probe runner requires both successful exit and the exact result.
The ordinary guest builds a compressed package containing a cross-compiled
Mach-O object and installs it under a disposable target. Before and after
restart it checks the installed bytes and pkgutil receipt. It then uses
the installed xcrun and ld with automatic and explicit sysroots and runs
both outputs as the ordinary user. Compilation takes place on the build host.

For disposable prefixes that already contain signed sudo images, use the
ordinary harness to pass the absolute Linux prefix into the guest.

```sh
guest /bin/sh /Volumes/SystemRoot/trial/package.sh prepare object "$DPREFIX"
# After restarting the same prefix
guest /bin/sh /Volumes/SystemRoot/trial/package.sh verify object "$DPREFIX"
```

This exercises only the object package, receipt and linker. It cannot
satisfy the full sudo package checks.

A separate ordinary PAM caller uses the staged sudo service and a real PTY.
An observer process reads the live utmpx record without disturbing the
session module's stream. The caller must close the session, verify retirement
or restoration of the previous entry, and finish without a conversation.
This does not exercise authentication or credential establishment.
The birth profile runs only the original fork checks. Neither profile tests
privileged execution.

Manual `fork` runs with `default_fork=true` and `indexed_copy_up=true` also
boot a disposable indexed overlay. Only this build includes a test RPC
that takes no parameters. One ordinary Mach-O process checks a separate
private ext4 tree through the two Darwin stat layouts. Its inert sudoers
copy must match the staged bytes and the installer payload receipt. The
Server opens a readable control and must deny the same ordinary caller
read access to the declared 0:0 mode 0440 copy. The VM then checks
that native ownership, modes, hard links and contents stayed intact.
The indexed overlay copy-up and restart checks run in separate processes.
Passing the private stat probe does not qualify normal prefix ownership.
The selected fork refusal, production sudo provider and managed
replacement qualification remain unchanged.

Run `python3 -I -B tools/upstream-sudo/ordinary-fork/tests.py` for host
receipt controls. Host tests alone cannot produce the guest report.

On a configure, build or install failure, the job prints the existing
compiler and linker error windows followed by the transcript between
`FORK_BUILD_BEGIN` and `FORK_BUILD_END`. The header records the original
byte count and SHA-256. Above 32 MiB, `FORK_BUILD_TRUNCATED` and a workflow
error identify incomplete transport. The original build failure is retained.

Only `birth` enables `DARLING_TEST_FORK_BIRTH` on both Server and XNU.
It uses the same ordinary guest checks and records the compiled object
hashes. The review branch `work/ordinary-birth-integration-20261217`
accepts only manual dispatch of `birth`. Push triggers remain restricted
to `work/sudo-managed-exec`. Neither profile selects a managed filesystem.
