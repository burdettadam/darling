# Guest exec-return, cancellation and retry fixture

**The guest integration is implemented and published. Its actual guest runtime
witness has not been executed.** This increment joins the previously validated
native return observer to the selected guest transaction. Production activation
and restricted startup remain **OFF**. Unchanged upstream sudo remains
**NOT_QUALIFIED: 9 passed / 10 failed / 5 not run** across the historical
candidate-18 gates.

## Published source

| Change | Commit |
| --- | --- |
| Authored guest failure/continuation/retry control | [Root 057644d](https://github.com/burdettadam/darling/commit/057644d3f561859f7bc80c67acf7f948236b3283) |
| Integrated observations, profile, recovery contracts and focused controls | [Root 3320b95](https://github.com/burdettadam/darling/commit/3320b95c3091f2d906805334a2238cc6fc0f21b4) |
| Read-only pending-attempt observation in the existing test helper | [Server 9a942fe](https://github.com/burdettadam/darlingserver/commit/9a942fe49ebcada9f6f06bff04ae7aa980152f43) |

The root implementation tree is `59153f86f75426ea142abdc3b41d5ba139e3ebf8` on
`work/sudo-managed-exec`. The Server helper is on
`work/sudo-returning-exec-server-20261212`. XNU remains pinned at
`cbe353c67b2b6bb9f2829d68db0a7984a917bc3f`. Reporting is a separate later commit.
No production Server implementation or authority API changes in this increment.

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
extra-newline framing failure and the corrected native-inode assumption. No new
long CI, VM build or guest qualification run was performed. Existing workflows
now include the short modeled control; their execution selection is unchanged.
Prior native evidence remains in the
[native return-observer record](NATIVE-EXEC-RETURN-OBSERVER-2026-12-12.md).

## Remaining acceptance

Execute the separate profile against the matching built guest/native runtime to
obtain the actual returning-failure/cancellation/retry witness. Cancellation
acknowledgment establishes that the issued attempt is no longer pending; it does
not attribute retirement exclusively to that RPC rather than the listener.
Equal guest IDs still cannot establish saved-ID publication timing. Privileged
recovery, general fork/exec, the observer fence and complete unchanged sudo
acceptance remain separate gates.

Provenance: AI-assisted development using existing project source and public
interfaces; no restricted material was used.
