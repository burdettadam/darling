# Native supervisor memory session control

Build `native-memory-session-test` in the existing native `server-startup`
adapter configured with `DARLING_INITIAL_MACHO_FIXTURE=ON`. Run it only in the
isolated Linux VM as the native supervisor, with
`proc_mem.force_override=never` and the selected scope-2 tracing policy.
The VM must have a private writable `/run` with no `/run/darling` directory.
The test creates that directory exclusively and exercises the native endpoint
with a fixture-owned launch record. It does not run the production service.

```sh
native-memory-session-test SOURCE EXPECTED_SHA256 [CASE]
```

The source is independently selected before launch and prepared by the existing
`SupervisorInitialImage` factory. The native target receives an alias of the
same sealed object. The service enrolls an ordinary UID/GID 1001 caller, server
and target, creates its observer and serves paired initial and replacement
captures. The listener and pre-exec release stay with the native service.

Cases are `standards` (default), `retry`, `queued-exec`, `cancel` and
`resume-fail`. They check actual target progress between Admit and Confirm,
send backpressure, same-loader re-exec, cancellation and failed continuation
after a published response. Native prerequisites missing on a host return 77.

The native target checks snapshot ownership and memory/descriptor operations;
it does not execute the Mach-O contents. This is protocol evidence. It does
not qualify an installed supervisor, Darling native-worker integration,
authenticated upstream sudo or restricted credential activation.

The typed service repair controls are `repair`, `repair-wrong-null`,
`repair-missing`, `repair-wrong-binding` and `repair-cancel`. The fixture owns
three independent `/dev/null` descriptions before launch, retains their exact
identities, and gives the controlled target explicit aliases. Stderr is closed
before Admit; installation occurs after Admit. Confirm must match those exact
issued descriptions; a separately opened null device with identical metadata
must fail. Missing, misbound and cancelled authority also fails, and consumed
authority cannot be replayed. These controls do not establish Process-plan
provenance or restricted guest activation.

CTest registers these controls and the preservation baseline under the
`native-supervisor` label. Code 77 means a native prerequisite is unavailable,
not qualification. The selected source for those protocol tests is the fixture
source file itself; no Mach-O execution is claimed for that data.

The optional `DARLING_INITIAL_MACHO_NATIVE_SESSION=ON` adapter builds
`native-memory-guest-worker` and selects native enrollment in
`initial-macho-test`. `guest.py` uses that shared library on one fixed native
thread for tracing, capture replies, standard-slot replies and explicit tracing
release. Python retains actor gates and existing guest evidence validators;
it neither traces the target nor issues its memory descriptors. The root
fixture selects and seals the initial source before launch and passes an alias
of that same object to the child. The response session ends before tracing
ownership returns to the actor. Released tracing and reaped termination are
separate outcomes.

This mode is an ordinary returning-exec integration fixture, with privilege
activation disabled. It does not authorize production callers or replace
installed-supervisor, unchanged-sudo and restricted-credential qualification.

Native-session fixtures additionally require ordinary Process-plan escrow.
Process sends the exact aliases duplicated from its plan, and the supervisor
retains them before acknowledging. The driver joins the actual held ACK to
Admit, the image, attempt and native generation. Confirm must match those same
descriptions. Production startup defaults remain unchanged; this transport
rejects restricted repair plans and grants no credentials.

Pass `--loader-sha` and `--kernel-sha` to every `guest.py` invocation using
SHA-256 digests from the independently selected builds. The runner checks
both copies of mldr and `usr/lib/system/libsystem_kernel.dylib` before
creating the fixture. The native worker pins the selected loader for the session.

For an offline check, call `guest.check_runtime(runtime, loader_sha, kernel_sha)`
with the staged runtime Path. Select the diagnostic library for the synthetic
`/bin/task` fixture, which depends on the test file-open behavior. The ordinary
CLI library has the same installed path. A digest match verifies build identity
only and does not qualify the normal CLI runtime.

`--case ordinary-replacement-closed-stderr` selects the existing closed-slot
caller and target profiles. Ordinary execution preserves the closed stderr;
its escrow mask is `3`, while the current parser and returning profiles use
mask `7`. This is separate from the native service's repair controls above.

`guest.py` also accepts `--case ordinary-visudo-parser` and
`--case ordinary-visudo-invalid`. Supply the existing parser-profile signed
caller, the pinned upstream `visudo` as replacement, and `--policy` pointing
to its unchanged `sudoers.dist`. The packaged runtime must include that same
parser and its full import closure. The existing delivery inspector checks
the closure before launch; the existing guest validators check valid input,
syntax-error refusal, ordinary IDs, signing, descriptors and cleanup. These
check-only cases do not authenticate users or authorize commands.

For `--case ordinary-sudo-version`, use the signed sudo-version caller
(including `legacy-stat.c` and `-lpam`), the unchanged upstream sudo binary
and its `--replacement-sha`, the same distribution policy, and `--plugin-sha`
from the signing manifest for `usr/libexec/sudo/sudoers.so`. The runtime
must supply the matching binary and plugin, the pinned sudo PAM service,
and all three PAM modules. The runner checks their dependency closure
before launch. The guest runs as UID 503 and GID 504 and checks the policy
bundle, PAM service, hard links and both stat interfaces before exec.
The selected guest sudo file is owned by 501:502 with mode 0755. Success
requires the exact ownership refusal from `sudo -V` and exit status 1.
This case provides no positive authentication or privileged execution evidence.
