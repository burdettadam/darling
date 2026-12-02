# Native fork boundary falsification probe

This native-only experiment links the unchanged committed Darling
`src/startup/mldr/elfcalls/native_fork.c` and `socket_bitmap.c` to an original
native fixture. It changes no production source, credential setter, registration,
guest controller, acceptance gate or tracer policy. The fixture runs as an
ordinary native user. No native or guest credential is installed.

The admission gate and mutation generations are a **model**, not a server
implementation. The actual bridge, native libc fork/atfork callbacks, native
mutex dependency, kernel syscall/fork stops, pidfds, process exits and reparenting
are real. COW generations demonstrate copying of the fixture's own memory;
they are not observations of Darling credentials.

## Fixed experiment

One creator and one precreated sibling run in each fresh fixture process.
The sibling owns an application mutex. The native prepare callback performs
an owner mutation, requests the sibling mutation, then takes that mutex.

1. `prepare_cycle`: the model closes admission before libc prepare callbacks,
   permits the creator, and parks the sibling while it owns the mutex. The
   supervisor requires actual `EBUSY` and both dependency flags before releasing
   the model gate. Successful recovery lets the real bridge complete. This is
   a negative result for the broad modeled interval, not a passing design.
2. `syscall_entry`: callbacks finish with the gate open. At the observed native
   creation syscall entry, the supervisor closes the gate, captures generation
   2 and observes the sibling's next mutation parked. After the kernel birth
   record and initial child stop, it releases admission and requires generation
   3 before child userspace resumes. Native parent callbacks/bitmap cleanup
   finish before child release; the child observes its copied generation 2.
3. `kill_before_creation`: kill the creator through its retained pidfd at that
   syscall entry. Require native SIGKILL termination with no observed birth.
4. `kill_before_event_message`: observe the fork event, kill the parent, and
   observe its terminal pidfd before attempting `GETEVENTMSG`. Record the actual
   result. The auto-attached child's stop permits exact cleanup, but is **not**
   silently promoted to a historical-parent record. Binding stays unresolved,
   and child userspace is not resumed.
5. `kill_after_recorded_birth`: retain the event's child identity and pidfd plus
   its initial stop, then kill the parent before parent callbacks. The native
   supervisor is a process-local subreaper, so the child reparents to it. Resume
   that recorded child and observe the original copied generation and bridge
   child cleanup. This topology is explicit and is not Darling's reaper.

The trace observes the current native architecture and creation syscall; it
does not assume libc uses the legacy fork syscall. Only one observed creation
entry is supported in this first probe. A creation failure/restart/fallback or
unexpected event is reported as an incomplete experiment, never rewritten into
success. `GET_SYSCALL_INFO` is used only for public stop type, architecture and
syscall number; no tracee memory, registers, instructions or private RPCs are read.

The narrow interval still begins while the bridge owns its native bitmap mutex.
The model's atomics deliberately need no client RPC or bitmap access. Thus a
successful fixed ordering does not prove progress of a future Process admission
implementation or arbitrary native callbacks. Concurrent creators, nested forks,
all creation forms, complete inherited state, historical issuer authentication
and debugger/controller coexistence remain separate work.

## Bounds and ownership

Only the supervisor's fresh child and kernel-owned tracees are signaled. The
fixture arms `PDEATHSIG` and verifies its parent before creating its sibling;
after attachment, inherited `PTRACE_O_EXITKILL` covers native births if the
supervisor fails. The child native bridge clears no gate on the server and
installs no privilege. The supervisor retains pidfds and unreaped trace identities
through observations, never signals a reaped numeric PID, and requires `ECHILD`
after bounded cleanup. A child trace stop authorizes cleanup independently of
whether historical lineage could be recorded.

Each case has a six-second trace deadline plus three seconds of cleanup. Setup
has a separate two-second bound. The native helper has a 45-second alarm; the
driver waits at most 55 seconds, then kills only its isolated process group.
An interrupted/failed cleanup cannot yield a completed observation. All cases
stop after the first failure or unavailable capability. No ptrace/Yama setting
is changed. A denied attach is an explicit blocked result.

## Invocation and output

Use a fresh, nonexistent work directory:

```sh
python3 -B tools/upstream-sudo/credential-boundaries/native-admission/run.py \
  --source-root . \
  --work "$RUNNER_TEMP/fork-admission-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
```

`report.json` distinguishes measurement completion, the observed modeled cycle,
the narrower fixture ordering and unresolved early-death binding. Every guest,
privilege, production-admission, tracer-selection and witness-replacement
qualification remains false. `native.jsonl` preserves each fixed case and ordered
events; `native.stderr`, `build.log` and `tool-inventory.json` preserve diagnostics,
exact source/binary/tool hashes, root commit, kernel/libc, native identity,
compile/run arguments and optional public workflow identity. Production sources
must equal committed bytes and all inputs are checked again after execution.
The probe and native bridge compile with `-Wall -Wextra -Werror`. Only the
unchanged bitmap object's existing signed-comparison warning is nonfatal;
the warning remains visible in `build.log`, and production flags are untouched.

### Local capability result

The first strict build exposed that existing bitmap warning; no native case ran
from that build. After scoping the diagnostic as above, the probe and unchanged
bridge compiled successfully. The actual ordinary local run on 2 December 2026
was **blocked at `PTRACE_SEIZE` with `EPERM`**, before callbacks or creation.
Its retained fixture pidfd was used for SIGKILL, the native wait status was 9,
and the supervisor observed `ECHILD` after cleanup. The remaining four cases
were not run. No alternate attach method or tracing-policy change was attempted.

The original local report, raw records, diagnostic logs and source/tool hashes
are retained separately from these portable sources. Documentation portability
changes do not relabel that recorded blocked run as a run of later source bytes.
The subsequent public run completed all five fixed measurements at source
`1f16b27992a003d590b58f3401876ec0ffaf8c71`. Its
[exact results](../../credential-completion/FORK-BIRTH-NATIVE-RESULTS-2026-12-02.md)
preserve the modeled callback cycle, the narrower fixture ordering and the
unresolved parent binding after `GETEVENTMSG` returned `ESRCH` following parent
death. All guest and production qualification flags remain false. That report
records its own source bytes and does not relabel the local blocked invocation.

## Public contracts and provenance

The existing Darling bridge and bitmap implementations are linked directly.
The fixture and supervisor were independently written for this experiment.
Public native interface references are
[pthread_atfork(3)](https://man7.org/linux/man-pages/man3/pthread_atfork.3.html),
[fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html), and
[ptrace(2)](https://man7.org/linux/man-pages/man2/ptrace.2.html).
No external implementation body was copied or translated. A single local or
public-runner observation does not establish every supported kernel's behavior.
