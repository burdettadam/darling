# Credential cohort qualification, December 1, 2026

**Replacement remains unqualified.** This report records the completed
ownership-input cohort, earlier credential/group results and separately
reviewed components. It does not convert host fixtures, shim execution, or
missing set-ID transitions into replacement evidence. Development and CI remain
on the public forks.

## Latest completed ownership-input cohort

[Run 46757311624][ownership-run], job `143036282201`, completed on December 1,
2026, at 3:37:42 PM MST (22:37:42 UTC), without cancellation. It tested:

| Component | Exact revision |
|---|---|
| Main integration | `95b284c7f9a7e7f120f3533a18db19f40bd7e672` |
| Main tree | `86a5042f3a3c1ca299dea9a49e87b3dd5bc42377` |
| darlingserver | `f49bb60910dc7661624235d4ab63b33e69efdc7d` |
| XNU | `625ede4977af783d58729b985982a60b9d32d786` |
| Libc | `9f761b94f48513692bb0dd7c30b948ceb7bd6843` |
| libutil | `1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955` |

The standard `ubuntu-26.04` GitHub-hosted runner used the existing `ci-approval`
environment. The full CLI compilation, normal install and unchanged sudo recipe
completed. The combined build/test step remained failed because the required
token-activation fixture failed; independent guest stages still ran. No Actions
cache or artifact upload was added.

| Gate | Observed result |
|---|---|
| Complete CLI build and normal install | Passed |
| Required host CTests | 125/126 passed; only `darlingserver_task_credential_tokens` failed |
| Fortified resolver and ownership-input host fixtures | Both passed |
| Unchanged sudo recipe | 8/8 passed |
| Ordinary guest Mach IPC | 4/4 passed |
| Core groups, normal lane | 22 checks, 0 failures |
| Core groups, setuid lane | 2 checks, 2 failures; required EUID zero absent |
| Core groups, setgid lane | 22 checks, 1 failure; required EGID zero absent |
| Core groups, combined set-ID lane | 2 checks, 2 failures; required root identity absent |
| File identity and directory descriptors | 98 checks, 2 failures |
| Privilege lanes, normal/setuid/setgid/both | 6/7/9/14 failed assertions out of 57 each |
| Both prefix shutdowns and survivor checks | Passed |
| Direct upstream sudo | Rejected configuration/executable ownership |
| Real authentication, policy success and authorized command execution | Not reached |

### Ownership-input repair confirmed in the guest

The unchanged file suite improved from 98 checks/5 failures in `34379800` to
98 checks/2 failures. All three previously failed input assertions now pass:
unchanged-ID sentinels do not hide an invalid descriptor or missing pathname,
and relative ownership calls validate their directory descriptor. All 24 added
`openat`/`fstatat` directory-descriptor assertions still pass.

The two remaining ownership assertions fail unchanged: giving an object to
another UID through a descriptor or another pathname returns success instead
of `EPERM`. Reported metadata stays unchanged. This confirms the exercised
input-error fixes, not ownership mutation, persistent ownership authority or
privileged access. The new host fixture and repaired fortified resolver fixture
both passed in the full source build. No new unexpected runtime failure, abort,
timeout or surviving-process failure appeared in the independently reviewed log.

### Group coverage and native boundary

Verbose group output now records an initial core group count of zero and a
maximum of 16 in both the normal and setgid lanes. Those lanes exercised count
queries, negative-capacity rejection, denied identical/empty/replacement SETs,
unchanged state after denial, failed exec, and sequential fork/exec preservation
of the empty list. They did not exercise nonempty-output `EFAULT` or positive
short-buffer cases. Both root lanes stopped at failed identity prerequisites,
so no root mutation, changed-list inheritance, privileged copy fault or native
isolation under guest root was exercised. The setgid lane's actual EGID remained
1001; its denial messages do not qualify an effective-GID-zero case.

The visible native helpers retained all six native IDs at 1001 and this runner's
supplementary multiset `4,100,112,999,1001`, compared with the list captured before
guest startup. The previous runner's `111` entry below is separate historical
evidence. Every privilege lane retained the native ID state and received
`EACCES` for the unrelated native-host private file, for the ordinary guest
identity actually reached. The distinct directory-membership getter selected
by unchanged sudo remains outside this core-list fixture.

