# Paired credential contract review

## Decision and scope

**The general Darwin saved-ID transition rule remains unresolved.** This review
does not approve a security-sensitive compatibility rule, change the existing
fixture's assertions, or qualify a Darling runtime. The separate
`Reviewed saved-ID transition rules` acceptance gate must remain blocked.

The reviewed fixture is `tools/darwin-credential-contracts/credential-pairs.c`
at candidate `2954931baa6f40c2d984fd072ee82571112046fc`. Its SHA-256 is
`733213c407ce00977133c594af726e4263ca5c024a037963f348772d5fe8b65a`.
It is byte-identical to the fixture used by the existing native run described
below. [saved-id-review.json](saved-id-review.json) records the source bindings,
retrieved references, verified observations, and open questions in machine-readable
form. A changed fixture or build-selection source requires a new review.

## Public contract evidence

The archived Apple [setreuid][apple-uid] and [setregid][apple-gid] descriptions
cover real/effective assignments, the `-1` sentinel, privileged changes, and
swapping the two IDs without privilege. They omit a saved-ID update rule. Their
`EPERM` summaries are narrower than their own swap descriptions; those short
summaries do not resolve every permission case. The same omissions remain in
Apple's published manual files at XNU commit
`f6217f891ac0bb64f3d375211650a4c1ff8ca1ea` ([UID][current-uid], [GID][current-gid]).
Only the API manuals were used; kernel implementation behavior is not an oracle.

Apple's [compat(5)][compat] at Libc commit
`71bbe350ab79eef58113991d817ccc6165061a64` says that `_DARWIN_C_SOURCE` selects
SUSv3 conformance, and currently supported platforms expose conforming variants.
The native CMake project defines that macro. The guest build also defines it,
and `darling-clang` selects x86_64 with `__DARWIN_ONLY_UNIX_CONFORMANCE=1`.
This identifies the promised standards mode; it does not silently upgrade that
promise to every later POSIX revision.

| Reference | Relevant boundary |
| --- | --- |
| SUSv3 / Issue 6 [setreuid][susv3-uid] | Allows an effective UID matching a current real, effective, or saved UID; unprivileged real-ID choices are unspecified. It supplies no saved-ID update rule. |
| SUSv3 / Issue 6 [setregid][susv3-gid] | Specifies saved-ID based permissions and unchanged real/effective GIDs on failure. Its informative usage text describes later restoration of the saved GID. It supplies no general saved-ID update rule. |
| POSIX Issue 7 [UID][posix7-uid] / [GID][posix7-gid] | Adds a saved-ID update condition: an explicit real-ID argument, or an effective-ID assignment differing from the previous real ID, records the resulting effective ID as saved. The change history identifies this addition. |
| POSIX Issue 8 [UID][posix8-uid] / [GID][posix8-gid] | Retains that condition. It does not turn the newer rule into evidence of the selected Darwin behavior. |
| Apple [Secure Coding Guide][guide] | Describes paired setters as affecting saved IDs in some cases, with system-dependent semantics; describes effective-only changes as preserving real and saved IDs. It gives no missing paired-setter formula. |

The fixture's initial saved IDs are justified by Apple's [exec contract][exec]:
ordinary invocation of the root-owned mode-6755 executable establishes effective
and saved IDs of zero. Effective-only setup and independent child challenges
then isolate permission observations; they do not directly read a saved-ID field.

## Verification of the existing native evidence

The public [run 46716686067][run] used source
`9efd83b54e060646aa3397c78b994aba024e4d40`. The checkout SHA in the downloaded
[Intel job 142890569124][intel] log agrees with the run metadata. The workflow
builds this source, signs its own executable, installs mode 6755 with owner 0:0,
and invokes CTest as the ordinary runner. The log confirms those fixture checks,
macOS **26.6.1**, build **25G76**, Darwin **25.6.0**, **x86_64**, and initial
`(ruid,euid,rgid,egid) = (501,0,20,0)`.

All 30 pair calls and 120 independent challenges were read and checked against
the committed [OBSERVATIONS.md](../../darwin-credential-contracts/OBSERVATIONS.md).
All case-completion counters are zero, and the final marker explicitly labels
saved-ID observations `unreviewed`. The normalized matrix agrees with that report.
The UTF-8 decoded job log has SHA-256
`4f823d59e6daff965b3ac6b70c438c14c8cfb74be822c8ab49cb08139f828bcb`.
Raw runner logs are not copied into this source tree.

