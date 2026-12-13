# Guest exec-return, cancellation and retry fixture

**The guest integration has been exercised, but its return/cancel/retry witness
has not completed.** The 13 December diagnostic run retained the complete failed
result and first observer exception. A
[reply-boundary correction](RETURNING-REPLY-BOUNDARY-2026-12-13.md) is now published
and awaits guest validation. The earlier composed run below remains preserved.
Production activation and restricted
startup remain **OFF**. Unchanged upstream sudo remains
**NOT_QUALIFIED: 9 passed / 10 failed / 5 not run** across the historical
candidate-18 gates.

## Initial published source

| Change | Commit |
| --- | --- |
| Authored guest failure/continuation/retry control | [Root 057644d](https://github.com/burdettadam/darling/commit/057644d3f561859f7bc80c67acf7f948236b3283) |
| Integrated observations, profile, recovery contracts and focused controls | [Root 3320b95](https://github.com/burdettadam/darling/commit/3320b95c3091f2d906805334a2238cc6fc0f21b4) |
| Read-only pending-attempt observation in the existing test helper | [Server 9a942fe](https://github.com/burdettadam/darlingserver/commit/9a942fe49ebcada9f6f06bff04ae7aa980152f43) |

The root implementation tree is `59153f86f75426ea142abdc3b41d5ba139e3ebf8` on
`work/sudo-managed-exec`. The Server helper is on
`work/sudo-returning-exec-server-20261212`. XNU remains pinned at
`cbe353c67b2b6bb9f2829d68db0a7984a917bc3f`. Reporting is a separate later commit.
That initial increment changed no production Server implementation or authority
API. The later composed candidate below also includes the shared ordinary-path
descriptor-plan builder.

## Implemented acceptance path

The separate `--ordinary-returning-exec` profile retains the three initial image
cases, the unchanged ordinary replacement control, and one returning-exec case.
Binding format 13 and result format 15 retain the existing five-case and 48 KiB
result limits. Other special profiles stay separate; the replacement target is
unchanged.

1. The original guest prepares the valid installed replacement image with a
   bounded oversized argument. The fixture observes authenticated Checkout A,
   the established pending selection and its credential plan.
2. Before the real successful Bind A reply is sent, the supervisor holds the
   exact native child and arms the existing five-second, 128-stop error-return
   observer. It consumes the actual sent-reply record before resuming the child.
3. The guest must receive `E2BIG`, verify its original process identity and
   standard streams, and stop at RETURN. The supervisor independently requires
   the native `execve` entry and `-E2BIG` return on the same captured generation.
4. Before retry, observations must join the exact A cancellation request and
   successfully sent reply, an idle original image, unchanged memory owner,
   credentials, groups and signing state, and weak expiry of A and its domain
   while Process and Thread remain alive.
5. Fresh B must use attempt and image sequence 2, complete normal retained
   capture/admission/startup, enter the replacement guest and finish bounded
   cleanup. B cannot substitute for A's earlier checkpoint.

The receiver handles live PRE/RETURN markers and JSON records when pipe reads
combine or fragment them. Prepared identity comes from the installation-retained
digest and size. Each preparation can create a separate sealed native carrier,
so native inode equality is not required. Both full payload references must
match the bound replacement image.

## Focused validation and limits

| Check | Recorded outcome |
| --- | --- |
| Profile/build/VM-selection/recovery controls | Six selected methods passed; approximately 2.33 seconds combined subprocess time. |
| Final receipt/framing/controller controls | Seven modeled tests passed; unittest reported 0.032 seconds. The modeled result occupies 44,289 of 49,152 bytes. |
| Final native observer and fixture syntax | Actual-header `g++ -fsyntax-only` passed in 2.98 and 3.00 seconds, with 20-second command caps and 106 stable recorded inputs. |
| Guest helper source | Extracted helper/dependency host syntax check passed with an `issetugid` declaration; this is not a full Darwin compile. |
| Source checks/review | Changed Python sources parsed, whitespace checks passed, and the final review checked corrected payload identity and control ordering. |

Native syntax staging used exact headers and the existing RPC generator, without
mock headers or package installation. GCC reported only an existing ignored
`flag_enum` attribute. This establishes neither Clang build/link equivalence nor
guest execution. Modeled controls check rejection and ordering contracts; they
do not provide native or Server execution evidence.

Earlier attempts and superseded reviews are preserved, including a synthetic
extra-newline framing failure and the corrected native-inode assumption. These
initial checks did not perform a VM build or guest qualification run. The later
explicit single-profile workflow and actual guest attempt are recorded below.
Prior native evidence remains in the
[native return-observer record](NATIVE-EXEC-RETURN-OBSERVER-2026-12-12.md).

## Actual composed runtime attempt

[Run 49071460906](https://github.com/burdettadam/darling/actions/runs/49071460906)
selected only the returning profile at root
[8e5d547](https://github.com/burdettadam/darling/commit/8e5d54729c313212bdfe8091561d76cbd98c34e8)
and Server
[c33fc3d](https://github.com/burdettadam/darlingserver/commit/c33fc3da5dce40b26d6ab0ae5de174dff38d88c2).
The production core built successfully, and both production-build native
message-queue CTests passed. The retained guest case summaries report signed,
unsigned, tampered and ordinary replacement completed. The ordinary replacement
reported child exit zero, one retained replacement capture and successful
standard-slot Admit/Confirm observations. By the reviewed source route, that
case exercises the new `PreserveExisting` builder; it does not select
`RepairClosed` or qualify restricted startup.

The retained native assertion lies after the guest returned-error marker in the
pinned fixture source. The controller also reported a JSON decoding error; no
independent native error-return receipt was retained. No returning controller stage,
fresh B replacement capture or successful whole-profile result was retained.
The exact failed log, source binding and case projections are preserved.

Offline extraction validated the complete format-13 source binding. It could
not recover the complete format-15 result: the 34,182-byte result was nested in
a 263,090-byte native report whose diagnostic export retained only its head and
tail. Case projections are not substituted for the missing full result. The
separate bounded full-result logging follow-up addresses this export gap for
future runs; it was not present in this failed run.

The preceding
[run 49070410176](https://github.com/burdettadam/darling/actions/runs/49070410176)
failed before the VM because shared host models used an older pending-image map
type. The correction and original failure are retained in the
[descriptor preparation record](STANDARD-DESCRIPTOR-REPAIR-2026-12-12.md).

## 12 December diagnostic follow-up and remaining acceptance

The generic failure did not retain the native observer's first failure code or
per-route counters. The follow-up emits those values as one bounded stderr
record immediately before the unchanged failing predicate, preserving `errno`
and leaving the stdout protocol untouched. All authentication, ownership,
ordering and reply checks remain unchanged. The complete modified fixture passed
actual-header syntax compilation in 3.175 seconds with 106 stable inputs. This
is a diagnostic improvement; the retained evidence does not justify a semantic
correction yet, and the follow-up has not run in the guest.

Use that diagnostic candidate to identify and correct the observation failure,
then obtain a complete passing witness from the separate profile against its
matching built guest/native runtime. Cancellation
acknowledgment establishes that the issued attempt is no longer pending; it does
not attribute retirement exclusively to that RPC rather than the listener.
Equal guest IDs still cannot establish saved-ID publication timing. Privileged
recovery, general fork/exec, the observer fence and complete unchanged sudo
acceptance remain separate gates.

Provenance: AI-assisted development using existing project source and public
interfaces; no restricted material was used.
