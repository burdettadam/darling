# Independent public-API saved-ID fixture

This is a new runtime fixture for the explicitly approved paired-credential
development rule. It leaves the historical native observation fixture and
`credential-pairs/SAVED-ID-REVIEW.md` unchanged. The selected rule and its
provenance are described in the server's
[paired-credential contract](../../../src/external/darlingserver/tests/credential-pairs.md)
and the accompanying [development decision](APPROVED-DEVELOPMENT.md).

The approved rule assigns the saved ID to the resulting effective ID after
every successful `setreuid` or `setregid`, including `(-1, -1)`. Authorization
uses the pre-call tuple and both operands must be allowed before either takes
effect. Unprivileged real-ID operands may name the previous real or effective
ID; the approved conservative rule rejects a saved-only real operand. A
denied pair changes none of the real, effective, or saved IDs.

That complete formula is an approved development choice, not a public manual
formula or a universal Darwin result established by the retained observations.
This fixture tests the choice through public setters, public real/effective
getters, and independent restoration challenges. It does not use a saved-ID
getter, a private credential RPC, or a process-local cache of supposedly
observed saved IDs.

## Entry preconditions

The fixed invocation is:

```text
/opt/darling-privilege-contracts/credential-saved-ids EXPECTED_REAL_UID EXPECTED_REAL_GID
```

Both operands must be nonzero decimal identities that fit the public ID types,
excluding `UINT32_MAX`, `61001`, and `61002`. The last two are reserved for the
alternate and unrelated challenge identities. There is no command, child
program, fixture pathname, timeout, or runtime test-mode argument.

Before any credential case or child is started, the program requires:

- A `Darwin` runtime reported by `uname`, with its release, version, and machine
  recorded in the output.
- A Mach-O main image reported through the public dyld image API. A normal
  Linux build fails the Darwin build/runtime preconditions before any setter.
- An absolute executable path obtained from `_NSGetExecutablePath`, resolved
  with `realpath`, opened read-only with `O_NOFOLLOW | O_CLOEXEC`, and checked
  through both the held descriptor and installed name.
- Matching regular-file identity and metadata for that descriptor and name,
  owner/group `0:0`, and exact permission/set-ID mode `06755`.
- A Mach-O or universal Mach-O signature in the held executable and positive
  `issetugid()` taint.
- The supplied ordinary real UID and GID, both nonzero, with effective UID and
  GID both zero.

Missing metadata, runtime support, set-ID entry, or fixture setup is a failure.
It is never a skip or a passing zero-case execution. The fixture changes no
file ownership, permissions, or installation and launches no external command.

These checks support the installed entry precondition; they do not by
themselves prove protected directory ancestry or cryptographically bind a
loaded image to the current on-disk name. The external runner/acceptance gate
must additionally bind the exact approved source and built/installed bytes,
protect the installation inputs, retain unchanged before/after image receipts,
and preserve both launcher and guest status. The accompanying decision/input
producers handle those independent requirements. A success line alone is not
an integration qualification receipt.

## Eighteen independent cases

Let `R` denote the relevant nonzero invoking real ID, `A = 61001`, and
`B = 61002`. Verified set-ID execution supplies the initial real/effective
state `(R, 0)`; its saved zero is inferred from the documented exec contract,
not read by a private getter. Effective-only setup preserves that saved value
under the documented effective-setter contract.

Every table row runs separately for UID and GID. Rows with two challenges use
two separate children per domain, so an accepted restoration cannot grant
authority to a later challenge.

| Family | Setup and public operation | Independent expected observation | Children |
| --- | --- | --- | ---: |
| Effective-only control | `(R,0,0)` then effective-only drop to `R` | Restoring effective zero succeeds | 2 |
| Effective-to-real pair | `(R,0,0)` then pair `(-1,R)` | Restoring effective zero is denied with `EPERM` | 2 |
| All-unchanged pair | Effective-only setup `(R,A,0)`, pair `(-1,-1)`, normalize effective to `R` | Restore `A` succeeds; restore zero is independently denied | 4 |
| Invalid second operand | `(R,A,0)`, pair `(A,B)` | `EPERM`, all four public IDs unchanged; after normalization, restore zero succeeds and restore `A` is independently denied | 4 |
| Saved-only real refusal | `(R,A,0)`, pair `(0,-1)` without effective UID zero | `EPERM`, all four public IDs unchanged; after normalization, restore zero succeeds and restore `A` is independently denied | 4 |
| Real-zero temporary restoration | Privileged pair `(0,R)`, then effective-only zero, `R`, zero | Real zero remains available for temporary restoration | 2 |

The invalid-second case deliberately supplies an allowed first operand equal
to the previous effective ID. It detects a real-ID update committed before
the unrelated second operand is rejected. Its two restoration challenges
also detect an otherwise invisible saved-ID update on failure. The saved-only
real row is the approved conservative development expectation; it is not
presented as a newly observed native contract. If its effective-only setup
cannot establish the required state, the case fails before its challenge.