The Intel job succeeded. The overall workflow did not succeed: the ARM job was
cancelled before any steps ran. There is no ARM observation. The available log
does not record a signed executable digest, so the evidence binds the checkout,
build recipe, fixture checks, and API calls, not a retained native image hash.

### Exact bounded matrix

`R` is 501 for UID and 20 for GID; `A=61001`, `B=61002`, and `-` means `-1`.
Privileged cases start at `(R,0,0)`; unprivileged cases start at `(R,A,0)`.
Group permission challenges have a nonzero effective UID. Results below agree
in both domains. Every resulting-real-ID challenge succeeded; every unlisted
candidate among `0,R,A,B` failed with `EPERM`.

| Case | Arguments | Observed return | Observed real/effective | Accepted non-real challenge targets |
| --- | --- | --- | --- | --- |
| root-no-op | `(-,-)` | 0 | `(R,0)` | `0` |
| root-effective-to-real | `(-,R)` | 0 | `(R,R)` | none among candidates |
| root-explicit-current-real | `(R,-)` | 0 | `(R,0)` | `0` |
| root-real-only | `(A,-)` | 0 | `(A,0)` | `0` |
| root-effective-only | `(-,A)` | 0 | `(R,A)` | `A` |
| root-both-different | `(A,B)` | 0 | `(A,B)` | `B` |
| root-both-same | `(A,A)` | 0 | `(A,A)` | none among candidates |
| unprivileged-no-op | `(-,-)` | 0 | `(R,A)` | `A` |
| unprivileged-swap | `(A,R)` | 0 | `(A,R)` | `R` |
| unprivileged-real-to-effective | `(A,-)` | 0 | `(A,A)` | none among candidates |
| unprivileged-effective-to-real | `(-,R)` | 0 | `(R,R)` | none among candidates |
| unprivileged-unrelated-real | `(B,-)` | -1 / EPERM | `(R,A)` | `0` |
| unprivileged-unrelated-effective | `(-,B)` | -1 / EPERM | `(R,A)` | `0` |
| unprivileged-partial-rejection | `(A,B)` | -1 / EPERM | `(R,A)` | `0` |
| unprivileged-saved-only | `(-,0)` | 0 | `(R,0)` | `0` |

“None among candidates” does not prove that saved equals real; an untested
saved value would produce the same observation. The matrix is consistent with
successful calls making saved equal the resulting effective ID, but it does not
prove that formula for all states, modes, architectures, or Darwin releases.

## Assertion decisions

| Existing assertion or observation | Review decision |
| --- | --- |
| Seven privileged real/effective cases | Their success and requested real/effective assignments are supported by the public manuals and standards. Saved-ID effects remain separate. |
| Unprivileged `(-,-)` and `(-,R)` real/effective results | Supported for these fields. Calling a case “no-op” must not imply that its saved ID is unchanged. |
| Unprivileged UID swap and real-to-effective | Apple's description supports them; SUSv3 leaves unprivileged real-ID choices unspecified. Retain the existing assertions, without presenting them as a universal POSIX rule. |
| Unprivileged GID swap and real-to-effective | Apple's description and the bounded native run support the fixture outcomes, while the SUSv3 permission list is narrower for the `(R,A,0)` setup. Resolve the target contract explicitly before generalizing. |
| Three unrelated-ID rejections | `EPERM` is supported. The GID real/effective failure state has a stated standards guarantee. The corresponding UID failure state remains an observation. |
| Saved-only effective request `(-,0)` | SUSv3 permits the saved target and the native call succeeded; the archived Apple permission description omits it. Retain observation-only classification pending an explicit target-contract decision. |
| Saved-ID effects of every successful/rejected pair call | No general Darwin rule is approved. Do not promote these observations into the saved-ID runtime gate. |

Two verified results specifically prevent importing the newer POSIX rule:

1. From `(R,0,0)`, `(-,R)` rejects a later challenge for zero. The newer
   condition would leave the saved zero available because the real argument
   is omitted and the effective argument equals the old real ID.
2. From `(R,A,0)`, `(-,-)` accepts a later challenge for `A` and rejects zero.
   The newer condition would leave saved zero unchanged because neither ID
   is assigned. Thus preserving real/effective IDs alone is insufficient.

