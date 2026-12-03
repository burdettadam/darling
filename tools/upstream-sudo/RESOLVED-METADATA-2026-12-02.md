# Retain the resolved filesystem object through metadata queries

## Scope and result

This source increment gives the shared XNU path resolver an owned-descriptor
result and uses it for both stat ABIs. A metadata operation now keeps the object
it resolved through native stat and BSD-file-flag collection. Replacing or
unlinking its pathname after binding cannot redirect either read to the new
object at that name.

This is a prerequisite for the shared filesystem interface. It preserves the
existing guest owner/group conversion and does not supply trusted installed
ownership, complete access authorization, native mutation authority or set-ID
activation. The [ownership source assessment](OWNERSHIP-SOURCE-ASSESSMENT-2026-12-02.md)
records the remaining authority contracts. The descriptor-bound exec source
handoff is a separate [preceding increment](EXEC-IMAGE-HANDOFF-2026-12-02.md).

The reviewed XNU component is published at
[`bcf98d81d4448ff867017d0b255425fbf9101a22`](https://github.com/burdettadam/darling-xnu/commit/bcf98d81d4448ff867017d0b255425fbf9101a22),
tree `46b0a8ec790c5b053665f03f2c864ed42fa09ffa`, directly on
`982963053d716597ef27548d7cb6be2c42e36764`. All eleven published paths, contents
and modes were fetched and compared with the reviewed working files. The
sixteenth root composition pins server `514e05890d8881adbbbdbfc4d29fb07c65b0513d`, whose
only change after `890d3afa` is the Clang transport-driver link correction and
its record, and retains Libinfo `52801f36331f16328d8c532684b207933196ff8a`.

## Shared resolver and consuming operations

The internal `vchroot_resolve` interface returns an owned `O_PATH | O_CLOEXEC`
descriptor or a negative Linux error. Descriptor zero is a valid success.
Its final-link policy is explicit and separate from the expansion flags. The
caller must close the descriptor after the operation, including after a later
metadata error. The expanded pathname is diagnostic once that reference exists.

The admitted `openat2` fast path transfers the actual descriptor it already
opened. It still checks the existing path and host-export conditions before
admission; a rejected fast-path attempt closes its reference. The existing
pathname-only expansion interface retains its original ownership behavior.

The compatibility walk retains its existing component and symlink rules, then
opens the completed native path once. The existing `/.nofollow/` convention can
make expansion and the consuming syscall choose different final-link policies.
That case declines the fast path before binding and applies the consuming
operation's policy when the walk completes. It never publishes one object and
then follows its diagnostic pathname to select another.

Both `sys_fstatat` ABIs share one helper that resolves the object, reads native
metadata, obtains the existing BSD flags from the same descriptor, and closes
it once before guest conversion. `sys_stat` already delegates through fstatat;
both `sys_lstat` ABIs now use the same path with the existing final-link nofollow
flag and per-thread working directory. This also removes lstat's unbounded
pathname copy in favor of the shared bounded copy.

The existing BSD-flags helper handles an `O_PATH` descriptor's unsupported
`fgetxattr` operation through its `/proc/self/fd/<owned-fd>` path. That path
refers to the held object while it remains open. The controls observe the real
native `EBADF`, the subsequent held-object xattr read and its final close; they
do not replace the helper with a canned flags result.

Null and overlong path handling is retained. Invalid or non-stat flag
combinations preserve the existing ordering in which expansion errors precede
flag rejection. Translated `AT_EMPTY_PATH` does not introduce working empty-path
stat support: the existing resolver still rejects an empty path. Existing
`SYMLINK_NOFOLLOW_ANY` translation is not strengthened into a new intermediate
symlink prohibition. Native errors remain errors; inability to retain a
descriptor, including `EMFILE`, cannot fall back to an unbound metadata read.

## Validation

The [component fixture](../../src/external/xnu/darling/tests/vchroot-object/README.md)
compiles the actual complete TEST-mode resolver, complete stat/lstat/fstatat
adapters, actual flag and errno conversion, and the four production stat
conversion bodies. Real native descriptors, files, aliases, symlinks and xattrs
provide the observations. The guest output layout, device-number conversion and
guest UID/GID accessors are explicitly controlled seams; this fixture does not
validate the complete Darwin ABI or guest transport.

| Local control | Result | Interpretation |
|---|---:|---|
| Current native metadata fixture, GCC 14.2.0 | 335 checks, 0 failures | Both admitted fast path and compatibility walk execute. |
| Same metadata fixture, Clang 19.1.7 | 335 checks, 0 failures | Confirms compatibility with the additional native compiler family used by composed CI. |
| Same fixture with ASan/UBSan | 335 checks, 0 failures | No reported address/undefined-behavior failure; LeakSanitizer disabled in this executor. |
| Standalone registered component CTest | 1/1 passed | The actual `xnu_vchroot_object_metadata` registration invokes the complete driver. |
| Previously published XNU `982963053d716597ef27548d7cb6be2c42e36764` | 327 checks, 126 failures | Executed before-state failures; the absent owned API omits eight checks that require its successful descriptor result. |
| Existing owner-input fixture after allowing close in its syscall adapter | 71 checks, 0 failures | Existing owner-denial assertions and prohibition on native mutations remain intact. |
| Existing path-resolution suite | 52 descriptor checks and 1,105 path comparisons | Its three previously documented symlink-depth differences remain unchanged. |
| Acceptance collector controls | 71 tests passed | The new component case is required by name; a larger unrelated test total cannot replace it. |

The metadata controls cover all six stat/lstat/fstatat entry points across both
resolution routes. They replace or unlink the original name after resolution
and again after native stat, then require metadata and BSD flags to identify
the original held object. They also exercise guest absolute symlinks, relative
symlinks, final-link selection, case lookup, relative directory descriptors,
per-thread cwd distinct from native cwd, explicit host export and ordinary
input/error behavior.

Cleanup controls inject a native metadata failure, preserve output on error,
require the held descriptor's release, reuse the released descriptor number and
verify that later cleanup does not close its replacement. Separate bounded child
controls exercise descriptor zero and descriptor exhaustion. The fixture also
checks descriptor counts before and after the operation matrix. These concrete
checks establish their observed ownership behavior; they are not a general
leak-freedom claim.

The unchanged ownership-input fixture originally rejected the newly required
`close` syscall in its native adapter. Its only adapter expansion allows that
release operation. It still rejects native owner/group/mode mutation calls and
retains every previous expected result.

The sixteenth root acceptance ledger requires `xnu_vchroot_object_metadata`
alongside all previous component names and the original 128 cases: **143
required host tests**. Both standalone component CTest and the complete matched source build
use the same driver. A failed or blocked driver remains a failed test. The
candidate's full CI result must be recorded separately on its exact root tree
and component gitlinks; local evidence is not that result.

## Sixteenth composed execution

The [sixteenth candidate](SIXTEENTH-CANDIDATE-RESULTS.md), root
`3aedc87309e25b563370b1513d1cbcccee21e3b4`, built and installed the complete
matched source. All 142 earlier host cases passed, including the corrected
exec transport driver. The new metadata registration failed before compilation
because integrated CMake passed `--cc ""`; the Python driver's empty compiler
argument list made its first flag, `-D_GNU_SOURCE`, the attempted executable.
The 335 metadata controls did not execute in this run.

Standalone CMake explicitly discovered `HOST_CC`, while the full integrated
scope did not supply it. The earlier standalone pass therefore did not cover
the failing integrated invocation. Its result and the direct GCC/Clang/sanitizer
passes remain scoped local evidence. The required metadata host gate remains
failed in candidate 16, whose overall ledger is 8 passed, 11 failed and 5 not
run. The correction must exercise the integrated block with both unset and
empty compiler selection and preserve an explicit nonempty selection.

The reviewed two-file correction is published at XNU
[`539e2b986b55c1e9a6f389de0f0c9252424745a7`](https://github.com/burdettadam/darling-xnu/commit/539e2b986b55c1e9a6f389de0f0c9252424745a7),
tree `92f748a64243fde6fec6ec12b1c34a35eeae1cde`, directly on `bcf98d81`.
Integrated CMake now omits the optional `--cc` argument when `HOST_CC` is unset
or empty, retaining the driver's existing `CC_FOR_BUILD`/`cc` default. A nonempty
override is passed unchanged. The driver, production code, warnings, 60-second
timeout and `FAIL|BLOCKED` rule are unchanged.

The actual integrated block was extracted into a minimal CMake project. Its
historical form reproduced the exact failure for both unset and empty values.
The corrected form passed all 335 checks and its named CTest in three cases:
unset selection with default `cc`, explicitly empty selection with a verified
`CC_FOR_BUILD` wrapper, and a nonempty compiler/options override despite an
unusable `CC_FOR_BUILD`. The component README provides the commands and exact
observations. These local results do not amend candidate 16's failure or supply
the next full composed execution.

## Seventeenth composed execution

The [seventeenth candidate](SEVENTEENTH-CANDIDATE-RESULTS.md), root
`bc011b4585fea54af2705c1f1099c0caccdd7faa`, pins the corrected XNU `539e2b98`
with server `835fcaa7` and unchanged Libinfo `52801f36`. Its complete source
build and installation passed, as did all 144 required host cases.
`xnu_vchroot_object_metadata` passed in 1.28 seconds, executing the fixture that
candidate 16 could not compile. The existing exec transport control also passed.

Both unchanged-sudo 32-case recipe suites passed. The overall ledger returned
to 9 passed, 10 failed and 5 not run; guest ownership and privileged-entry
prerequisites still fail. This full execution validates the corrected host
registration without granting the shared operation authority or qualifying the
remaining guest filesystem and credential paths.

## Deliberate limits and next boundary

The compatibility walk's intermediate lookups are still pathname based. This
change does not make the entire resolution atomic, prove confinement or bind a
concurrent Process credential snapshot to every filesystem operation. It
establishes object continuity only after the final object has been bound.

Keeping an object open does not freeze its bytes or metadata. Native fields can
change while it is held, and the separate stat and xattr reads are not an atomic
metadata snapshot. The repaired guarantee is that both observations concern the
same selected object instead of two objects that successively occupy one name.

Stat conversion still reports the querying process's guest UID/GID, while other
existing interfaces expose different native or guest views. That discrepancy is
an outstanding shared-authority problem; this increment does not disguise it by
projecting root ownership. Open, access, creation, mode/owner changes and namespace
operations still require a coherent authority with documented installed origin,
generation, persistent alias semantics and native backing access.

No backend mount option, persistent metadata format, host identity projection,
privileged executor, startup root registration or saved-ID quirk is selected.
The unchanged guest ownership, copy-up, set-ID and independent credential gates
must pass through the complete operation path before replacement qualification.

## Provenance

The implementation follows the linked project resolver, syscall adapters,
BSD-flags helper and conversion interfaces. Native descriptor and metadata
semantics are described by the public Linux
[open](https://man7.org/linux/man-pages/man2/open.2.html),
[stat](https://man7.org/linux/man-pages/man2/stat.2.html) and
[getxattr](https://man7.org/linux/man-pages/man2/getxattr.2.html) contracts.
The tests are independent native fixtures around these project sources. No
restricted implementation, binary inspection, application-specific exception or
new dependency was used.