### Retained activation and replacement failures

Complete failed-CTest output now exposes the token fixture's three CI failures:
the initial guest security-token IDs, security-token effective IDs after its
direct internal legacy-helper update, and audit-token real IDs after that
update. Its audit-token effective-ID assertion passes. These are actual results
from this CI run; the older clipped log below remains described separately.
The [token policy audit][token-activation-audit] explains the conflicting
preparation expectations and trusted kernel/guest initialization prerequisite.
That documentation-only branch is separate from the tested server revision.

All privilege lanes still start with real/effective UID/GID
`1001:1001/1001:1001`. Set-ID effective identities remain absent, and the
ordinary lane's ownership/taint failures remain unchanged. The host verified
sudo as `0:0:4755` and sudoers as `0:0:0440`; guest stat still reported
`1001:1001`. Direct unchanged sudo rejected `sudo.conf` and executable ownership.
Every shim-dependent diagnostic failed at the prohibited `setuid(0)` request,
including the labeled policy and command cases. No authentication or command
success is inferred from those labels. Both fresh prefixes shut down cleanly.

The exact tested main integration head remains `95b284c7`; this results update
is published on a separate documentation branch so it does not trigger another
build or change the tested source. The protected
`fix/sudo-command-listing-path-iteration` branch remains at
`e90c7efd507719a14f83a31f6870991bb04a01ad`.

## Completed reviewed cohort

[Run 46746692399][reviewed-run], job `142998290428`, tested root
`3437980009123b99932f01dc2b3509cecc3f6ddf`, tree
`fe2729645113b9f888ec6238293f5c98157dd7e8`, with server
`f49bb60910dc7661624235d4ab63b33e69efdc7d` and XNU
`bc58cffb9997de77076583f8a00b94192ca0ac16`. It includes the reviewed groups,
shellspawn identity order, request-size validation, resolver validation,
unchanged file/privilege expectations, public guest group matrix, and required
pending token-activation fixture described below.

This run completed on December 1, 2026, at approximately 3:00 PM MST
(22:00 UTC), without cancellation. The standard `ubuntu-26.04` hosted runner
completed the full CLI source build and normal install. The combined build
step remained red because two required host tests failed; it still proceeded
to the independent guest and unchanged-sudo stages.

| Gate | Observed result |
|---|---|
| Complete CLI build and normal install | Passed |
| Required host CTests | 123/125 passed; token fixture and resolver fixture failed |
| Unchanged sudo recipe | 8/8 passed |
| Ordinary guest Mach IPC | 4/4 passed |
| Core groups, normal lane | CTest passed; successful-case detail was not printed |
| Core groups, setuid lane | 2 checks, 2 failures; required EUID zero absent |
| Core groups, setgid lane | 22 checks, 1 failure; required EGID zero absent |
| Core groups, combined set-ID lane | 2 checks, 2 failures; required root identity absent |
| File identity and directory descriptors | 98 checks, 5 failures; all 24 new descriptor assertions passed |
| Privilege lanes, normal/setuid/setgid/both | 6/7/9/14 failed assertions out of 57 each |
| Both prefix shutdowns and survivor checks | Passed |
| Direct upstream sudo | Rejected configuration/executable ownership |
| Authentication and authorized command execution | Not reached |

All privilege lanes now began with real/effective UID/GID `1001:1001/1001:1001`.
That directly confirms the shellspawn ordering repair. The ordinary lane's six
remaining failures were two stable-ownership expectations and four taint
expectations. A set-ID lane's passing taint boolean does not prove an executable
transition: the expected effective IDs were absent, and inherited startup taint
can satisfy that boolean. Failed saved-root-ID restoration after missing root
execution is retained, but does not independently diagnose saved-ID semantics.

