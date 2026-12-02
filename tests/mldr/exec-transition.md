# Loader managed-exec transition

The loader now connects the matched-runtime ordinary-exec protocol declared in
`darlingserver/exec-transition.h`. The private carrier identifies an existing
Process and one pending attempt. It supplies no executable trust, guest owner
projection, native privilege or new saved-ID formula.

## Startup and completion

`process_special_env` parses the original `envp` with the shared strict parser.
An absent `__mldr_exec` selects initial launch. Malformed or duplicate fields
terminate startup before image loading or registration; `getenv` is not used to
select one of several carriers. The tuple remains in `load_results`, and its
environment representation survives the existing layout retry and architecture
re-exec paths, which occur before registration.

During setup, `checkin_process` has two routes:

| Route | Required call order |
|---|---|
| Initial launch | Existing `checkin`, including the lifetime reader, then the known `mldr_path(NULL, 0, ...)` call to require protocol version 1. |
| Managed replacement | Known `mldr_path` version check, then `exec_checkin` with the exact Process/attempt tuple and current main-stack hint. No legacy check-in fallback. |

Initial registration precedes version negotiation because an ordinary RPC must
not register the Process before its legacy lifetime reader is delivered. A
managed replacement instead uses the existing Process lifetime. Linux 5.3 and
newer retain the existing pidfd route with no lifetime pipe. On the older-kernel
route, a missing inherited writer is an error; the loader does not silently
create an unregistered replacement pipe. A supplied inherited writer retains
the existing socket-bitmap placement and ownership behavior.

Setup removes the carrier from native `environ`. Before building the guest
stack, main also filters the original environment array, which can differ from
`environ` after a native `setenv`. Removal compacts pointers and zeroes the
removed string while preserving every surviving string address. This avoids
stale pointers in a separate native environment array and handles a private
variable at the end without dereferencing the terminating null pointer.

`exec_complete` runs after the main image and dyld have loaded, existing
code-signing checks have returned, the guest stack is constructed, and the
dyld/path/UUID metadata calls have succeeded. It runs immediately before
`start_thread`, using the same exact tuple. Initial launch sends no completion.
Any returning load/metadata/registration/completion error terminates startup
before guest entry. This does not restore the previous image: native exec has
already replaced it by the time the loader runs.

The server's early `exec_checkin` owns task/thread/code-signing reset; completion
does not clear newly registered image metadata. It applies only the reviewed
ordinary-exec effect and notification. Trusted set-ID activation and shared
filesystem ownership authority remain separate work. Native thread teardown
passes null pointers for both appended Checkout outputs and preserves its
existing exit path.

## Actual-source controls

Run from the root checkout:

```sh
python3 -B tests/mldr/run-exec-transition.py
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
    python3 -B tests/mldr/run-exec-transition.py --sanitize
```

The driver extracts complete production definitions of main, environment
handling, setup/registration, both retry functions and native thread teardown.
It compiles them with the actual `loader.h`, the real 64-bit `stack.c`, the
shared transition parser and freshly generated RPC declarations. Extraction
masks comments and literals only to locate complete definitions; the compiled
bodies are unchanged. Test boundaries control memory mapping, image loading,
RPC endpoints, process exit and final guest transfer. They do not implement a
credential state machine or provide an alternate loader protocol.

The real stack builder writes into bounded test-owned storage; controls inspect
the resulting guest environment vector. Native environment operations remain
real, covering original/native arrays that alias and arrays that differ.
Registration controls distinguish initial lifetime delivery from managed
version negotiation, and reject transport/version/begin failures without a
fallback. Startup controls reject malformed/duplicate carriers and preserve
maximum-width identities, exercise load/stack/metadata/completion failures,
and require completion after all successful preparation stages.

Layout and architecture retry controls inspect the actual handoff before
registration. A separate bounded child performs a **real native exec** through
the actual layout-retry function, confirms the unchanged carrier in the new
process, reaches the existing retry limit and is reaped. The architecture
re-exec control intercepts its native exec call; it does not execute an i386
loader. Mapping and image-validation boundaries are controlled, so these tests
do not establish Mach-O acceptance or code-signing enforcement themselves.

All **43 checks pass** normally and with ASan/UBSan on native x86_64 GCC 14.2.0.
LeakSanitizer is disabled in this executor. The exact CMake registration,
`mldr_exec_transition`, passes **1/1** in a focused host configuration. It has a
30-second timeout and rejects `FAIL` or `BLOCKED`; the native retry's pipe wait
is independently bounded and kills/reaps its own child on failure.

The strict fixture compile scopes warning exceptions to existing unused
locals/parameters, signed loop comparisons in the old stack builder, and the
unused generated call-name helper. The new protocol functions and fixture keep
`-Wall -Wextra -Werror`; no production warning setting is changed.

### Before and after

Baseline root `a7d32c74d7b7aa046b1eb95e134cb9395af7edb9` executes **36 controls
with 20 failures**. Its actual loader does not parse/negotiate the carrier,
identify replacement check-in or call completion, and the independent native
environment array exposes the old string-compaction problem. The seven direct
tests of the new registration helper cannot run on that baseline because the
helper does not exist. The baseline retains its original `loader.h` and all
function bodies; only its old two-argument Checkout calls receive a signature
adapter supplying the newly appended null output pointers.

Reproduce the failing baseline without moving the checkout:

```sh
baseline_status=0
python3 -B tests/mldr/run-exec-transition.py \
    --baseline a7d32c74d7b7aa046b1eb95e134cb9395af7edb9 || baseline_status=$?
test "$baseline_status" -ne 0
```

These are native component controls. They do not supply the full guest exec
transaction witness, complete privileged-entry qualification, source-image
ownership authority, actual fork-boundary inheritance or the unresolved paired
setter contract. Full source/install and exact composed runtime evidence remain
required.

## Provenance

The implementation uses the existing Darling loader and the reviewed internal
server protocol, with ordinary native environment, descriptor and exec
interfaces. The fixture executes this project's own complete source bodies and
uses original inert input strings. No external implementation, restricted Apple
material, binary inspection, application-specific branch or undocumented
credential rule was used.
