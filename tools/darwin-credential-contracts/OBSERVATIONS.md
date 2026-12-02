# Credential pair observations, 2026-12-01

Status: native public-API evidence for review. No production saved-ID rule is
approved or implemented by this report.

## Recorded execution

- Source: [`9efd83b54e060646aa3397c78b994aba024e4d40`][source].
- [Intel job 142890569124][intel] passed all 30 pair cases and 120 independent
  saved-ID challenges, with zero fixture or documented-contract failures.
- Platform: macOS **26.6.1**, build **25G76**; Darwin **25.6.0**; **x86_64**.
- Verified fixture: root-owned executable, mode `6755`; initial
  `(ruid,euid,rgid,egid) = (501,0,20,0)`. Both saved IDs initially equal zero
  under the public [`execve` contract][execve].
- [ARM job 142890569432][arm] was cancelled before any steps ran. There is no
  ARM execution result, and no cross-architecture agreement is claimed here.

## Observed transitions

The UID and GID results are identical after substituting `R = 501` for user
IDs and `R = 20` for group IDs. `A = 61001`, `B = 61002`. The initial tuple
is `(real,effective,saved)`. A privileged case has effective UID zero; an
unprivileged group case explicitly drops effective UID before its pair call.

The final column records successful non-real targets among `0`, `R`, `A`, and
`B` after an independent child normalizes its effective ID to its resulting
real ID. It records `seteuid`/`setegid` acceptance, not a direct saved-ID getter.
The resulting real ID is always accepted. Every other candidate fails with
`EPERM`. "None" does not distinguish a saved ID equal to the real ID from an
untested value. See the [test method](README.md) for the exact isolation and
normalization steps.

| Initial state | Pair arguments | Return | Resulting real/effective | Accepted non-real challenge targets |
| --- | --- | --- | --- | --- |
| privileged `(R,0,0)` | `(-1, -1)` | success | `(R, 0)` | `0` |
| privileged `(R,0,0)` | `(-1, R)` | success | `(R, R)` | none among candidates |
| privileged `(R,0,0)` | `(R, -1)` | success | `(R, 0)` | `0` |
| privileged `(R,0,0)` | `(A, -1)` | success | `(A, 0)` | `0` |
| privileged `(R,0,0)` | `(-1, A)` | success | `(R, A)` | `A` |
| privileged `(R,0,0)` | `(A, B)` | success | `(A, B)` | `B` |
| privileged `(R,0,0)` | `(A, A)` | success | `(A, A)` | none among candidates |
| unprivileged `(R,A,0)` | `(-1, -1)` | success | `(R, A)` | `A` |
| unprivileged `(R,A,0)` | `(A, R)` | success | `(A, R)` | `R` |
| unprivileged `(R,A,0)` | `(A, -1)` | success | `(A, A)` | none among candidates |
| unprivileged `(R,A,0)` | `(-1, R)` | success | `(R, R)` | none among candidates |
| unprivileged `(R,A,0)` | `(B, -1)` | `EPERM` | `(R, A)` | `0` |
| unprivileged `(R,A,0)` | `(-1, B)` | `EPERM` | `(R, A)` | `0` |
| unprivileged `(R,A,0)` | `(A, B)` | `EPERM` | `(R, A)` | `0` |
| unprivileged `(R,A,0)` | `(-1, 0)` | success | `(R, 0)` | `0` |

Two observations distinguish these calls from an effective-only setter:

1. Starting at `(R,0,0)`, pair `(-1,R)` succeeds, but a later effective-ID
   challenge for zero fails. Starting at `(R,A,0)`, even pair `(-1,-1)` leaves
   real/effective unchanged while a subsequent challenge accepts `A` and
   rejects zero.
2. The three rejected pair requests preserve real/effective IDs and the
   ability to restore zero. There was no observed partial update, including
   the UID cases whose failure state the test deliberately does not assert.