The four ordinary taint failures are repeated observations of the same missing
clean-exec reset: the fixture expects zero initially, after failed exec, and
after rejected unrelated UID and GID changes. The latter checks compare against
that expected zero rather than a separately captured before/after value; they
do not establish that those failed operations changed taint. The existing
[taint design][taint-design] deliberately retains a known flag when the exec
path cannot prove a qualifying clean image transition. Startup's successful UID
change already set that flag before the shellspawn ordering repair. The repair
does not introduce this exec gap. A general exec transition with trusted image
provenance is still required; clearing the flag in shellspawn or inferring a
clean execution solely from equal IDs would not resolve that prerequisite.

The setgid group lane continued ordinary-user checks after recording its failed
identity prerequisite. It visibly preserved an empty core group list through
rejected SET operations and sequential fork/exec. It did not exercise the
nonempty-output fault, positive short-buffer, or effective-GID-zero cases.
The normal lane's exact count and conditional coverage are unavailable from
this run's suppressed successful-test output. Neither root lane executed group
mutations. No changed-list inheritance or native-boundary result under guest
root is inferred.

The visible native group helper retained all six native IDs at 1001 and the
native supplementary multiset `4,100,111,999,1001`. Each privilege lane retained
native IDs and denied access to the unrelated native-host private file, for the
guest identities actually reached. The distinct directory-membership getter
selected by unchanged sudo remains outside this core-group fixture.

The unexpected `xnu_vchroot_paths` host failure aborted during fixture setup
with a fortified-buffer diagnostic. It was reproduced with fortification
enabled: the existing fixture passed a 512-byte buffer to `realpath`, whose
fortified host interface requires sufficient `PATH_MAX` storage. It occurred
before resolver assertions, and is not converted into a passing resolver gate.
The guest descriptor results above remain their own observed evidence.

[The separate fixture repair][vchroot-fortify] uses allocating `realpath`, checks
the result against the existing fixture capacity, copies only a fitting path,
and frees it. It changes no production resolver behavior. The original fortified
fixture aborted with exit status 134; the repair passed all 52 descriptor
assertions and completed all 1,105 comparisons under fortification level 3 and
ASan/UBSan, including an independent repeat. The three existing symlink-depth
allowances remain unchanged. An oversized resolved fixture root is rejected
with exit status 2. The same production CTest registration passed under
CMake/CTest 3.13.2 with fortification enabled.

Project dependency installation took about 22 minutes, while the actual source
compilation took about 15 minutes. The separately published ownership-input
and log follow-ups below were not part of this completed candidate.

## Completed credential cohort

[Run 46731643595][credential-run], job `142944326988`, tested root
`5548ff6abd0c19352093ea0f21526efcb23f6087` with server
`ee0159316c3485c9125434e0ebe620c3c44398dc`, XNU
`f2d607ed426c6343187f21f05b7f2943ec5dcf4b`, Libc
`9f761b94f48513692bb0dd7c30b948ceb7bd6843`, and libutil
`1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955`.

| Gate | Result |
|---|---|
| Full CLI source build and normal install | Passed |
| Configured host CTests | 119/119 passed |
| Unchanged sudo build, staging and signing | 7/7 recipe CTests passed |
| Ordinary Mach IPC | 4/4 guest CTests passed |
| Ordinary file identity | 74 checks, 5 failed assertions |
| Ordinary privilege fixture | 57 checks, 24 failed assertions |
| Set-user-ID fixture | 57 checks, 25 failed assertions |
| Set-group-ID fixture | 57 checks, 13 failed assertions |
| Combined set-ID fixture | 57 checks, 18 failed assertions |
| Both prefix shutdowns and survivor checks | Passed |
| Direct upstream sudo | Rejected configuration/executable ownership |
| Shim-dependent diagnostics | Failed at the shim's unprivileged `setuid(0)` request |
| Real PAM authentication and authorized command execution | Not reached |

The unchanged sudo source is still version 1.9.17p2, pinned commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The run uses the complete matching
SDK/runtime and retains all nonzero results. Failed assertion counts include
cascades and must not be interpreted as independent defect totals.

### Startup regression and its separate repair

Every privilege lane began with real/effective UID `1001:1001` but GID `0:0`.
The existing shellspawn handler dropped UID before setting GID and ignored
both results. Enforcing the credential API made the later arbitrary GID change
fail. [The separate shellspawn repair][shellspawn] sets GID first, then UID,
and prevents command launch if either change or identity-message validation
fails. Its seven host regression cases exercise the production handler.

