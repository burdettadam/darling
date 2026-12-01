# Guest supplementary-group contracts

This test-only matrix exercises public group APIs directly. It is a separate
replacement gate and never calls the Darling sudo shim. Its CTest cases use four
signed copies of `guest-groups.c`, staged before prefix startup:

| Name | Guest owner | Mode | Expected effective UID/GID |
|---|---|---|---|
| `normal` | `0:0` | `0755` | Invoking guest IDs |
| `setuid` | `0:0` | `4755` | `0`, invoking guest GID |
| `setgid` | `0:0` | `2755` | Invoking guest UID, `0` |
| `setid` | `0:0` | `6755` | `0:0` |

All cases require the invoking nonzero real UID/GID. A missing set-ID transition
is a failed assertion. If the required effective UID is absent, the fixture
records another failed prerequisite and does not attempt the privileged group
mutations. It cannot qualify the root lane by running ordinary-user tests or
reporting a skip. The existing privilege suite separately checks the installed
ownership, taint, access and native-host boundaries.

The fixture selects the core process-list `getgroups` API. The public
[`getgroups` manual in the pinned XNU checkout][group-manual] documents a
different variant selected by `_DARWIN_C_SOURCE` or
`_DARWIN_UNLIMITED_GETGROUPS`: that variant returns the user's default directory
membership and does not reflect `setgroups` in this process or its ancestors.
It may also exceed `NGROUPS_MAX`. The source rejects those extension macros at
compile time so this suite cannot accidentally confuse the two contracts.
Unchanged sudo enables the extension for group discovery; that directory-service
path remains a separate requirement. Its different list is not, by itself, a
defect or a reason to replace the documented extension with the core syscall.

## Contracts

Each executable reads the current complete list and exercises count-only calls,
negative capacities, a buffer above the maximum group count, and an inaccessible
mapping. A zero-capacity query must ignore its output pointer. A nonempty group
list must produce `EFAULT` for an inaccessible output. A positive short-buffer
case runs when the initial list contains at least two entries. The root lane
also installs the maximum-length list and tests its short-buffer error
unconditionally.

The fixture prints the initial count, and the integration runner uses verbose
CTest output for every group lane, including successful ones. This keeps the
count-dependent coverage and the actual identity prerequisites visible in the
job log without artifact uploads. A passed case does not imply that its
positive short-buffer or nonempty-output fault assertion was exercised.

The two non-root effective-UID cases require `EPERM` for an unchanged SET, an
empty SET, and a replacement list. Each rejection must leave the group state
unchanged. The set-group-ID case specifically establishes that effective GID
zero does not authorize `setgroups`.

The root effective-UID cases install a full list, read it back, reject an
oversized list and inaccessible input without changing state, clear the list,
and restore the original list. They check fork/exec inheritance and the native
host boundary while the guest list differs from its initial state, then repeat
those checks after restoration. All cases also test failed exec, fork and
successful exec with the original list. Group equality compares the full sorted
multiset, including duplicate multiplicity; no ordering or terminator convention
is assumed. Copy-fault tests do not promise rollback of a partially written
caller buffer. The current inaccessible mappings test complete faults, not a
positive short transfer across a page boundary.

The [existing native credential helper](../contracts/native-credentials.c)
retains its original two-argument interface. The new optional third argument is
a comma-separated native `getgroups()` list, or `none` for an empty list. It
checks that native supplementary groups and all six native UID/GID values remain
unchanged. Input parsing rejects signs, empty elements, whitespace, overflow and
the `-1` sentinel. This helper remains an ordinary ELF executable with no set-ID
bits. Do not substitute `id -G` for the expected supplementary list: that command
can include primary IDs that are absent from `getgroups()`.

Capture the host list before starting the guest, for example:

```sh
host_groups=$(python3 -c 'import os; print(",".join(map(str, os.getgroups())) or "none")')
```

## Build and execution

Compile `guest-groups.c` with the source-coherent SDK, installed guest libraries,
linker and signer used by the unchanged sudo recipe. Use strict C11 warnings and
`-U_DARWIN_C_SOURCE -U_DARWIN_UNLIMITED_GETGROUPS`. Compile the existing native
helper using the host compiler.
Stage the four signed guest images using the same ownership/mode process as
[the privilege matrix](../contracts/README.md), then configure:

```sh
cmake -S tools/upstream-sudo/groups -B "$work/group-ctest" \
  -DGUEST_GROUP_PROBE_DIR=/opt/darling-group-contracts \
  -DGUEST_REAL_UID="$guest_uid" -DGUEST_REAL_GID="$guest_gid" \
  -DNATIVE_CREDENTIAL_HELPER="/Volumes/SystemRoot$work/native-credentials" \
  -DHOST_UID="$host_uid" -DHOST_GID="$host_gid" -DHOST_GROUPS="$host_groups"
(cd "$work/group-ctest" && ctest -N)
(cd "$work/group-ctest" && ctest --output-on-failure)
```

The suite reuses `contracts/run-contract.sh`, including its bounded execution,
disconnected stdin, and separate launcher/guest exit-status checks. CTest
requires the final success marker and rejects every `FAIL:` line. It has no
`WILL_FAIL` or skip conversion. The caller owns the fresh prefix, installation,
shutdown, survivor checks and host cleanup. Each case runs serially.

## Local fixture validation

On December 1, 2026 the fixture compiled to an x86_64 Mach-O object with the
source SDK and strict C11 warnings; it was not linked, signed or executed as a
guest image. CMake/CTest 3.13 discovered all four cases. Wrapper-only controls
accepted a complete successful result and retained nonzero failures for missing
result markers, missing guest status, guest errors, launcher errors and explicit
`FAIL:` output. The native helper's original and matching-list interfaces passed
with ASan/UBSan; wrong-list input returned 1, and malformed, overflow or sentinel
input returned 2. LeakSanitizer was disabled in this executor. These checks
validate fixture construction and result handling only.

## Coverage and provenance

These sources and CTest discovery alone claim no guest result. A complete
source-coherent build and a recorded guest run are still required. A passed
ordinary lane cannot qualify missing root execution. The fixtures do not prove
concurrent fork-time mutation exclusion, thread credentials, saved-ID rules,
dynamic `initgroups` membership, group-only taint, trusted filesystem group
permissions, or PAM. No production
credential policy is added here.

The C source cites Apple's public `getgroups`, `setgroups` and `execve` manuals
and the public `fork` manual retained in the pinned XNU checkout. Tests are
independently written from those observable contracts and
Darling's native-host isolation requirement. No Apple implementation, restricted
source, disassembly, external test fixture or undocumented saved-ID observation
was used. The runner and native six-ID assertions reuse existing project code.

[group-manual]: https://github.com/burdettadam/darling-xnu/blob/f2d607ed426c6343187f21f05b7f2943ec5dcf4b/bsd/man/man2/getgroups.2