For these inputs, successful results are consistent with the saved ID becoming
the resulting effective ID. That is an interpretation of this bounded matrix,
not an established general rule. Apple's pair manuals do not specify that
transition; the observations do not establish behavior on older Darwin releases
or Darling's advertised macOS 26.4 release. An undocumented security behavior
requires the explicit review specified in `AGENTS.md` before adoption.

## Existing Libc wrappers and upstream sudo

The pinned Darling Libc [`setreuid` wrapper][libc-uid] and
[`setregid` wrapper][libc-gid] cache a process-local ID, avoid changing real IDs,
and delegate only effective changes. They therefore cannot provide the observed
real/effective swaps. From the privileged fixture `(R,0,0)`, the native pair
`(A,-1)` succeeds and changes the real ID; a fresh call to the existing wrapper
would instead reject `A` because it differs from the real and cached IDs, even
though the effective UID is zero. This is a documented real-ID/permission gap
independent of the unresolved saved-ID update rule.

With a correct effective-only lower layer, the wrappers also
preserve restoration rights in the `(-1,R)` and `(-1,-1)` examples where the
native paired call no longer permits restoring zero. These are distinct
compatibility gaps; passing an effective-only regression does not fix the pair.

Unchanged sudo v1.9.17p2, commit
[`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`][sudo-source], has a
[`HAVE_SETREUID` permission path][sudo-perms] selected after `HAVE_SETRESUID`
and before its effective-only fallback. That path deliberately keeps **real
UID zero** during temporary permission changes, and requests root effective UID
before restoring other state. Its [command execution path][sudo-exec] uses the
pair API for final real/effective runas IDs when `HAVE_SETREUID` is selected.
Our nonzero-real-ID fixture does not establish whether sudo's real-UID-zero
restoration sequence succeeds. The loss of a saved zero alone would not prove
that it fails, because zero may remain available as the real UID.

The integration recipe targets `x86_64-apple-darwin19` and supplies no override
for the setter feature checks. However, the generated `HAVE_SETRESUID`,
`HAVE_SETREUID`, and `HAVE_SETEUID` values have not been recovered from its
actual build. The [earlier completed build log][sudo-run] omits those checks and
has no retained artifact. The [next integration diagnostic][config-diagnostic]
prints the generated credential feature macros immediately after configure and
before make, but it has not produced a result here. Confirm those configuration
values before calling the source path above the selected Darling configuration
or proposing a pair implementation specifically to unblock sudo.

## Provenance

Measurements come from executing our independently written C program against
documented public APIs. The fixture and interpretation use the public Apple
manuals and guide linked from [README.md](README.md). The Libc and sudo source
review only identifies existing call paths; no external implementation was
copied into this test or a production implementation. No restricted Apple
source, disassembly, or Apple binary inspection was used.

[source]: https://github.com/burdettadam/darling/tree/9efd83b54e060646aa3397c78b994aba024e4d40/tools/darwin-credential-contracts
[intel]: https://github.com/burdettadam/darling/actions/runs/46716686067/job/142890569124
[arm]: https://github.com/burdettadam/darling/actions/runs/46716686067/job/142890569432
[execve]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
[libc-uid]: https://github.com/burdettadam/darling-Libc/blob/9f761b94f48513692bb0dd7c30b948ceb7bd6843/compat-43/setreuid.c
[libc-gid]: https://github.com/burdettadam/darling-Libc/blob/9f761b94f48513692bb0dd7c30b948ceb7bd6843/compat-43/setregid.c
[sudo-source]: https://github.com/sudo-project/sudo/tree/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4
[sudo-perms]: https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/plugins/sudoers/set_perms.c#L849
[sudo-exec]: https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/src/exec.c#L201
[sudo-run]: https://github.com/burdettadam/darling/actions/runs/46609050934/job/142509233319
[config-diagnostic]: https://github.com/burdettadam/darling/blob/fdb236e2983b77d2c65d9186fa5e1e0c95a9104c/tools/upstream-sudo/build-and-stage.sh