Every GID restoration challenge first drops effective UID and verifies that
it is nonzero. The all-unchanged and denial GID cases also make their pair
request after this UID drop. The real-GID-zero control additionally confirms
that effective GID zero does not authorize an unrelated UID pair. The real-UID
zero control covers temporary restoration through a real root identity after
the pair has assigned a nonzero saved/effective ID, a transition relevant to
the credential flows being developed for sudo.

All calls record their API, operands, return value, errno, and four public
real/effective IDs. These getters are read without another mutating thread;
their separate reads are not described as an atomic kernel snapshot.

## Isolation, status, and deadlines

The verified parent forks one child for each fixed case. The child checks its
inherited initial public IDs, installs a three-second alarm, performs only its
own case, and writes a fixed-size completion receipt. The receipt includes its
case index and complete check/failure counts. The parent checks that receipt
and the exact child's actual exit/signal status; a zero exit without a receipt
does not pass.

The receipt pipe is nonblocking for reads and close-on-exec. Each child has a
five-second parent-side monotonic deadline, independently of its alarm. At
that deadline the parent kills and reaps that exact child. The parent also
checks that its own original IDs survived each child unchanged. A fixed
90-second process alarm and the surrounding runner/CTest limits bound the
whole fixture.

Only a completed production run can emit the success form:

```text
CREDENTIAL_SAVED_IDS_RESULT cases=18 checks=<nonzero> failures=0 preconditions=verified
```

CTest registers only `guest-credentials.saved-ids`, with `RUN_SERIAL`, a
100-second limit, and `GUEST_TEST_TIMEOUT=95`. Its inputs are
`GUEST_RUNNER`, `GUEST_SAVED_ID_FIXTURE`, `GUEST_REAL_UID`, and `GUEST_REAL_GID`.
The runner must be the approved status-preserving wrapper: CTest's positive
output expression alone is insufficient to protect against a nonzero launcher
status. The test also rejects every `FAIL:` and synthetic-control marker.

## Ordinary-host controls

Run the local fixture controls with explicit available tools:

```sh
python3 tools/upstream-sudo/credential-saved-ids/tests.py /path/to/cmake /path/to/ctest
```

The two tool arguments may be omitted when they are on `PATH`, or supplied
through `CMAKE_COMMAND` and `CTEST_COMMAND`. `CC_FOR_BUILD` selects the host
compiler. Required CMake checks fail when their tools are unavailable.

`tests.py` builds the unchanged fixture source twice: an ordinary unhooked
host executable for real precondition refusal, and an explicitly synthetic
build whose public credential calls are substituted at compile time. The
synthetic model is generated in a temporary directory and never changes host
identities or creates a set-ID executable. Its public-call substitutions do
not expose a saved-ID getter to the fixture. Real host fork, signals, pipes,
wait status, clocks, and deadlines remain active.

The compile-only `CREDENTIAL_SAVED_IDS_SYNTHETIC` flag permanently selects a
different final marker, `SAVED_IDS_SYNTHETIC_RESULT`, and a visible synthetic
banner. It cannot emit the guest final-success marker. An actual CTest
execution verifies that even an all-pass synthetic result is rejected by the
guest gate. There is no environment or runtime option that turns a production
guest build into this model.

The 26 local tests cover the complete synthetic case set; invalid arguments;
wrong owner/group/mode/image/taint/runtime/entry; wrong saved-ID formulas;
partial and hidden saved-state changes on denial; wrong authorization and
errno; effective-only real/saved corruption; cross-domain saved corruption;
fork failure; empty child receipt; nonzero and signaled child exits; child
alarm; parent deadline with the child alarm deliberately suppressed; parent
credential isolation; exact CMake discovery; invalid configuration; synthetic
CTest refusal; and real unhooked missing-precondition execution failure.

These tests validate the fixture and its negative controls. They do not
execute Darling, qualify its saved IDs, validate privileged native execution,
or satisfy sudo/PAM or full integration gates. Existing guest failures remain
unchanged until a separately bound real guest run supplies the required
evidence.

## Public evidence and approved inference

The retained Intel native observation describes macOS 26.6.1 / Darwin 25.6.0,
with a root-owned mode-6755 image entered by an ordinary user. It observed the
effective-to-real pair losing restoration to saved zero, and an all-unchanged
pair from alternate effective authority allowing restoration to that alternate
while denying zero. The same distinctions were recorded for UID and GID,
with effective UID dropped before GID challenges. The historical fixture and
its source/log provenance remain in the
[native observations](../../darwin-credential-contracts/OBSERVATIONS.md) and
[saved-ID review](../credential-pairs/SAVED-ID-REVIEW.md).

The public [setreuid manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setreuid.2.html)
and [setregid manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setregid.2.html)
describe paired real/effective changes and unchanged operands, while leaving
the saved-ID formula unspecified. Apple's
[Secure Coding Guide](https://developer.apple.com/library/archive/documentation/Security/Conceptual/SecureCodingGuide/Articles/AccessControl.html)
distinguishes effective-only temporary changes from paired setters that may
change saved authority. Those public boundaries and the retained independent
observations inform this fixture; the broader resulting-effective formula
and saved-only real refusal remain explicitly approved project choices.

No restricted Apple implementation, disassembly, private saved-ID getter,
application-name branch, or Linux saved-ID rule supplies its guest assertions.
