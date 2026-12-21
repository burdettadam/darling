# XNU exec caller controls

## Direct Mach-O descriptor handoff

The current caller uses matched protocol version 6. A direct Mach-O image keeps
the descriptor opened by `sys_open_nocancel` for classification, passes that
same descriptor in Checkout, and names it canonically in `__mldr_exec_fd` for
the loader. Checkout transfers a separate server reference; a successful native
exec transfers the caller's surviving local reference to the loader. The caller
does not reopen the pathname. The existing `sys_read_nocancel` advances the
open-file offset, so a consumer must use positional reads or normalize the offset
at its own boundary rather than assuming it starts at zero.

Before native exec, checked `F_GETFD` and `F_SETFD` clear only `FD_CLOEXEC` on the
owned image. Failure cancels the prepared attempt and closes the local image
and pipe endpoints. Every returned native-exec error likewise releases the
caller-owned image, including cancellation-write errors. Classification errors,
short images and listener-creation failures close their earlier owned reference.

Scripts close their classification descriptor and continue the existing
interpreter route, passing image descriptor `-1`. All managed routes remove
caller-supplied transition and image carriers; only direct Mach-O appends the
actual owned image descriptor. Native ELF routing and environment forwarding
retain their existing behavior. This establishes object continuity, not image
immutability, executable trust, guest ownership or a new set-ID policy.

The selected Bind reply in protocol 6 includes the standard-plan output fields
shared with the replacement loader. Bind requires `plan_none`, a zero mask and
three absent rights. Any unexpected received right is closed before the
existing exact-attempt cancellation path. The predecessor never executes the
native standard-slot installer: the optional ordinary preservation plan belongs
to the post-native-exec loader's Admit/Confirm interval. Thus a returning native
exec error preserves the old standard descriptors.

## Acknowledged failure and native rollback

After a successful managed Checkout, every returning post-checkout failure
with a complete tuple notifies and closes its listener, closes owned image and
handoff references, and sends `exec_cancel` for that exact Process/attempt. The
server's acknowledgement means this previously issued ID is absent from its
pending set. An already selected replacement is refused; an older completed ID
cannot be rolled back. The ordinary RPC envelope selects the caller's Process.
A zero/partial tuple or failed Checkout reply uses only the listener fallback.

The original negative native error remains the public result even if the
cancellation RPC is refused, interrupted or loses its reply. No retry converts
that error into acknowledgement. The native signal block saves the calling
thread's old mask and returns to it with `SIG_SETMASK`; previously blocked bits
are preserved. A signal preparation error stops before native exec and cancels
the prepared attempt. If restoring the mask itself fails, the caller preserves
the original error and listener fallback while avoiding a synchronous RPC under
the temporary exec block. This exceptional path does not claim successful mask
restoration or acknowledged retirement.

A borrowed process-lifetime writer that is already inheritable stays borrowed.
When it is close-on-exec, `F_DUPFD` creates a separately owned inheritable writer
and the private lifetime carrier names that duplicate. Native failure closes the
duplicate and leaves the original writer and flags untouched. Successful native
exec closes the original close-on-exec descriptor and the loader consumes the
duplicate using its existing lifetime route. Query/duplication failures stop
before native exec, preserve their original error and retire the prepared
checkout. This does not establish whole-process atomicity against arbitrary
concurrent descriptor closure or flags changes.

