# Protected generation and system resource checkpoint

3 December 2026. This component adds a protected image reader and typed startup
handoff, and authors 305 additional installed resource paths. It advances the
filesystem prerequisites for unchanged sudo. **The replacement remains
NOT_QUALIFIED; production image selection and filesystem activation are still
inactive.**

## Source composition

The server is published on `burdettadam/darlingserver`, branch
`work/sudo-runtime-foundations`, at
`9b4815e1d9508415a6ea0ae09f876661cb4a3915`. Its tree is
`2942ba0561f657a5783cbcc5a3398bfb0cc58486`, identical to the reviewed local
commit `36ce2b417fe75d1997cb5f6a4010e6edb7cf747e`. Its parent is
`784117e35ef90fc66fadfd5258495ccf94efb86e`.

Local tested root `5658f64c8a107b379f1a7426ffc3e418883270e2` composes that pin
with the resource policy and compact focused evidence, above published parent
`f9231b19c67ff08b5f488567d604e8afc1851ea3`. The final root checkpoint adds this
report, the resume note and normal-target results to the same implementation.
Recover source from the final published root checkpoint; the local test commit
is an evidence scope, not an additional published branch head.
XNU remains `59c72a5cbc6a9e666aa321ad0177ed15878c06eb`; PCRE remains
`6f67e33869a2b08da9465034c41e64e16fc7faf9`.

## Protected input and startup ownership

The new `ProtectedGeneration` type accepts an explicit generation identifier
and exact manifest SHA-256 supplied independently by trusted startup. It checks
actual native root IDs, filesystem IDs, non-dumpability, procfs and namespace
observations before accessing the selected directory. Its root-owned backing
and ancestor checks require the supported ext-family filesystem and an
independently observed unmapped mount. The shared strict reader binds the full
manifest, catalogs, payloads, names, object kinds, aliases and content hashes.

Retained references are private, read-only or O_PATH and close on exec. The type
cannot enter development authority constructors. Its post-drop operations
check the capture PID and namespaces, ordinary native identities, absence of
effective/permitted/inheritable capabilities and current non-dumpability.
Internal reads return at most 64 KiB and preserve the caller's output on error.
Held-object observation does not reopen source names or claim current pathname
membership; development pathname revalidation retains its original behavior.

`StartupProtectedGeneration` transfers ownership only after the final intended
native UID/GID and reader confinement checks pass. Server checks it before
worker construction, installation declaration loading and client socket setup.
Failures preserve the source owner; later constructor unwinding closes retained
objects through normal ownership. The parent creates the startup slots after
launchd has already cloned and completed its readiness handshake.