The group-only integration candidate `246b02f7f32aba279fba2329bf8506eeaab03140`
does not include that repair. Its parent is `5548ff6a` and its only changes are
the two component gitlinks. This distinction matters when interpreting its
guest GID and taint failures.

### Completed group-only comparison

[Run 46741342659][group-only-run], job `142979045701`, completed at root
`246b02f7f32aba279fba2329bf8506eeaab03140` with server `7ee07f4` and XNU
`19acbaf3`. Full source build/install, 120 configured host CTests, all 7 sudo
recipe tests, and all 4 ordinary IPC cases passed. File identity repeated
74 checks/5 failures; the privilege lanes repeated 24/25/13/18 failures out
of 57 checks each. Both prefix shutdowns and survivor checks passed. Direct
sudo again rejected ownership, and all shim-dependent diagnostics failed at
the prohibited UID change.

This is a completed comparison, not an interrupted run. It adds one configured
server group CTest, but lacks the full-build XNU group registration, repaired
shellspawn order, and new public group fixture. It therefore cannot qualify
the dedicated guest group matrix. Its failing assertions remain unchanged.

### Boundaries still enforced

Direct sudo reported `sudo.conf` as owned by UID 1001 and rejected the
executable's reported ownership/set-ID state. The host had verified the backing
sudo image as `0:0:4755`. Guest stat still derives apparent ownership from the
observer's identity; returning native owners was already rejected by the
fresh-prefix ownership tests.

The old shim's `setuid(0)` now returns `EPERM`. That is an enforced permission
boundary, not permission to restore an unchecked setter. It prevents the
bootstrap diagnostic from reaching its former later stages. No policy,
authentication, or privileged-command success is inferred from this run.

The five file-identity failures are retained exactly as described in the
[baseline integration report](INTEGRATION-2026-12-01.md): two unauthorized
ownership changes report success, and unchanged-ID requests do not validate
an invalid descriptor, a missing pathname, or an invalid relative directory
descriptor. General path resolution work does not supply the missing ownership
and access authority.

## Supplementary-group review and qualification

The published server group branch is `21e20d3e585504ff091b54b675ea6ccd85d73595`,
composed with the existing memory-transfer and identity-reader fixes at
`7ee07f4515847e41429dd9706d30cf61d84d6dae`. The matching XNU group branch is
`19acbaf3afb44a7e4e90723f2648e7de393e6338`.

Independent focused review and ASan/UBSan runs passed 41 server group checks,
14 original Process-credential checks, 31 legacy UID/GID checks, 23 taint-query
checks, 12 fork-snapshot checks, 47 XNU credential-adapter checks, and 25 XNU
group-adapter checks. CMake/CTest 3.13.2 discovered and passed the five focused
server fixtures and both XNU adapter fixtures. LeakSanitizer was disabled in
the restricted executor; these results do not establish leak-freedom.

The full XNU build registered only the original credential adapter mode.
[A separate registration fix][xnu-registration] adds the existing group mode
to that same full-build CTest block. No adapter runtime behavior changes there.

[The recovered guest suite][guest-groups] exercises core process-list group
APIs, permission denial, copy faults, clearing/restoration, fork/exec inheritance,
and unchanged native credentials in ordinary and three set-ID lanes. Missing
root execution remains a failed prerequisite. The suite does not use the shim.
The documented unlimited directory-membership API selected by sudo remains a
different contract; its behavior is not silently replaced with the core getter.

[The result-runner repair][runner-results] preserves a failure if status-file
reading or cleanup fails after a success marker. Eight wrapper controls pass
with CMake/CTest 3.13, including failure-after-marker cases. They start no guest.

## Request validation is a separate component fix

[The server request-body repair][request-validation] checks generated fixed
message sizes before registration, descriptor extraction, or thread-state
mutation. It preserves the existing legacy sigprocess envelope and leaves S2C
reply shape validation with its consumer. It does not activate fork reservation
or certify process-registration authority.