The native mechanisms follow the public
[`rt_sigprocmask` contract](https://man7.org/linux/man-pages/man2/sigprocmask.2.html)
and [descriptor flags contract](https://man7.org/linux/man-pages/man2/F_GETFD.2const.html).
The internal cancellation acknowledgement and its scope are specified in
[server controls](../../src/external/darlingserver/tests/exec-cancellation.md).
No new guest credential rule or public API is introduced.

## Running the actual-source controls

`run-xnu-exec-transition.py` compiles the actual `sys_execve` body and its
local helpers from
`src/external/xnu/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c`.
It reads that source once, prints its SHA-256, and extracts complete definitions
without changing their bodies. The fixture includes the current real vchroot
argument definition and shared `darlingserver/exec-transition.h`. Extraction or
compilation failure fails the test; there is no substitute implementation of
the exec caller and no skipped capability result.

Run from the root checkout:

```sh
python3 -B tests/mldr/run-xnu-exec-transition.py --cc cc
ASAN_OPTIONS=detect_leaks=0 python3 -B tests/mldr/run-xnu-exec-transition.py --cc cc --sanitize
```

The registered CTest is `mldr_xnu_exec_transition`. Its outer deadline is 60
seconds. The driver bounds compilation to 30 seconds, the original controls
to 15 and the separate kernel retry invocation to 10. The native fixture
also arms a ten-second alarm. Temporary image data is
created with mode 0600 under the driver's private directory. Each case removes
its prior files; the rename control also unlinks the original while its open
references remain live. The classification data is never executed.

The ordinary controls reuse the same argument and environment arrays after a
modeled missing path, then return `E2BIG` at the native boundary. They check
the loader prefix and the original guest argument bytes, including an empty
argument, spaces, a tab and UTF-8. The ordinary route preserves empty values
and repeated environment names in order. Both returns must leave the caller's
arrays untouched. The selected route tests its sealed environment separately.

## Linux argument-size failure and retry

After the ordinary controls pass, the driver runs the same host program with
`--kernel-retry`. Only this invocation forwards the caller's complete argument
and environment vectors to Linux `execve` on `/proc/self/exe`. The existing
512-byte diagnostic slots stay bounded. An argument longer than the host's
`_SC_ARG_MAX` must produce `E2BIG`. The test requires caller descriptor cleanup,
one listener failure byte followed by EOF and the exact first modeled
cancellation after signal-mask rollback.

This invocation also passes the extracted caller's mask operations to Linux
`rt_sigprocmask`. The predecessor starts with the fixture's S2C signal and
SIGUSR1 blocked in addition to any inherited bits. It checks the full mask
at each exec and requires the exact original mask at the cancellation call
and after `E2BIG`. The replacement checks for the inherited SIGUSR1 and all
three exec blocks before the monitor changes its mask. The internal signal
numbers are fixture values. This test does not run guest signal handlers.

The same process retries with short arguments and a second modeled attempt.
The replacement test program checks its PID, argument vector, transition
and the inherited image's device, inode, read-only access and header bytes.
The Server peer and errno conversion remain controlled.
This exercises the ordinary Linux error and retry through the extracted
caller. Guest cancellation and replacement still require the fixed VM.

### Native sudo monitor

On Linux, set `SUDO_SRC` to the pinned unmodified sudo tree and
`SUDO_HOST_BUILD` to its native `--disable-poll --disable-shared` build
with `lib/util/.libs/libsudo_util.a`. Run as an ordinary user.

```sh
python3 -I -B tests/mldr/run-xnu-exec-transition.py --sudo-monitor
python3 -I -B tests/mldr/run-xnu-exec-transition.py --sudo-monitor --selected-retry
python3 -I -B tests/mldr/run-xnu-exec-transition.py --sudo-monitor --selected-retry --xnu-wait
```

This optional mode links [the monitor fixture](../../tools/upstream-sudo/event-monitor.c)
into the retry binary. Two separate children call the XNU fixture directly
so no intermediate exec can close the monitor socket. Both check socket
identity and FD_CLOEXEC across E2BIG.

On Linux x86_64, add `--xnu-wait` to route the monitor translation unit's
`waitpid` calls and sudo's event backend through [the host adapter](xnu_monitor_wait.c)
and the pinned XNU `sys_wait4` and `sys_pselect`. The runner compiles the wait options, signal and errno
converters with Darwin constants. Linux `waitid(WNOWAIT)` remains an
independent observer. For these two direct children the status encodings
for a SIGTTIN stop and normal exits agree on both systems.

The adapter checks the native return against the XNU result on every wait.
It requires one exit and a final ECHILD per child. The retry also requires
two live-child checks and one SIGTTIN stop. This fixture has no tracees,
thread cancellation or startup suspension. It does not exercise guest
signal delivery or the live Server. Omit `--xnu-wait` for the libc control.

Use a native sudo build with `HAVE_PSELECT` for this mode. The runner links
the real event backend with `--wrap=pselect`. The error socket reader
uses a descriptor from 32 through 63. The retry channel uses two from
64 through 95. This exercises both complete native words and a final
32-bit Darwin word requiring private padding. The adapter checks a guard
after each set, counts the returned bits and rejects unrequested events.
Both cases must observe the error reader. The retry also requires high
descriptor reads and writes and an immediate poll. This covers sudo's
two-set calls with no signal mask or exception set.

The first child reads the foreground startup byte, runs the oversized
invocation and reports the native errno after rollback. It exits without
retrying. In the selected profile, any delayed failure notification must
leave no pending attempt. The host waits for exit with `waitid(WNOWAIT)`
before dispatch so both the error and the exit are ready. Sudo's monitor
must reap the child and the parent callback must receive `CMD_ERRNO` with
`E2BIG` even though the exit status is also available.

The second child exercises the retry. After cancellation and cleanup
the predecessor sends `C` over the separate socket on stdin and waits for
`R`. Before releasing it, the monitor requires the error event to be
pending and a nonblocking peek to report an open socket with no data.
Returning from this retry always fails. The replacement checks its
PID, arguments, attempt and image.
The monitor announces the child PID. After checking its image, the
replacement reports readiness over a separate socket on stdin and waits.
One nonblocking sudo event loop pass must remove the error event and
close its descriptor without reporting an errno. The test checks that
the child is still running before forwarding signals. This distinguishes
close-on-exec from a socket that stays open until process exit.
The replacement puts itself in a private process group and blocks SIGUSR1
and SIGUSR2 before reporting readiness. A separate event base runs sudo's
parent socket callbacks in the same host process, from the initial PID message
through the final status. The parent verifies the replacement group,
queues SIGUSR2 followed by SIGUSR1 and runs sudo's write callback once.
Each pass through the monitor's read callback must deliver one signal.
The child reports the number returned by `sigwait` on the separate socket
before the next pass.

With the replacement still waiting, a one-second alarm drives sudo's
`signal_cb_pty`. The utility supports one signal base per process, so this
parent callback shares the monitor's signal base with SIGCHLD. The parent
must queue one SIGALRM and forward it over the status socket. A recorder
in place of `terminate_command` checks the request targets the live
replacement group. The child continues into the next check. This tests
timeout routing only. The Linux runner keeps its independent deadline
while the fixture borrows the process alarm and restores the time left.

In the Linux caller test the monitor creates a private session and a
controlling PTY. After the timeout check, the replacement opens
`/dev/tty` and attempts a background read. The fixture observes the
SIGTTIN stop with `waitid(WNOWAIT)`, leaving sudo to collect and forward
the wait status. The user terminal is modeled as raw and in the foreground.
The command terminal and process groups are real. Sudo's parent callback
must queue SIGCONT_FG, and the monitor must put the replacement in the
foreground before the fixture supplies input. The fixture then requests
SIGCONT_BG to return the terminal to the monitor. The child verifies both
SIGCONT deliveries and foreground group IDs before release. The monitor
reaps the child and the parent must receive exit status zero. This checks
host job control only. Guest signal delivery remains unqualified.

The standalone build command in the fixture also exercises a direct
exit, a reported E2BIG, a successful retry with the same pre-exit EOF
check and a monitor that closes the socket after announcing the PID.
The parent must report ECONNRESET in the last case. Job suspension,
tracing and plugin callbacks abort if reached.

Adding `--selected-retry` exercises both retirement orders described below
under the same monitor. The replacement must restore the sealed environment
and check the new stack before it reports readiness. The fixture drives the
retry. It does not imply that sudo retries a failed exec. Linux supplies the
kernel and the RPC peer is modeled. This does not run the sudo CLI, policy
or a guest.

<a id="native-sudo-relay-with-darling-reads"></a>

### Native sudo relay with Darling reads and writes

On Linux x86_64, use the same unprivileged account and native sudo build
as the monitor above. The script uses the pinned XNU checkout under
`src/external/xnu`. Set `XNU_SRC` for a separate checkout of that revision.

```sh
sh tools/upstream-sudo/test-event-relay.sh
CC=gcc RELAY_SANITIZE=1 sh tools/upstream-sudo/test-event-relay.sh
```

The [I/O adapter](../../tools/upstream-sudo/event-relay-io.c) links
Darling's `sys_read`, ioctl wrapper and errno conversion into the XNU
terminal test and the [sudo relay](../../tools/upstream-sudo/event-relay.c).
The terminal test checks both directions of PTY closure and requires
background reads with ignored or blocked SIGTTIN to keep returning EIO.
The relay checks a nonblocking read on an empty master, then closes the
slave with output queued. Sudo retires the reader on either EOF or a fatal
error, so the test also requires a native EIO, a successful master query
and a zero return from Darling on that descriptor before the queue drains.

The relay also routes writes through Darling's `sys_write`. In a private
child, sudo feeds a full stdout pipe, retries after EAGAIN and writes
one page. The reader then exits with a second page queued. The test
checks EPIPE, retirement of both events, closure of the input pipe and
preservation of stdout. Sudo must restore the original SIGPIPE disposition
for both default and ignored signals.

Signal delivery and self-exec use Linux. The adapter assumes no pending
thread cancellation, sockets or BPF devices. These checks leave guest
execution open.

## Selected ordinary retry

Run the additional host profile from a checkout with matching XNU and Server
sources. It builds a separate caller with `DARLING_TEST_PUBLIC_PATH_QUERIES`.
The default invocation and registered CTest keep the original route.

```sh
python3 -I -B tests/mldr/run-xnu-exec-transition.py --selected-retry
```

The test links the actual XNU `exec_environment.c` and `user_memory.c`
helpers. It also compiles the pinned Server's `Process::cancelExecCheckout`
and `Process::noteExecFailed` with the Server's existing host Process fixture.
This profile needs a C++17 host compiler (`CXX_FOR_BUILD`, default `c++`) and
the Linux linker close wrapper. It uses the private classification file and
a controlled filesystem peer. The modeled Bind checks the attempt, image, standard slots
and close-on-exec flags, and reads the sealed read-only environment through
the shared protocol validator. The host adapter supplies the native page
size, formatting and Linux syscall interface.

- An oversized environment returns `E2BIG` before Checkout. The caller must
  close its temporary descriptors without sending a cancellation.
- A refused Bind must retire the environment, notify the listener and
  cancel the issued attempt without entering native exec.
- An oversized argument reaches Linux after Bind. The original process
  must retire its first snapshot and cancel the first attempt before retry.
  The short invocation runs only the host test binary. It checks the PID,
  image and second attempt. Each Bind checks the full sealed snapshot,
  including empty values, whitespace and repeated names in order. Neither
  native exec receives the guest entries as environment variables.

The replacement checks empty, spaced and UTF-8 arguments. It uses the
extracted `read_selected_environment` from `src/startup/mldr/mldr.c` and
the seal validator from `initial_image.c`. It closes the snapshot before
comparing the restored strings, their order and the final null pointer
with the retry vector. It also checks that the native environment remains
separate.

The replacement calls mldr's `mldr_remove_loader_argument` on the Linux
startup vector. It checks each relocated pointer and string, the argument
terminator and the cleared suffix before passing the relocated vector and
restored environment to the actual 64-bit stack builder. The stack checks
cover the argument count, both
pointer arrays, their terminators and the following Apple metadata.
`run-exec-transition.py` also exercises these checks for the 32-bit
layouts, comparing relocated strings in guest memory. The full guest
loader and guest entry still require the fixed VM.

### Exec error socket

```sh
python3 -I -B tests/mldr/run-xnu-exec-transition.py --selected-retry --error-socket
```

This host control runs both retirement orders with a separate Unix stream
socket like the one used by sudo's PTY monitor. The parent sends a NUL
startup byte. After the oversized invocation returns, the caller checks
that the socket still has `FD_CLOEXEC` and sends the native integer errno
after removing the fixture's conversion bias. The parent requires exactly
`E2BIG` and then EOF while the replacement is still alive.

The retry and final release bytes are test synchronization. Sudo normally
reports the error and exits. This option exercises the existing self-exec
fixture without starting sudo or a guest. Run it separately from
`--observe-retry`.

The fixture sets up a single pending attempt and uses the Server's
`ReadableObject::pin` for its own image reference and, after successful Bind,
the sealed environment. It observes a readable listener with a closed writer
before dispatching cancellation. Two invocations cover both orders for
each failure. In the first, the listener runs first for refused Bind and
explicit cancellation runs first for the kernel error. The second reverses
both orders. The first handler must release the image and any bound
environment outside the observed locks. The attempt and its cancellation
domain must expire. When explicit cancellation wins after the kernel
error, the fixture delays the listener until the retry is pending and
requires the retry to remain intact.

The C adapter invokes the retirement methods in process. The task, pending
state, scheduling and RPC responses are controlled. Live Server admission,
wire acknowledgement, guest image selection and loader execution still
require a separate guest run.

### Independently observed retry

On Linux x86_64 with permission to trace the test's own child, run

```sh
python3 -I -B tests/mldr/run-xnu-exec-transition.py --selected-retry --observe-retry
```

The native observer follows a fresh private fixture child for each order.
An initial self-exec establishes generation 1. At the first accepted modeled
Bind, the caller waits for the observer to arm its bounded return window.
After rollback and cancellation, the parent requires the kernel entry and
error exit for that same child's execve before allowing attempt 2. A
caller-reported E2BIG alone cannot release the retry.

The replacement checks its inherited state before announcing readiness.
The parent requires a fresh exec event, samples the replacement using
fixture sequence 2, detaches and checks normal exit. The sequence and
phase bindings are test inputs. No guest or live Server receipt is issued.
The ordinary selected retry and the default test do not require tracing.

## What the controls observe

The fixture controls RPC, vchroot, errno conversion and platform selection.
Only the kernel retry passes mask changes and exec through to Linux.
Classification reads use a real native
read-only regular-file descriptor. Checkout uses a real close-on-exec pipe and
duplicates its read end to model a server retaining the listener. It separately
duplicates the supplied image descriptor, preserving native object identity and
read-only access. This caller fixture does not perform real SCM_RIGHTS transfer;
the generated transport has its own native socket controls. Each error-path assertion
observes local descriptor ownership and the independent retained reader's byte
and EOF state before fixture teardown. The failure-byte-write control records
EOF without claiming that cancellation was delivered.

The default fixture keeps the selected filesystem path disabled. The companion
`exec_startup_descriptors.c` controls execute the actual loader plan consumer
with real SCM_RIGHTS, closed slots, pipe EOF and regular-file offset checks;
they do not simulate a successful guest or privileged execution.

The default controls cover the following behavior.

- Absent, version-1, version-2 or unsupported protocol versions and an oversized returned loader
  path rejected before image opening, listener creation or checkout.
- Exact managed-image carrier formatting from the two values returned by
  checkout, including wide unsigned values, invalid zero components, and a
  null incoming environment. Expected strings are literal independent values;
  the oracle does not call the production formatter.
- Removal of multiple caller-supplied private carriers, retention of ordinary
  and similarly named entries, and preservation of the caller's strings.
- Direct-image descriptor identity, read-only access, inheritance flags and
  the canonical descriptor-zero case. Expected descriptor strings use native
  `snprintf` against the observed classification descriptor, independently of
  the production formatter.
- Actual rename, unlink and replacement of the classification pathname before
  Checkout. Both the separately retained server reference and native-exec
  boundary still identify the original device/inode, size and fixture bytes.
- Native descriptor-number reuse immediately after image close, demonstrating
  that returned-error cleanup leaves the unrelated replacement descriptor open.
  Both inheritance-flag operations have returning-error controls, before any
  native-exec preparation, with cancellation and local-reference cleanup.
- Managed Mach-O and script argument routing, including interpreter arguments;
  scripts strip supplied image carriers without substituting their script file
  for the interpreter. Native ELF descriptor/environment behavior remains explicit.
- Error returns from loader-path lookup, path expansion, image open/read,
  listener creation, checkout and native exec. These controls include cleanup
  after a checkout error that occurs after the fixture retains a server copy.
- Close-on-exec listener flags, closure of the caller's read end before the
  native-exec boundary, one failure byte followed by EOF when delivered, and
  cleanup even when writing that byte returns an error.
- Coexistence with the existing borrowed lifetime descriptor and nofile
  handoff. The borrowed descriptor remains open when native exec returns.

The errno adapter deliberately returns distinguishable negative values. It
tests which errors pass through the translation boundary, not Darwin errno
number mappings. The simulated mask cases cover pre-existing blocked
exec-related and unrelated bits, saved-mask restoration, preparation failure
and restoration failure. Lifetime writer flags,
duplication, identity and closure use real native descriptors. The caller keeps
the borrowed writer's flags unchanged and closes only an owned handoff duplicate
when native exec returns. Android routing, the real RPC transport, production
loader startup, credential commits and guest runtime behavior are outside
this fixture. Those remain separate tests and acceptance requirements.

The earlier rollback comparison passed all **142 controls** with the ordinary GCC build.
The pre-increment caller from XNU
`539e2b986b55c1e9a6f389de0f0c9252424745a7` executes the same 142 controls with
**24 failing assertions**, exposing absent acknowledgement, mask rollback and
borrowed-writer preservation. This is the unchanged historical caller body
compiled with the current shared header and fixture adapters, not a historical
matched-runtime execution. That historical comparison did not run native
exec or establish guest credential effects.

## Historical comparison

The optional `--execve-source` selects an earlier source file. The driver then
adapts only the fixture's pre-protocol, version-1, version-2 or version-3 RPC signatures; selected caller
and helper bodies are still compiled unchanged. The current shared transport
header supplies the test's proposed contract, so the historical comparison is
an old caller evaluated against that contract, not a reconstruction of an old
complete runtime.

For example, preserve the historical source outside the checkout:

```sh
git -C src/external/xnu show c9cfaaeb3fc7408eb15134300c428e3e5cbd6439:darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c > /tmp/xnu-execve-c9cfaaeb.c
baseline_status=0
python3 -B tests/mldr/run-xnu-exec-transition.py --cc cc --execve-source /tmp/xnu-execve-c9cfaaeb.c || baseline_status=$?
test "$baseline_status" -ne 0
```

Before protocol 3, the descriptor-handoff comparison ran all 84 assertions. The previous
version-1 caller at `c9cfaaeb3fc7408eb15134300c428e3e5cbd6439` (SHA-256
`924af38baa109f563778c2ccb823b146d21002910ee3ae4638bd0c023e57e2d8`)
fails 14 assertions with exit status 1. Those failures expose the missing image
handoff, supplied image-carrier handling and checked inheritance setup. Current
caller bodies at that revision passed all 84 normally and with ASan/UBSan. Because the comparison
uses the current shared header, its unchanged version-1 caller body also sees
the current version constant and tuple formatter. This is a caller-body
comparison for the new descriptor contract, not a mixed-version runtime test.

The preceding protocol-only fixture recorded 54 assertions: its historical
source at `c22807a0d9caf8eec275560cb77bb77f6a4f61f7`
(SHA-256 `85d4774c08563315216ce5036bc7ff94351466d1b3e7e25cec81963d2357c1ac`)
failed 17, including version handling, carrier replacement, checkout-error
cleanup and classification-read cleanup. The repaired version-1 caller above
passed all 54 both normally and with ASan/UBSan. LeakSanitizer is unavailable in
this executor, so the sanitizer run explicitly disabled it; native descriptor
accounting and retained-reader assertions remained enabled.

These are host caller controls. Passing them does not qualify managed exec,
privileged entry, fork inheritance or the guest integration gates.
