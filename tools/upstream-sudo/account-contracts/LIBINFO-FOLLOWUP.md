# Libinfo follow-up: source findings and bounded validation

The findings below originated in a read-only audit of Libinfo commit
`7e923de22d29cc300302a2ec8b6a1c64b8a76014`. They are historical source findings,
not a claim that the current candidate still selects that revision or that
the eighth candidate demonstrated these guest failures. That candidate's
recorded result remains unchanged.

The later component revision
`a13e682ac4ea66347ed3c75ca1e71496756fcef6` corrects reentrant storage alignment
and capacity arithmetic; root candidate `a1734f5` selects that revision and
expands the public buffer fixture's alignment assertions. The subsequent cold
initialization increment corrects module publication and cache construction,
with source-bound native controls described below. It still requires a fresh
composed candidate and guest execution; component host results cannot qualify
milestone 4 by themselves. Component revisions must be published on the user's
Libinfo fork before a root candidate selects them.

## Contract and owning layer

Apple's public [passwd lookup manual][passwd-manual] and
[group lookup manual][group-manual] describe thread-safe lookup routines,
caller-supplied storage for the reentrant variants, and `ERANGE` when that
storage is insufficient. General implementation fixes therefore belong in
Libinfo. OpenDirectory and PAM should continue to consume that layer; neither
needs a private lookup cache, alternate account service or workaround for sudo.
Directory group discovery remains separate from installed process groups.

## Historical findings at 7e923de

| Finding | Exact selected source | Consequence and bounded correction |
|---|---|---|
| Unsynchronized lazy module publication | [`libinfo.c`][libinfo-source], `si_search_file` and `si_search`; [`si_module.c`][module-source], `si_module_with_name` | The static pointer reads and writes have no publication synchronization. Returning static storage does not itself synchronize concurrent access to the pointer or initialized state. Use an appropriate once/publication mechanism after reviewing provider initialization dependencies and failure behavior. A single lock held across recursive provider initialization can introduce a deadlock. |
| Repeated initialization of each cache-category mutex | [`cache_module.c`][cache-source], `si_module_static_cache` | The inner `CACHE_MAX` loop repeatedly initializes the same category mutex; its loop index does not select another mutex. Initialize each distinct mutex once and handle initialization failure consistently with the provider's lifetime rules. This is a source finding even if a particular pthread implementation happens to tolerate repetition. |
| Unaligned group-member pointer vector | [`libinfo.c`][libinfo-source], `copy_group_r` | The member vector begins immediately after variable-length strings, without padding for `char *` alignment. A caller receiving `char **gr_mem` needs an aligned vector within its supplied storage. Compute padding from the actual buffer position, include it in the capacity calculation, and retain a bounded terminating null pointer. |
| Narrowed buffer capacities and size accumulation | [`libinfo.c`][libinfo-source], `copy_user_r` and `copy_group_r`, plus their public `_r` callers | Public capacities are `size_t`, while the internal helpers accept `int` and accumulate lengths in `int`. Keep size arithmetic in `size_t`, check additions and multiplication before copying, and return the documented insufficient-buffer error before exceeding supplied storage. This audit does not claim that the current small fixture records trigger the narrowing. |

The mutex concern follows the [POSIX mutex initialization contract][mutex-contract],
which does not permit initializing an already
initialized mutex without an intervening valid destruction. None of these
findings selects undocumented Darwin behavior or establishes a runtime failure
in a completed integration run.

## Implemented corrections and remaining verification

The storage correction keeps the existing copy paths and public interfaces,
uses checked `size_t` planning, aligns member vectors from the actual caller
buffer address, and validates capacity before copying. Its native control
extracts the actual copy routines and covers every base-alignment offset,
exact capacity, insufficient buffers, terminated vectors and numerical
arithmetic limits without huge allocations or fictitious public capacities.
At the historical source it records 56 failed alignment assertions; at
`a13e682` it records 4,196 checks with zero failures. Details and provenance
are in the component's [storage control note][storage-controls].

The cold initialization correction removes redundant unsynchronized pointer
caches and reuses the selected built-in factories' existing `dispatch_once`
publication. Search's recursive provider discovery remains outside the
dynamic module lock. The optional cache initializes each distinct category
mutex once, rolls back only initialized predecessors after failure, and
publishes private storage only on complete success. A failed optional cache
keeps its static descriptor with null private storage, which existing fetch
and insertion paths already treat as a miss or no-op. Its once token remains
permanent; it does not poison the search provider or add retry semantics.

`libinfo_cold_initialization` runs eight fresh native cases under
ThreadSanitizer. Actual source bodies at `a13e682` demonstrate publication
races, 360 initialization calls for 18 mutex objects, and failed allocation
and rollback controls. The corrected source passes all eight, including
16 simultaneous cold callers, recursive discovery, failed-search fallback,
and mutex failures at the first, middle and last category. The actual cache
access bodies also validate safe disabled-cache behavior. The component's
[cold initialization note][cold-controls] records the exact baseline command,
native compiler, sanitizer results, failure counts and host-adapter limits.
These results do not substitute for guest dispatch or provider execution.

The remaining integration step is to select the reviewed user-fork revision,
rebuild the real source SDK and rerun all eight account cases, the existing
OpenDirectory/account-only PAM cases, original host controls and independent
privileged gates. All newly added component host controls remain required in
addition to the original 128-case host baseline.

## What the current account cases establish

`guest-accounts.reentrant-concurrent` uses four threads, sixteen rounds and all
four reentrant passwd/group APIs, for 256 calls. Each thread owns separate
records and buffers, and retained public fields are checked after the other
lookups complete. The test does not intentionally warm the search provider
before its workers, but linked framework initialization may already have done
so. It cannot deterministically prove race-free first publication.

`guest-accounts.reentrant-buffers` uses valid nonzero insufficient capacities,
checks exact `ERANGE` and exterior guards, and retries with full storage. The
expanded fixture in `a1734f5` shifts caller buffers through every
pointer-alignment offset and explicitly asserts the alignment and bounds of
returned group-member vectors. It still copies pointers with `memcpy` only
after validation, so a malformed backend result becomes a failed assertion
rather than an unchecked pointer-slot dereference. Its small real fixture
records do not exercise integer-width boundaries; the component arithmetic
controls cover those separately. This describes the expanded test's assertions,
not a passing result inferred from an earlier candidate's smaller fixture.

The original six cases retain lookup/enumeration, directory membership,
OpenDirectory consistency and three account-only PAM cases. All eight
require ordinary entry and unchanged installed groups. Their results cover the
specified fixture operations, not general Libinfo thread safety, password
authentication, credential establishment, sessions or actual sudo execution.

## Provenance

The audit and corrections use the exact Darling Libinfo source and public API
documentation. They introduce no implementation copied from external projects,
restricted Apple material, private-memory observation or binary instruction
inspection. The fixes are general changes at the existing owning layer, with
their own reviewed diff and source-bound validation.

[libinfo-source]: https://github.com/darlinghq/darling-Libinfo/blob/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj/libinfo.c
[module-source]: https://github.com/darlinghq/darling-Libinfo/blob/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj/si_module.c
[cache-source]: https://github.com/darlinghq/darling-Libinfo/blob/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj/cache_module.c
[passwd-manual]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/getpwnam_r.3.html
[group-manual]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/getgrnam_r.3.html
[mutex-contract]: https://man7.org/linux/man-pages/man3/pthread_mutex_destroy.3p.html
[storage-controls]: ../../../src/external/Libinfo/tests/REENTRANT-STORAGE.md
[cold-controls]: ../../../src/external/Libinfo/tests/COLD-INITIALIZATION.md