Against unchanged group integration `7ee07f4`, its new fixture reported twelve
side-effect assertion failures and then an ASan heap-buffer-overflow while
reading a header-only checkin. The abort prevented the remaining baseline cases
from running. With the fix, 136 new assertions and all seven existing dispatch
fixtures passed. The composed group/dispatch candidate passed 13/13 focused
CMake/CTest 3.13.2 fixtures with ASan/UBSan and halt-on-UB enabled.

Two local test-invocation mistakes are retained in the working evidence: an
unsupported CMake 3.13 multi-target command left five tests Not Run, and a CTest
invocation from a source directory found no tests. Corrected invocations built
and ran the configured suites; neither earlier attempt is counted as a pass.

## Pending token activation

The existing token-activation fixture was still opt-in and absent from the
119/120 configured test totals above. Running it on the reviewed server
composition produced three failures: the initial security-token GID, legacy
security-token effective IDs, and legacy audit-token real IDs. Its effective-ID
audit assertion passed. The reviewed integration configuration explicitly enabled
`DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION`; its original assertions are intact,
and these failures are not inverted, skipped, or counted as a pass. The CI run
reported that fixture as failed, but the original 180-line failure tail clipped
its early assertion text. The three assertions above are the separately recorded
local result, not an invented per-assertion CI result. [The logging repair][host-test-logs]
prints complete failing CTest output for both host and recipe suites; controls
retained exit status 8 while restoring an early failure followed by 250 lines.
The typed credential and current-token-reader fixtures remain independent
evidence.

[A separate source audit][token-activation-audit] of this composition found no
production call to the internal
`dtape_task_uidgid` writer; only its definition and host-fixture uses remain.
Guest legacy RPC writes still return `EOPNOTSUPP`, and the accepted read-only
query uses checked Process credentials. The older internal-reader list in
`tests/legacy-uidgid.md` predates that migration. The pending fixture invokes
the helper directly, so its failure does not show that guest legacy writes
have reopened.

The activation fixture's coherent-token expectations also conflict with two
preparation-era expectations in the existing credential fixture: preservation
of stale legacy token fields and a stale-root-token reader setup. One consistent
helper policy cannot satisfy both phases unchanged. A reviewed activation must
explicitly migrate those obsolete preparation expectations while preserving the
historical failure evidence and the original activation requirements. It must
retain the true kernel's distinguished token and distinguish kernel from guest
construction at a trusted boundary: a parentless first guest is not the kernel.
The current initializer applies kernel tokens to either parentless case.
Guest tokens must instead follow their authoritative credential snapshot, with
unrelated audit fields preserved. The now-unused writer's future contract and
the full guest creation/fork/exec token behavior remain coordinated work; no
test-specific branch or token constant change was introduced.

## Relative directory descriptors

[A separate XNU resolver fix][dirfd-validation] validates relative directory
descriptors through its existing native `fstat` abstraction before resolving
their procfs names. Closed/invalid descriptors retain `EBADF`; non-directories
produce `ENOTDIR`. Absolute paths still ignore that descriptor. This validates
an input, not filesystem authority: concurrent close/reuse and subsequent
pathname resolution are not claimed to form an atomic operation.

The existing real-resolver fixture gained 52 explicit contract assertions.
Before the fix, 28 failed; after it, all passed with ASan/UBSan alongside 1,105
existing path comparisons. Three preexisting symlink-depth differences remain
reported unchanged. The combined XNU full-build registration block passed all
three CTests with the matching server declarations. The actual changed
production resolver, with test mode disabled, also compiled to a Mach-O x86_64
object. This was not a linked or executed guest test.

[The public guest fixture extension][guest-dirfd] adds 24 direct `openat` and
`fstatat` assertions to the unchanged 74-check file-identity suite. It compiles
with the source SDK. Native ASan/UBSan controls retain two unmapped-UID failures
in both the original 74-check and expanded 98-check fixture; those runs both
exit 1, and they do not qualify the guest fix. The completed reviewed guest run
passed all 24 added assertions through the guest errno conversion and resolver
while retaining the five prior guest ownership failures.

