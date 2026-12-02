# Libinfo follow-up: source findings and bounded validation

This is a read-only audit of the selected Libinfo commit
`7e923de22d29cc300302a2ec8b6a1c64b8a76014`. It records implementation follow-up
for milestone 4, not observed guest failures or completed fixes. The current
account increment adds public-API tests in the root fork and leaves this
component pin unchanged. Component changes must be published on the user's
Libinfo fork before a new integration candidate selects them.

## Contract and owning layer

Apple's public [passwd lookup manual][passwd-manual] and
[group lookup manual][group-manual] describe thread-safe lookup routines,
caller-supplied storage for the reentrant variants, and `ERANGE` when that
storage is insufficient. General implementation fixes therefore belong in
Libinfo. OpenDirectory and PAM should continue to consume that layer; neither
needs a private lookup cache, alternate account service or workaround for sudo.
Directory group discovery remains separate from installed process groups.

## Findings in the selected source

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

## Focused implementation and verification sequence

1. Correct cache initialization and module publication at their existing Libinfo
   entry points. A native component control should exercise simultaneous first
   access, record one initialization per actual object, and cover recursive
   provider discovery without holding an incompatible outer lock. Check the
   selected providers' failure and lifetime rules before choosing a permanent
   once token. A normal warmed-up lookup stress test cannot substitute for this
   deterministic initialization control.
2. Introduce checked storage planning for the existing reentrant copy paths.
   Cover small real buffers at every relevant base-alignment offset, names and
   member counts that change alignment, exact sufficient capacity and one-byte
   insufficiency. Validate successful public fields and all returned public
   pointers within caller storage. Preserve external canaries after failure;
   do not require unspecified error-path record contents to remain unchanged.
3. Test arithmetic boundaries through the storage-planning helper using
   numerical lengths/capacities. Do not allocate multi-gigabyte test records or
   claim a capacity larger than an actually supplied public-API buffer. Use
   small real records for public lookup/error/retry tests. Keep password fields
   and contents out of test output.
4. Select the reviewed user-fork component revision in a fresh root candidate.
   Rebuild the real source SDK and rerun all eight account cases, the existing
   OpenDirectory/account-only PAM cases, original host controls and independent
   privileged gates. A component host pass alone cannot qualify the guest path.

## What the current account cases establish

`guest-accounts.reentrant-concurrent` uses four threads, sixteen rounds and all
four reentrant passwd/group APIs, for 256 calls. Each thread owns separate
records and buffers, and retained public fields are checked after the other
lookups complete. The test does not intentionally warm the search provider
before its workers, but linked framework initialization may already have done
so. It cannot deterministically prove race-free first publication.

`guest-accounts.reentrant-buffers` uses valid nonzero insufficient capacities,
checks exact `ERANGE` and exterior guards, and retries with full storage. Its
32 KiB success buffers and small fixture records do not exercise integer-width
boundaries. Group-member pointers are copied from the bounded vector with
`memcpy` before use, so this fixture does not dereference an unvalidated or
unaligned pointer-vector slot; it also does not assert that the returned vector
is aligned. A passing result cannot close the separate alignment finding.

The original six cases retain lookup/enumeration, directory membership,
OpenDirectory consistency and three account-only PAM cases. All eight
require ordinary entry and unchanged installed groups. Their results cover the
specified fixture operations, not general Libinfo thread safety, password
authentication, credential establishment, sessions or actual sudo execution.

## Provenance

The audit used the exact, already-selected Darling Libinfo source and public API
documentation. It introduces no implementation copied from external projects,
restricted Apple material, private-memory observation or binary instruction
inspection. The future fixes must be general changes at the existing owning
layer, with their own reviewed diff and source-bound validation.

[libinfo-source]: https://github.com/darlinghq/darling-Libinfo/blob/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj/libinfo.c
[module-source]: https://github.com/darlinghq/darling-Libinfo/blob/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj/si_module.c
[cache-source]: https://github.com/darlinghq/darling-Libinfo/blob/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj/cache_module.c
[passwd-manual]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/getpwnam_r.3.html
[group-manual]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/getgrnam_r.3.html
[mutex-contract]: https://man7.org/linux/man-pages/man3/pthread_mutex_destroy.3p.html
