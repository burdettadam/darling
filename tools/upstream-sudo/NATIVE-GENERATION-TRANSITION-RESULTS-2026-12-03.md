# Native protected-generation transition results — 2026-12-03

## Result and qualification boundary

The server now has a dormant transaction that prepares native credentials,
captures a protected installation generation, and completes the ordinary native
identity handoff without changing effective or filesystem IDs while that
generation is retained. Focused controls passed **45 / 28 / 17**, and the first
normal composed integration attempt built the actual server and reader target
and passed all **five selected CTests**.

This closes an implementation and local integration step. It does not qualify
successful native-root capture or enable the new authority. There is no live
caller, trusted generation selector, command-line switch, environment switch,
or new guest filesystem route. The existing server startup still supplies an
empty protected-generation slot, and production filesystem activation remains
`EOPNOTSUPP`. The unchanged-upstream-SUDO replacement remains **NOT_QUALIFIED**.

The implementation contract is in the server's
[native transition document](https://github.com/burdettadam/darlingserver/blob/c15daa9ecc1c68585e2d0b6bb12a99bf3494d020/tests/native-generation-transition.md).
The evidence packages are the current
[focused results](local-evidence/native-generation-transition-2026-12-03/focused/README.md)
and [normal integration results](local-evidence/native-generation-transition-2026-12-03/normal/README.md).

## Source state

| Scope | Exact state |
| --- | --- |
| Published server parent | `04fca0b245fa390097d953e4212bb5284856433d` |
| Published server implementation | `c15daa9ecc1c68585e2d0b6bb12a99bf3494d020` |
| Server implementation tree | `47ac81156b64beb82a525e70d502bb96fe088583` |
| Published root metadata parent | `6dba5be2353725c06bd8a6310c7b7d68d2636399` |
| Frozen root implementation used by normal integration | `8796b888b383b125b1add12600174655b153940d` |
| Frozen root implementation tree | `c9427fe2b7243dcc3a83bcdf3585162dee550c67` |
| XNU pin in that composition | `70339e50e7926448f75f7591e5b5723b8c06b8e5` |
| Libinfo pin in that composition | `0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8` |

The frozen root implementation adds the server pin to the already published
metadata batch. Normal evidence binds the implementation commit above; a later
publication containing this report and evidence has its own root commit identity.
The focused
[source manifest](local-evidence/native-generation-transition-2026-12-03/focused/source-manifest.json)
identifies the 13 changed server source, test and documentation files. Its
[final source hashes](local-evidence/native-generation-transition-2026-12-03/focused/final-source-hashes.json)
describe the final bytes, while per-command source samples in the focused
receipt retain the narrower scope of earlier development runs.

## Credential and ownership protocol

The new factory is `StartupProtectedGeneration::captureAndDrop`. Its
transitional capture implementation and operation adapter remain private. The
caller supplies an absolute native path, an independently trusted generation
identifier and manifest digest, final ordinary native UID/GID, and the exact
supplementary groups. These are native startup policy inputs; they do not
authorize or synthesize guest ownership metadata.

The ordering addresses a specific Linux rule: changing effective or filesystem
UID/GID can reset dumpability. Setting non-dumpability again after such a change
does not establish that already retained image descriptors were protected
throughout the interval. The factory instead completes these changes before
opening a generation source. See the public
[dumpability contract](https://man7.org/linux/man-pages/man2/PR_SET_DUMPABLE.2const.html)
and [setresuid/setresgid contract](https://man7.org/linux/man-pages/man2/setresuid.2.html).

1. **Admit the trusted native startup state.** Validate the path and selection,
   an empty output, no managed protected capture, actual root real/effective/
   saved/filesystem IDs, non-dumpability, zero securebits, required capabilities,
   actual procfs, complete identity maps, and a single native main thread. Observe
   the PID-1 user-namespace relationship and retain namespace witnesses. No
   generation source is opened during this phase.
2. **Prepare before source access.** Block signals and repeat the empty-owner,
   identity, capability, thread, PID and namespace checks. Install the requested
   supplementary groups and final real/effective/saved GID; set the effective
   UID to the final ordinary UID while retaining real and saved UID zero. The
   filesystem IDs are now final. Narrow capabilities and set non-dumpability to
   zero while the component still owns no protected generation.
3. **Capture under the prepared state.** Check the exact prepared state, then
   acquire the managed lifetime guard before opening the source. Apply the
   existing root-controlled ancestor, native ownership/mode, ext-family,
   unmapped-mount, schema, topology and digest checks. Compare current namespace
   observations to the witnesses retained before the identity changes. This
   avoids reopening PID 1's namespace with the ordinary effective UID; it adds
   no `CAP_SYS_PTRACE` permission.
4. **Complete the irreversible handoff.** Recheck the prepared state, then set
   real and saved UID to the already current effective UID. Effective and
   filesystem UID do not change at this step. Explicitly clear the capability
   sets managed by `capset`, check exact final IDs, groups, securebits, PID,
   namespaces, singleton state and non-dumpability, restore the signal mask, and
   transfer the typed capsule into the startup owner. There is no
   `PR_SET_DUMPABLE` call after capture.

The code is in
[image-generation.cpp](https://github.com/burdettadam/darlingserver/blob/c15daa9ecc1c68585e2d0b6bb12a99bf3494d020/src/image-generation.cpp),
the [transaction orchestration header](https://github.com/burdettadam/darlingserver/blob/c15daa9ecc1c68585e2d0b6bb12a99bf3494d020/internal-include/darlingserver/native-generation-transition.hpp),
and the [startup owner header](https://github.com/burdettadam/darlingserver/blob/c15daa9ecc1c68585e2d0b6bb12a99bf3494d020/internal-include/darlingserver/startup-protected-generation.hpp).
The older `prepare` method remains a current-state ownership handoff. It does
not establish continuous confinement across an arbitrary earlier credential
transition.

### Capability scope

| Stage | Capability contract |
| --- | --- |
| Initial native preflight | Effective and permitted sets must contain the required read, mount-observation and ID-changing capabilities; inheritable is empty and securebits are zero. |
| Prepared capture | Effective and permitted are exactly `CAP_DAC_READ_SEARCH \| CAP_SYS_ADMIN`; inheritable is empty. |
| Final ordinary state | Effective, permitted and inheritable are explicitly cleared and checked. Ambient capabilities are cleared by the admitted Linux UID/capability rules. |
| Bounding set | The factory does not clear it or attest that it is empty. |

`CAP_DAC_READ_SEARCH` enables the private root-owned reads. `CAP_SYS_ADMIN`
supports the existing `statmount` observations used to reject idmapped mounts;
it is a broad native capability. The private adapter performs only its fixed
capture and observation operations and accepts no caller callback. It is not
an isolation boundary against untrusted native code running in the process.
The final effective/permitted/inheritable checks use `capget`; ambient-zero is
derived from the kernel's capability rules, not a separate ambient-set scan.
Neither this protocol nor the untouched bounding set proves that all future
privilege acquisition is impossible. See
[capabilities](https://man7.org/linux/man-pages/man7/capabilities.7.html),
[capget/capset](https://man7.org/linux/man-pages/man2/capset.2.html), and
[statmount](https://man7.org/linux/man-pages/man2/statmount.2.html).

### Failures and trusted caller requirements

Failures before credential mutation return an error, restoring the original
signal mask if it was changed. Once the first mutating operation is attempted,
an errno result, allocation failure or unexpected exception retires the
candidate and terminates with `_exit(EX_OSERR)`. It cannot fall back to the
legacy drop path. Signal-mask restoration and final ownership-transfer failures
are terminal as well; the final transfer catches exceptions and retires both
local and partially assigned output owners.

The lifetime counter covers this component's in-progress and complete protected
contents. Its guard is destroyed after retained descriptors and parsed contents,
so the count cannot reach zero before those resources retire. It is **not an
inventory of arbitrary privileged descriptors or information already held by
the process**. Trusted startup must establish that such inputs are absent from
the preparation phase.

The caller and installed signal handlers remain trusted. They must not fork,
export retained references, alter credentials or namespaces, or make the process
dumpable during or after the transaction. Restoring the signal mask can enable
handlers; it does not sandbox them or prove perpetual post-return confinement.
The intended future integration point is the native parent after guest clone
and before worker creation. Hostile native-root administration and arbitrary
host attestation are outside this contract.

## Focused evidence

The [focused receipt](local-evidence/native-generation-transition-2026-12-03/focused/focused-receipt.json)
records command arguments, exit status, elapsed time and output hashes. The
successful controls have deliberately different scopes:

| Driver | Passed controls | What was exercised |
| --- | ---: | --- |
| Native transition | 45 | Actual orchestration with an explicit native-state model: three modeled dumpability-reset outcomes and three failure classes at each of 14 boundaries. A real close-on-exec ordinary descriptor checks retirement. The model cannot create a protected capsule. |
| Protected reader | 28 | Actual ordinary publisher and shared reader; ordinary factory refusal before source/proc open; unchanged native IDs, dumpability and signal mask on refusal; input-policy refusal; same-ID native calls with empty capabilities; actual procfs singleton and live-thread controls. |
| Startup ownership | 17 | Actual ownership helper with an explicitly modeled capsule, actual ordinary identities, dumpability, fork and descriptor retirement. The fixture does not call or simulate successful native-root capture. |

The isolated reader implementation also passed Clang 19 syntax compilation and
the actual reader fixture compiled its dependencies with warnings treated as
errors. Earlier syntax/model runs predate final header self-containment repairs;
they are not represented as a complete final-tree run. The normal integration
below compiled and tested the composed final implementation.

### Preserved failed attempts

The package retains the development failures and the limited continuations that
resolved them:

- The first syntax compile rejected an omitted aggregate-field initializer;
  an explicit constructor repaired it. The retained initial diagnostic is a
  labeled transcription of tool output, not an original native stdout file.
- The model fixture initially omitted `<cstdint>`. Its original compiler output
  and the repaired 45-control result are both retained.
- The expanded reader fixture initially triggered an uninitialized-snapshot
  warning. Explicit test-variable initialization repaired it without changing
  a production predicate or weakening an assertion.
- The first actual expanded reader run passed 26 controls and failed the
  combined live-thread rejection/immediate-after-join singleton assertion. That
  version did not distinguish which half failed. A diagnostic rerun passed all
  27 then-existing controls, and a temporary extracted helper passed 20
  diagnostic iterations. **The exact cause of the first combined failure was
  not conclusively measured.**
- The final fixture separates immediate refusal while the peer is explicitly
  alive from a bounded 250 ms wait for procfs retirement after joining it. The
  production predicate and strict live-thread refusal did not change. Both
  final controls passed, yielding 28 total; the pass output does not measure
  cleanup latency. The
  [pthread_join](https://man7.org/linux/man-pages/man3/pthread_join.3.html) and
  [proc task](https://man7.org/linux/man-pages/man5/proc_pid_task.5.html)
  contracts do not promise synchronous procfs-directory retirement at join.
- The existing ownership fixture's substituted capsule lacked the newly named
  selection type. A declaration-only stub and explicit header includes restored
  compilation; its 17 controls then passed. This did not add a modeled success
  path for the native factory.

The committed package deliberately omits the temporary diagnosis source and ELF.
[COMMITTED-FILES.json](local-evidence/native-generation-transition-2026-12-03/focused/COMMITTED-FILES.json)
defines the actual included files.
[original-focused-package-manifest.json](local-evidence/native-generation-transition-2026-12-03/focused/original-focused-package-manifest.json)
preserves the earlier agent handoff manifest: its temporary-source entry and
earlier README hash are historical, not claims that those bytes are included.
[diagnostic-source-scope.json](local-evidence/native-generation-transition-2026-12-03/focused/diagnostic-source-scope.json)
records the omitted source hash and retained scratch location. The 13-file final
server source manifest contains no temporary diagnostic source. The diagnostic
outputs document investigation, not reproduction or proof of the original
failure's cause.

## Normal composed integration

The first composed attempt passed on frozen root
`8796b888b383b125b1add12600174655b153940d` with server
`c15daa9ecc1c68585e2d0b6bb12a99bf3494d020`. It reused the existing
CLI/x86_64/Release configuration and Clang 19, with two jobs and a 3 GiB free-space
reserve. Swift, WebKit, Metal and iokitd were excluded from this selected scope.
Exact initialized selected provider pins and cleanliness were checked before
and after the run; the receipt records unchanged source observations and stable
built artifacts. The generated root revision was `8796b888b`.

| Operation | Result | Elapsed seconds |
| --- | --- | ---: |
| Explicit normal configure | Passed | 26.799 |
| Registration of six selected tests | Passed | 0.252 |
| Build `darlingserver` and `dserver_protected_generation_test` | Passed | 29.312 |
| Execute five selected CTests | 5 passed, 0 failed, 0 skipped | 9.016 |

| Executed CTest | Recorded seconds |
| --- | ---: |
| `guest_command_manual_metadata` | 8.81419 |
| `guest_hostcerts_metadata` | 3.726 |
| `darlingserver_protected_generation` | 0.16441 |
| `darlingserver_startup_protected_generation` | 0.506696 |
| `darlingserver_native_generation_transition` | 0.697397 |

The selected registration also includes `guest_resource_metadata`; its already
completed focused producer coverage was not repeated in this normal run. The
actual server executable, reader test executable and generated configuration
header are hashed in the
[normal receipt](local-evidence/native-generation-transition-2026-12-03/normal/receipt.json).
Original current command outputs, JUnit results and source/tool provenance are
retained with that evidence. This was a targeted actual production build and
current test run, with no automatic retry or historical acceptance-log
validation.

## Remaining gates

Successful native-root preparation, capture of an actual protected ext-family
publication with the required mount-observation support, and the real
saved-root-ID-to-ordinary transition remain unqualified. The ordinary same-ID
control and modeled transaction do not establish that result.

Production work still requires a complete explicitly authored installation,
trusted generation selection, supported native-root qualification, full-image
descriptor capacity, public filesystem and descriptor routing, and actual
native fork/exec delivery. Real guest saved-ID behavior and unchanged sudo,
PAM, policy, terminal and package-lifecycle acceptance remain later gates. This
batch performed no full CLI install, fresh whole-image census, guest acceptance
run, AWS deployment or hosted workflow. It does not infer a new installation
coverage percentage or upgrade an earlier guest ledger.

## Provenance

This change uses the project's existing internal interfaces and the public Linux
syscall and capability contracts linked above. No Apple binary inspection or
restricted source informed the change. No new dependency or compatibility quirk
was introduced. The new factory remains an internal native startup interface.