These are comparisons of documented conditions with measured public-API
results, not an inference from Linux or Darling implementation semantics.

## Evidence still needed

The ledger retains the following unresolved decisions:

1. **Target scope and security review.** Select the advertised Darwin/macOS
   versions and architectures, identify the exact supported ABI/conformance
   mode, and obtain explicit maintainer review of any undocumented rule.
   macOS 26.6.1 Intel observations alone do not establish the advertised 26.4
   target, older releases, or ARM behavior.
2. **Saved-ID updates.** Review all successful cases above, especially the two
   distinguishing cases. Add states with a known nonzero saved ID distinct
   from real/effective, explicit current-ID arguments, and repeated paired
   calls before adopting a general transition formula.
3. **Permission boundary.** Resolve saved-only effective requests and the
   unprivileged real-ID cases against the chosen target contract. Add a
   saved-only real-ID request using nonzero identities so normalization does
   not accidentally restore effective root and invalidate a challenge.
4. **Failure state.** Obtain a target-specific guarantee or reviewed repeated
   observation for UID partial rejection and both domains' saved-ID state on
   failure. The existing UID calls recorded no partial change; that bounded
   fact is not an approved failure-atomicity rule.
5. **Independent fixtures and runtime evidence.** Cover a real-ID-zero
   temporary-permission sequence independently if it is required by sudo's
   selected configuration. Establish complete probe coverage and bind actual
   guest results to the reviewed source. No case may pass from a native
   observation or host control alone.

The existing challenge method loses discrimination when target equals real;
it also tests only four candidate values. A future fixture should first use
effective-only positive/negative controls on fresh states and separately
report setup failures. It must retain zero/nonzero privilege checks and
independent subprocesses, and must not introduce a private saved-ID getter.

## Source-bound review receipt

`review.py --source-root CHECKOUT --source-sha FULL_SHA` verifies that its
committed ledger, review document, and bound fixture/build-selection files
match that exact checkout. It prints a deterministic public review receipt
and exits **2 while unresolved**. Input errors exit 1 without a receipt.
The output always has `review_qualified=false` and `runtime_qualified=false`;
it does not create JUnit or any guest result.

The integration owner may save it as
`privilege-contracts/results/credential-saved-id-review.json` and seal it
with the primitive phase. That artifact explains the blocked decision; it
must not produce `credential-saved-ids.status=0` or substitute for
`guest-credentials.saved-ids`. A successful host control only validates
the receipt machinery. Run `python3 tools/upstream-sudo/credential-pairs/test-review.py`
for those synthetic controls.

## Provenance

This review uses public Apple API documentation, published POSIX/SUS contracts,
our existing fixture/build sources, and the retrieved public job log. The
external manuals are summarized, not copied. No restricted Apple source,
CoreCrypto material, disassembly, kernel implementation, Linux behavior, or
Darling behavior was used to select a saved-ID expectation. No guest was run
and no credential backend was changed during this review.

[apple-uid]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setreuid.2.html
[apple-gid]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setregid.2.html
[current-uid]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/man/man2/setreuid.2
[current-gid]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/man/man2/setregid.2
[compat]: https://github.com/apple-oss-distributions/Libc/blob/71bbe350ab79eef58113991d817ccc6165061a64/gen/compat.5
[susv3-uid]: https://pubs.opengroup.org/onlinepubs/009695399/functions/setreuid.html
[susv3-gid]: https://pubs.opengroup.org/onlinepubs/009695399/functions/setregid.html
[posix7-uid]: https://pubs.opengroup.org/onlinepubs/9699919799/functions/setreuid.html
[posix7-gid]: https://pubs.opengroup.org/onlinepubs/9699919799/functions/setregid.html
[posix8-uid]: https://pubs.opengroup.org/onlinepubs/9799919799/functions/setreuid.html
[posix8-gid]: https://pubs.opengroup.org/onlinepubs/9799919799/functions/setregid.html
[guide]: https://developer.apple.com/library/archive/documentation/Security/Conceptual/SecureCodingGuide/Articles/AccessControl.html
[exec]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
[run]: https://github.com/burdettadam/darling/actions/runs/46716686067
[intel]: https://github.com/burdettadam/darling/actions/runs/46716686067/job/142890569124