The reviewed server composition is `f49bb60910dc7661624235d4ab63b33e69efdc7d`,
tree `b4bbaa6d4c359be88719fa351c6c654c05f6a905`. The reviewed XNU composition is
`bc58cffb9997de77076583f8a00b94192ca0ac16`, tree
`c5fe9b227abd88c336187b76d97f734d58fc5a7e`. Their component branches remain
separate. The ownership stubs and their five failed assertions remain intact.

## Separately reviewed ownership-input follow-up

[The input-validation component][ownership-inputs] is published independently
at XNU `fc16296851a5f996594903721659131ab476719c`, tree
`905d50cf8aeeba5918b6b02cf0303f9f80106005`. It follows the reviewed group/resolver
composition. It validates ownership-call descriptors and paths through the
existing explicit stat64 helpers, preserves final-symlink no-follow behavior,
and rejects empty paths and unsupported flag bits. It neither enables native
ownership mutation nor supplies guest ownership or access authority.

The same new real-path host fixture failed 21 of 35 assertions against the
unchanged stubs and passed all 35 with the repair under ASan/UBSan, including
an independent repeat. CMake/CTest 3.13.2 discovered and passed the standalone
fixture and extracted production registration. All three changed adapters
compiled without diagnostics to Mach-O x86_64 objects. Review corrected the
stat payload type before publication and explicitly limited the native fixture
to Linux x86_64. The [component report][ownership-input-report] preserves the
initial fixture-build, missing-define and mistaken-CTest attempts as failures.

Those focused host results do not qualify guest execution. The later `95b284c7`
run above confirms the three exercised input-error fixes in a fresh prefix,
with the original file-identity assertions unchanged. The two unauthorized
ownership-change successes still require the actual ownership/access model.
Read-only volumes, mode-bit clearing, timestamps, socket restrictions,
arbitrary bad-address pathname handling, and descriptor/object races remain
unqualified.

The reviewed XNU follow-up composition is
`625ede4977af783d58729b985982a60b9d32d786`, tree
`4c4ace9f93418f552e1227e8750851b0bf968491`, combining ownership-input commit
`fc162968` with fixture-only repair `af37aec1`. Its 35 ownership-input assertions
also passed with fortification level 3 and ASan/UBSan. This composition was
selected in the completed `95b284c7` run above; its passing input-error cases do
not constitute a replacement result.

[The separate group-log follow-up][group-log-detail] prints the initial group
count and retains verbose CTest output for successful lanes as well as failures.
It changes no assertion or exit handling. This exposes which list-dependent
getter checks actually ran, without artifact uploads. Independent review,
shell syntax checks and strict source-SDK object compilation passed.

## Recovered design checkpoints

The [fork-activation design][fork-design] remains inactive. Capturing a server
snapshot before native fork is insufficient unless mutations are excluded
through the actual fork boundary. Barrier lifetime, registration authority,
sender lifetime, concurrent fork completion, and other inherited state remain
gates. The request-size fix addresses one prerequisite only.

The [storage observation checkpoint][storage-observations] retains the failed
mounted tests and the added open-but-unlinked descriptor metadata assertions.
The distribution fuse-overlayfs binary tested there is distinct from the newer
source tree inspected during design. No production metadata format or broker
has been selected. Managed-object authority must bind a server credential
snapshot and pinned object to the operation while preserving native-host
restrictions.

### Paired-ID contract review

The existing server [paired-operation design][paired-design] remains the source
of truth for the reserved operations. The public POSIX.1-2017
[user-ID][posix-pair-user] and [group-ID][posix-pair-group] specifications give
a conditional saved-ID update rule; always preserving saved authority would
not implement that standard. The available Apple manuals do not specify those
saved-ID effects, and their permission descriptions do not establish the same
complete matrix. A standards-based experiment could state its policy explicitly,
but would not establish Darwin parity. The directly hosted Open Group pages
returned HTTP 403 during this review; the inspected reproductions identify
themselves as IEEE 1003.1-2017 / Issue 7, 2018 Edition, not Issue 8.