Independent review found and corrected a confinement issue in the initial
draft: making a populated process non-dumpable just before checking it could
conceal earlier exposure. The helper now only observes and refuses; it never
changes dumpability. Preparing an empty owner cannot relax another owner's
confinement. Only main's visibly empty startup branch preserves legacy
dumpability. Linux effective/filesystem ID transitions can reset that state,
so capture and use observations do not prove uninterrupted protection across a
future transition. The active selection/drop protocol must establish that
separately. See the public
[Linux dumpability interface](https://man7.org/linux/man-pages/man2/PR_SET_DUMPABLE.2const.html).

The production slot is empty. This component does not supply a boot selector,
associate the generation with the legacy mounted lower, route guest filesystem
calls, or activate filesystem authority. Detailed contracts and test scopes
are in the pinned server's `tests/protected-generation.md` and
`tests/startup-protected-generation.md`.

## Installation resource policy

The new inventory binds the unchanged public `darling-files` producer at
`1c45a50ae0d6ca5bbb8b01d2b588f52bc0e39263` and its selected Library, System and
usr trees. It adds **292 regular files and 13 directories**, using guest
root:wheel ownership. Six DefaultLocalDB directories use explicit `0700`; their
258 plist templates use `0600`, following the bound public producer policy.
Other selected resources use the existing explicit `0755`/`0644` defaults.

The actual installed bytes, names, native permissions and component behavior
remain unchanged. Source or policy drift refuses the selected installation
before its copies occur. The separate `private/` producer still requires its
own account/service ownership policy and is excluded from this family. No
certificate trust or installed account contents change.

These 305 declarations are verified by the focused actual-producer fixture.
The last full normal installation measurement remains **9,691 authored of
11,847 paths**, at the earlier `e65a6e6`/`784117e3` composition. This checkpoint
does not replace that measurement with a projected global total or claim a
complete image. See [resource policy](../install/resource-family-metadata.md).

## Focused local verification

| Scope | Observed result |
| --- | --- |
| Actual resource producer, policy, selection and drift controls | 6 tests passed |
| Previous root integration control | Intended failure: 305 missing declarations in both configurations |
| Protected public type and shared retained reader | 20 controls passed with normal Clang 19 |
| Existing actual publisher to reader to development authority | 57 tests passed after the shared-reader refactor |
| Actual startup helper with an explicitly modeled capsule | 17 controls passed |
| Actual reader, main and Server translation units | Normal Clang 19 syntax checks passed |
| Normal configured `darlingserver` target | Compiled and linked successfully |
| Normal configured protected reader test executable | Built successfully in 8.509 seconds |
| Two newly registered CTests, selected by exact names | 2/2 passed; 0.66 seconds total test time |

The normal source was clean at root `5658f64c` and server `9b4815e1` before and
after the focused build. The server pin was the only changed gitlink; the other
157 pins remained equal. Only the server and new reader test executable were
built, followed by `darlingserver_protected_generation` and
`darlingserver_startup_protected_generation`. The 3 GiB reserve was maintained.

The initial two-target build regenerated CMake and successfully compiled and
linked `darlingserver`, then failed because its already-running outer Make
process still had the old target table for the newly introduced test executable.
The new target and both tests were present in the regenerated files. A fresh
invocation for that one test target succeeded, and both selected tests passed.
No source or configuration change, broader retry or extra test suite was needed.
The initial failure and successful continuation are both preserved in the
[normal-target receipt](local-evidence/protected-generation-2026-12-03/normal/receipt.json)
and its current command outputs.

The reader tests use an actual ordinary development publication for retained
object behavior. Public-type controls reject real ordinary capture, and an
ordinary child exercises actual identities, capabilities, namespaces and
dumpability. The startup fixture compiles the actual helper against an explicit
model owning an ordinary descriptor. Neither fixture manufactures successful
native-root capture. The existing generation suite was run because its parser
implementation changed; this was not a historical log or acceptance-ledger
validation run.

The compact [resource receipt](local-evidence/system-resources-2026-12-03/receipt.json)
and its two original test outputs preserve the focused results. The
[reader receipt](local-evidence/protected-generation-2026-12-03/reader/receipt.json)
and [startup receipt](local-evidence/protected-generation-2026-12-03/startup/receipt.json)
record exact commands and frozen source hashes. Their provenance explicitly
identifies summaries and stdout assembled afterward from completed tool
outputs, rather than claiming original saved logfiles.

## Remaining execution gates

The next connected runtime work must supply a complete authored image, trusted
boot selection and uninterrupted native privilege-drop protection, then join
the selected generation to authenticated public filesystem and descriptor
operations. Actual native-root capture, the root-to-ordinary retained-object
transition and full-image descriptor capacity still need qualification on the
supported native environment. Saved-ID delivery through real fork/exec and
unchanged sudo/PAM/policy/PTY behavior remain subsequent guest gates.

The last real guest ledger is unchanged: candidate18, **9 passed / 10 failed /
5 not run**. No new guest run, broad log validation, whole CLI installation,
AWS instance or hosted workflow was launched for this component. Protected
integration and upstream-PR branches remain untouched, as do the separately
held libkqueue and native StackPool drafts.

Keep related source, tests and compact evidence together in two substantive
repository commits. Transfer them in bounded, resumable batches using
[CHECKPOINT-PUBLICATION.md](CHECKPOINT-PUBLICATION.md); do not copy source or
payload bodies into the conversation.
