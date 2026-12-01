# Credential cohort qualification, December 1, 2026

**Replacement remains unqualified.** This report preserves the completed
credential-cohort result and the separately reviewed follow-up work. It does
not convert host fixtures, shim execution, or missing set-ID transitions into
replacement evidence. Development and CI remain on the public forks.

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
audit assertion passed. The next integration configuration explicitly enables
`DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION`; its original assertions are intact,
and these failures are not inverted, skipped, or counted as a pass. The typed
credential and current-token-reader fixtures remain independent evidence.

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
exit 1, and they do not qualify the guest fix. The matching guest run must test
the errno conversion and resolver while retaining the five prior guest
ownership failures.

The reviewed server composition is `f49bb60910dc7661624235d4ab63b33e69efdc7d`,
tree `b4bbaa6d4c359be88719fa351c6c654c05f6a905`. The reviewed XNU composition is
`bc58cffb9997de77076583f8a00b94192ca0ac16`, tree
`c5fe9b227abd88c336187b76d97f734d58fc5a7e`. Their component branches remain
separate. The ownership stubs and their five failed assertions remain intact.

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

The [full replacement gate](SERIES.md#replacement-acceptance-gate) still requires
reviewed paired-ID semantics, fork-time inheritance, trusted set-ID/exec,
persistent ownership with matching access enforcement, real PAM/account tests,
policy/session/PTY behavior, and fresh/existing-prefix packaging validation.
The native saved-ID observations remain unapproved for implementation.

[credential-run]: https://github.com/burdettadam/darling/actions/runs/46731643595/job/142944326988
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