The pinned unchanged sudo [permission path][sudo-permissions] retains real UID
zero during its temporary user, runas, sudoers and timestamp states. When
restoring root, it first attempts effective UID zero if needed, then calls
`setuid(0)` before restoring the recorded pair. Therefore a saved-ID difference
alone does not establish that
this path cannot restore privilege. This is source-based reasoning, not runtime
qualification. No paired-ID implementation or undocumented saved-ID rule was
adopted in this review. A complete fix still needs the server transaction, XNU
adapter and selected Libc wrappers together; sequential single-ID setters cannot
substitute for an atomic pair operation.

The [full replacement gate](SERIES.md#replacement-acceptance-gate) still requires
reviewed paired-ID semantics, fork-time inheritance, trusted set-ID/exec,
persistent ownership with matching access enforcement, real PAM/account tests,
policy/session/PTY behavior, and fresh/existing-prefix packaging validation.
The native saved-ID observations remain unapproved for implementation.

[credential-run]: https://github.com/burdettadam/darling/actions/runs/46731643595/job/142944326988
[ownership-run]: https://github.com/burdettadam/darling/actions/runs/46757311624/job/143036282201
[reviewed-run]: https://github.com/burdettadam/darling/actions/runs/46746692399/job/142998290428
[group-only-run]: https://github.com/burdettadam/darling/actions/runs/46741342659/job/142979045701
[shellspawn]: https://github.com/burdettadam/darling/commit/121b1002c93f1e7ce842b34aff320b972b96d8b4
[xnu-registration]: https://github.com/burdettadam/darling-xnu/commit/54a66e46c095b257f97124dfd8257b4bab6a50e3
[guest-groups]: https://github.com/burdettadam/darling/commit/10a6069518173e7c1ba0c777c2172bedc3b3ddb5
[runner-results]: https://github.com/burdettadam/darling/commit/2c75f191b8cd6007e16b2d7afef6b442e7d4295a
[request-validation]: https://github.com/burdettadam/darlingserver/commit/1eac3c1f7bf3a336cb435d2a54cb348d370c4f2f
[dirfd-validation]: https://github.com/burdettadam/darling-xnu/commit/c34858871c97127874db13b28a53364d5f963f75
[guest-dirfd]: https://github.com/burdettadam/darling/commit/a400bae8aae150a6ecba24e6f8737f62472715bc
[fork-design]: https://github.com/burdettadam/darlingserver/blob/5d09c138fb3cea84988f7ffeeaa805a91142d354/tests/fork-activation-design.md
[storage-observations]: https://github.com/burdettadam/darling/blob/9cc434798822babfcac6079c33cd187b0b79b6ca/tools/upstream-sudo/storage-experiment/OBSERVATIONS.md
[paired-design]: https://github.com/burdettadam/darlingserver/blob/f49bb60910dc7661624235d4ab63b33e69efdc7d/tests/credential-operations.md#deliberately-incomplete-pair-operations
[taint-design]: https://github.com/burdettadam/darlingserver/blob/f49bb60910dc7661624235d4ab63b33e69efdc7d/tests/credential-taint.md
[token-activation-audit]: https://github.com/burdettadam/darlingserver/blob/48ab1ff6954d047f5ba44e7045a18444539da77f/tests/task-credentials.md#current-token-activation-contract
[posix-pair-user]: https://man7.org/linux/man-pages/man3/setreuid.3p.html
[posix-pair-group]: https://man7.org/linux/man-pages/man3/setregid.3p.html
[sudo-permissions]: https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/plugins/sudoers/set_perms.c
[ownership-inputs]: https://github.com/burdettadam/darling-xnu/commit/fc16296851a5f996594903721659131ab476719c
[ownership-input-report]: https://github.com/burdettadam/darling-xnu/blob/fc16296851a5f996594903721659131ab476719c/darling/tests/ownership-inputs/README.md
[group-log-detail]: https://github.com/burdettadam/darling/commit/ca130b4565846521d39913fead6b8a2b1f32b613
[host-test-logs]: https://github.com/burdettadam/darling/commit/303fae62a4e74e9642b6a6bf02c58f3fea6d8498
[vchroot-fortify]: https://github.com/burdettadam/darling-xnu/commit/af37aec15dbb18f6c9fdf94e466011d5b7a62328
