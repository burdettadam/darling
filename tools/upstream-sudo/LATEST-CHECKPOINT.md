# Latest sudo development checkpoint

8 December 2026. **Unchanged upstream sudo remains NOT_QUALIFIED.**
Resume from the live head of `work/sudo-protected-composefs-runtime`; load only
the detail needed for the current task. The [previous detailed checkpoint](CHECKPOINT-HISTORY-THROUGH-2026-12-05-PARALLEL.md)
and [earlier history](CHECKPOINT-HISTORY-THROUGH-2026-12-04.md) are preserved.

## Current milestone: counted read foundation and dormant file operations

| Component/profile | Exact published commit | State |
| --- | --- | --- |
| Server `work/sudo-file-io-foundation` | `77c975b8c1e412d17db07835888e8ccec5d2ad54` | Combined native component controls passed |
| XNU `work/sudo-public-file-open` | `76621b59879579216af99ec412a9e3035f8f28af` | Focused wrapper controls and host-layout correction passed; option defaults OFF |
| Root `test/sudo-file-io-linux73` | `d56f1771183a5c09f12b9b5eb026f3f9b5a81504` | [Run 48226987222](https://github.com/burdettadam/darling/actions/runs/48226987222), job 148041059730: native controls and full builds passed; actual Server execution failed |
| Root `work/sudo-file-io-reporting` | `25b23df405fbf7c55f964a67f4ffc8e376a916f5` | Reporting correction: 40 tests passed, one existing skip; saved failed-receipt replay passed |

- The existing Server worker joins counted delivery to the prepared sequential
  read transaction. Its controlled fixture checks full and short completion,
  shared position, zero-length requests, source EOF and failed delivery. This
  does not activate public read. [Implementation scope](FILE-IO-FOUNDATION-2026-12-08.md).
- Cwd-aware open and namespace-aware descriptor classification append two
  operations while retaining all 139 previous wire schemas. Capability 32768
  identifies the addition; complete and Legacy masks are 65535 and 57344.
- The XNU candidate covers bounded read-only open, both fstat layouts, flags,
  position and supported aliases. Explicit Native namespace callbacks retain
  ordinary native behavior. General Managed-to-Native and inherited descriptor
  handling remain unqualified. `DARLING_TEST_PUBLIC_FILE_OPEN` stays OFF in the
  runtime build; the established signed cwd/stat profile remains enabled.
- Combined local Server controls passed: generator 15, wire 462, no-CLOEXEC 7,
  dispatch 227, queue 24, registration 24, Process 446 and descriptions 342.
  Final XNU wrapper controls passed 17 default, 17 dyld and 39 candidate cases.
  The local adapter's 41 failures across 222 checks and recorded-stat's 34
  failures across 62 checks match their unchanged baselines exactly. Root
  component suites ran 152 tests: 151 passed and one existing skip. The focused
  CI-identity follow-up passed 39 of 40 with the same existing skip.
- The first hosted run passed the Server, descriptor-adapter, cwd and recorded
  stat checks, then stopped when the new host wrapper fixture's scalar typedefs
  conflicted with the current host headers. Its full log and metadata are
  retained; [compact failed receipt](local-evidence/file-io-foundation-2026-12-08/first-workflow-failure.json).
  XNU `76621b5` corrects four host-harness files using canonical Linux types;
  both include-order/layout controls and all 17/17/39 wrapper controls pass.
  Product source, existing assertions and runtime gates are unchanged.
  [Correction receipt](local-evidence/file-io-foundation-2026-12-08/host-layout-correction.json).
  In the corrected run, all hosted native controls, the full core build and the
  actual native fixture source build passed. The actual Server fixture then
  failed during memory-target setup before counted delivery; the signed guest
  case did not run. The positive delivery profile remains unqualified.
  [Preserved runtime failure](local-evidence/file-io-foundation-2026-12-08/second-workflow-failure.json).
- The independent retained-memory experiment completed separately. Its result
  does not qualify the failed actual-Server delivery path. The previous cwd
  success below remains a separate, earlier result.
- Root `25b23df` preserves the native failure in the host report before inspecting
  completion-only fields. Its focused seven-scenario regression, affected VM
  suite and replay of the saved failed run passed. The original receipts remain
  unchanged and the runtime result remains failed. Independent source review
  found no material issue. This reporting-only correction had no new hosted run;
  the strict positive completion requirements remain unchanged.
  [Correction receipt](local-evidence/file-io-foundation-2026-12-08/reporting-correction.json).
- Next: complete the runtime memory owner and demonstrate actual Server counted
  delivery. Then complete startup descriptor handling, connect public read, and
  verify required directory and execution behavior.
  See [file-data work](READ-DELIVERY-DESIGN-2026-12-08.md) and
  [managed exec](MANAGED-EXEC-NEXT-2026-12-08.md).
- Unchanged sudo was not rerun. Its complete acceptance ledger remains
  **9 passed / 10 failed / 5 not run**; the replacement remains NOT_QUALIFIED.
  The existing integration and upstream PR branches remain preserved.

### Remaining work before replacement

| Work area | Required result |
| --- | --- |
| Runtime delivery | Complete the memory-owner integration and pass actual Server full/short delivery and shared-position controls. |
| File I/O and descriptors | Complete startup streams, ordinary public file and directory operations, descriptor inheritance and required writable runtime state; verify actual guest consumers. |
| Managed execution | Complete ordinary guest execution and its image, cwd, descriptor and completion behavior through the existing lifecycle. |
| Unchanged sudo acceptance | Pass the existing end-to-end command, interaction, installation and lifecycle matrix from the intended ordinary guest entry path. |

These are substantial implementation and integration areas, not a count of
remaining commits. Passing a component fixture does not rescore the full sudo
ledger. The current evidence does not support a reliable percentage or delivery
date for replacement.

## Previous milestone: authenticated cwd and relative metadata

| Component/profile | Exact published commit | State |
| --- | --- | --- |
| Server `work/sudo-authenticated-cwd` | `4715771701a1733352579eafa8fbed6c3e106269` | Native checks and actual source build passed |
| XNU `work/sudo-authenticated-cwd` | `5ec1c6944fdec08aded8c55622ca8a06e988820e` | Default/dyld/managed controls and actual source build passed |
| Root `test/sudo-initial-macho-cwd-linux73` | `82d2551bf1bb1bab6f0853674f50f99340c22664` | [Run 48213779726](https://github.com/burdettadam/darling/actions/runs/48213779726), job 147996322063: success |

- The new cwd and relative stat/lstat profile reuses existing Process and Thread
  directory contexts. It adds two operations while retaining all 137 previous
  wire schemas. Capability 16384 identifies the new operations. Managed and
  Legacy capability masks are 32767 and 24576 respectively.
- `DARLING_TEST_CWD_DISPATCH` defaults OFF and excludes dyld. The signed caller
  covers public libc chdir/relative stat/lstat and both syscall layouts. Public
  getcwd, directory descriptors and general open/read remain separate work.
  [Component scope](AUTHENTICATED-CWD-2026-12-08.md).
- Local Server controls passed: generator 14, wire 462, no-CLOEXEC 7, dispatch
  218, queue 24, registration 24 and Process 436. XNU cwd default 7, dyld 7,
  managed 20 and native path controls 335 passed. Root component suites ran 35, 16 and
  38 tests respectively, with one existing skip in the VM suite.
- Hosted native checks, the full source-bound core build and the opt-in
  cwd/relative metadata guest profile passed in the corrected run. The first
  combined runtime run stopped at a source-manifest handoff before the cwd test.
  The failure is preserved in [its receipt](local-evidence/authenticated-cwd-2026-12-08/first-runtime-failure.json).
  Root `82d2551` propagates the optional profile through the handoff and both source
  inventories. Its focused suites ran 147 tests: 146 passed and one existing
  test was skipped. Independent review found no material issue. The corrected
  signed guest receipt records `cwd_path_stat=1`; all selected build and runtime
  stages completed. [Final functional receipt](local-evidence/authenticated-cwd-2026-12-08/corrected-workflow.json).
- The separate native data-delivery fixture also completed in the corrected
  combined run. Its bounded result is distinct from public read support.
  [Next file-data work](READ-DELIVERY-DESIGN-2026-12-08.md)
  and [next managed-exec work](MANAGED-EXEC-NEXT-2026-12-08.md) are documented.
- Unchanged sudo was not rerun; its acceptance ledger remains **9 passed / 10 failed
  / 5 not run**. This component run does not replace that ledger. Public runtime
  activation and the sudo switch remain unqualified.
- Preserve the existing integration and upstream PR branches. Continue on the
  user's forks; public notes describe functionality, scope and validation.

## Previous milestone: authenticated pathname stat dispatch

| Component/profile | Exact published commit | State |
| --- | --- | --- |
| Server `work/sudo-path-stat-dispatch` | `bfecf64e2ca28835b4eb42dd98c5d1c2a04c927c` | Native implementation controls and corrected full signed build passed |
| XNU `work/sudo-path-stat-dispatch` | `093f3472d3d014996546f008c1a2c5a218e7a4be` | Native controls and selected signed guest stat/lstat passed |
| Root `test/sudo-path-stat-dispatch-native` | `0dac15dffa4a2607be7de20ad75af28a9866dc7f` | [Run 48193771131](https://github.com/burdettadam/darling/actions/runs/48193771131), job 147928073124: success |
| Root `test/sudo-initial-macho-stat-dispatch-linux73` | `ed09a18670996e77ee57934cb3e6caee02bfbee0` | [Run 48195772265](https://github.com/burdettadam/darling/actions/runs/48195772265), job 147935034929: success |

- Recovered prior typed wire/native/signed profiles all completed successfully:
  runs 48092822841, 48093174581 and 48093376819. The corrected regular-path
  signed run 48092190381 also passed. Original failed evidence is retained.
- [Architecture and scope](PATH-STAT-DISPATCH.md): an appended combined RPC
  returns a positively authenticated Native/Managed route. Immutable Legacy
  startup must pass confinement and Process/Thread admission; selected
  Composefs metadata uses the retained context, credentials and publication
  recheck. Missing, stale, conflicting and refused selections remain terminal.
- Capability 8192 is negotiated through the existing status wire shape before
  the new call: Legacy advertises only 8192, selected Managed advertises 16383.
  All 136 prior wire schemas remain unchanged. Regular-only pathname stat again
  rejects nonregular kinds before checking missing reporting policy.
- Both public stat layouts capture the original pathname once. Native callbacks
  consume that snapshot and keep BSD errors; managed projection uses counted
  copyout. `DARLING_TEST_PATH_STAT_DISPATCH` defaults OFF, requires the isolated
  probe profile, and excludes dyld. Production public routing remains gated.
- Local Server suites passed: generator 13, wire 438, no-CLOEXEC 7, dispatch 199,
  queue 24, registration 24, Process 414 and descriptions 296. XNU native
  vchroot/error precedence passed 335; default/dyld wrapper controls passed.
  The local adapter had the same 41 failing memory controls as its baseline
  (188 versus 195 checks); local recorded-stat had 34/62 failing checks because
  self memory-copy syscalls return EPERM. These failures are preserved in
  [local evidence](local-evidence/path-stat-dispatch-2026-12-08/README.md).
  The complete GitHub native profile subsequently passed those runtime suites.
  Local CMake/Clang/bison/flex are unavailable; the corrected GitHub profile
  compiled the actual Server and source-bound core and passed signed guest
  execution. [Final signed receipt](local-evidence/path-stat-dispatch-2026-12-08/signed-workflow.json).
- The initial signed [run 48194183745](https://github.com/burdettadam/darling/actions/runs/48194183745)
  at root `0d40f265f60a5cce8397a5bf577be9414cde91a3` passed prerequisite
  controls but failed full build before guest execution: the CMake Process
  test target omitted four startup sources already linked by its shell runner.
  Server `bfecf64` adds those dependencies in two CMake lines only; XNU and
  runtime implementation files are unchanged. The failed build is preserved
  in [its receipt](local-evidence/path-stat-dispatch-2026-12-08/signed-first-failure.json).
  Root `ed09a18` pins that correction; run 48195772265 passed every stage,
  including actual selected native startup and initial Mach-O execution.
  No test was removed. This qualifies the isolated Managed public stat/lstat
  profile; production public routing remains OFF by default.
- Next: establish coherent authenticated cwd state before relative stat/lstat;
  native signed Legacy dispatch needs its own guest witness. Public open/read
  remains blocked on complete descriptor routing, target/image lifetime and
  irrevocable sequential delivery. No general activation or sudo replacement
  claim: the complete sudo ledger remains **9 passed / 10 failed / 5 not run**.

## Earlier profile index

This index and the dated entries below preserve historical profiles. Their
original pending labels do not override the current milestone state above.

| Component | Selected commit |
| --- | --- |
| Server | `de22a83a06fa0a8159acbbce9ce5a450889bd2ac` |
| XNU (Composefs integration) | `c8a8e2ba315c7420d62d1ca58a2e7f717c877de6` |
| Root (Composefs integration) | `36c47122b4a94293704b7c61cef22e33d96bd756` |
| XNU (Darwin stat projection) | `5547aa3289646cbb85f012eac0c7dd64f10bace4` |
| Root (Darwin stat projection) | `701264d0c13c987ca6df50d65d89ab38f22a3a5f` |
| XNU (private stat delivery) | `61c7b2a60d11dd5430e0da333dc0befebc78bf93` |
| Root (private stat delivery test) | `137356e8b67932643f75dfc18e8480ba6a03be7a` |
| XNU (qualified test-only Mach-O wide stat probe) | `88ea03905dee0eb81198a16c82c27bf8b213a17e` |
| Root (qualified test-only Mach-O wide stat profile) | `d11178244d36672cd393ee7f1d06dd0d5fb30a70` |
| XNU (qualified test-only Mach-O alias profile) | `5eb4f9a79084e545c6f240879ff6f91aee0d34fe` |
| Root (qualified test-only Mach-O alias profile) | `d7548aa305f7b0133c9902909c5664cec234e63c` |
| XNU (dormant fstat dispatch, native qualified) | `a560a54ccd47cefac983e14aa2cf9b9bced66472` |
| Root (fstat dispatch host profile) | `1543a42c67ce3570f74114270657e67bf9c64680` |
| XNU (pending managed guest fstat profile) | `b9cca598a0564d0490b8593e573d65595f3edeef` |
| Root (pending managed guest fstat profile) | `5ab16abc186f9bb6e464895509ecb54320d12ec9` |
| XNU (pending native pipe guest fstat profile) | `62f6dadcc279c6ef8af88f6ed702fb03349bfbeb` |
| Root (pending native pipe guest fstat profile) | `0c39e782b3de05e502a98e20ec7242db650346cc` |

- [Protected startup reporting selection](PROTECTED-STAT-SELECTION-2026-12-05.md):
  format 2 adds an explicit device, backing-observation policy, flags and
  generation; format 1 remains unassigned. The protected coordinator carries
  scalar policy to the immutable authority before first references.
  [Run 47610642111](https://github.com/burdettadam/darling/actions/runs/47610642111) passes 18 installer,
  59 parser, 25 model owner and 18 actual startup/legacy controls.
  [Run 47667281830](https://github.com/burdettadam/darling/actions/runs/47667281830)
  passes the positive protected format-2 Composefs/Server join, 15 startup
  lifecycle cases and 371 actual Server assertions. The explicit guest device
  is checked against current native mounts and protected by an nsfs reservation;
  see [namespace reservation](GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md).
  Public stat routing, future native mount-change collision prevention and
  multi-volume device allocation remain unqualified.
- [Authenticated regular-file stat RPC](READONLY-STAT-RPC-2026-12-05.md):
  private capability 1024 and scalar tuple, authenticated lease selection and
  publication recheck. [XNU run 47589847797](https://github.com/burdettadam/darling/actions/runs/47589847797)
  passes 253 controls at initial root `d5c86bbbb236861631851cf1414d223cbe7cb1a0`.
  Run 47667281830 adds the actual protected selected-image Server/provider
  join; the native ELF client receives the explicit tuple through the
  authenticated RPC. No Mach-O guest stat or public stat wrapper is executed.
  Initial Server run 47589847808 passes 945 native controls but fails four
  wire fixture expectations; correction run 47590169820 is blocked by an
  unchanged legacy acknowledgment warning in the extracted registration
  fixture. [Final wire run 47590304621](https://github.com/burdettadam/darling/actions/runs/47590304621)
  passes 13 generator tests and 625 checks. Follow-up changes are test-only;
  all failed receipts preserved. No actual selected guest/provider, startup
  reporting policy, public stat routing or production activation.
- [Explicit read-only stat policy](READONLY-STAT-POLICY-2026-12-05.md):
  [Server run 47588345453](https://github.com/burdettadam/darling/actions/runs/47588345453)
  passes 294 descriptions, 394 Process, 141 authority and retained regressions.
  [XNU run 47588345510](https://github.com/burdettadam/darling/actions/runs/47588345510)
  passes 39 memory, 172 adapter and 24 projection controls with the shared
  C metadata tuple. Explicit reporting policy is frozen before first reference;
  held-object statx preserves birth-time availability. No RPC, startup
  allocation/policy selection, complete public metadata or guest activation.
- [Read-only guest device identity](READONLY-GUEST-DEVICE-2026-12-05.md):
  [run 47582815916](https://github.com/burdettadam/darling/actions/runs/47582815916) passes 286 description,
  394 Process, 138 authority, 83 records, 2 account and 30 path-bound controls.
  One explicit pre-reference device assignment joins canonical file ordinals
  across native development path/descriptor/root status. Protected startup now
  validates the installer-authored device against current mountinfo and retains
  an exclusive nsfs lock for one protected authority per namespace. No automatic
  allocator, multi-volume support or future native mount-change exclusion exists.
  Public stat/volume routing and Mach-O guest qualification remain open.
- [Recorded stat projection](RECORDED-STAT-PROJECTION-2026-12-05.md):
  [run 47580915932](https://github.com/burdettadam/darling/actions/runs/47580915932) passes
  **24 projection, 39 memory and 172 adapter controls**.
  [Run 47668413698](https://github.com/burdettadam/darling/actions/runs/47668413698)
  passes 25 projection, 39 memory and 190 adapter checks. The wide layout now
  reports Darwin's documented zero birth time when the source marks it absent;
  it does not substitute ctime. No Mach-O guest ABI or public stat wrapper is
  qualified.
- [Private regular-stat delivery](READONLY-STAT-DELIVERY-2026-12-06.md):
  [run 47677146221](https://github.com/burdettadam/darling/actions/runs/47677146221)
  passes 39 memory, 190 adapter and 32 projection/delivery checks. The new
  dormant helper composes the existing authenticated metadata adapter, checked
  Darwin conversion and one counted guest copyout. The focused delivery test
  uses a controlled metadata source and real self-process memory copies. The
  qualified Composefs Server run remains bound to its older exact source.
  No public routing or actual Mach-O stat is qualified by this test.
- **Actual private Mach-O wide stat profile:** [run 47696899442](https://github.com/burdettadam/darling/actions/runs/47696899442),
  job 146231836619, completed successfully at the exact root and XNU test
  commits above. Source-built core, selected startup execution, authenticated
  regular-file stat and counted wide guest delivery were joined in the signed
  fixed-path fixture, including stable identity, missing birth time and
  inaccessible/partial output. The observer requires the exact stat line and
  refuses guest output for unsigned/tampered images. The earlier failed run
  47681238149 is retained. The completed receipt reports bounded initial
  Mach-O qualification, not general guest execution or production admission.
  This is a workflow/log-level verification, not independently rehashed
  source recovery. No test-only probe is adopted into the consolidated runtime.
- **Completed isolated guest alias profile:** root `d7548aa305f7b0133c9902909c5664cec234e63c`,
  XNU `5eb4f9a79084e545c6f240879ff6f91aee0d34fe`, branch
  `test/sudo-initial-macho-stat-alias-linux73` on both forks. The test-only
  probe compares legacy/wide guest stat fields on one lease across actual
  alias retention and original descriptor closure. The observer requires both
  new exact success fields; earlier signing and guard-page checks remain.
  [Run 47762854140](https://github.com/burdettadam/darling/actions/runs/47762854140)
  completed successfully, job 146441179927. The exact source-built core,
  native startup/initial execution and evidence steps passed. The required
  retained-alias legacy/wide stat observer profile is bounded to the test-only
  signed fixture; no public syscall routing or general guest qualification.
  Workflow/log-level verification only; the full evidence archive was not
  independently reconstructed or rehashed.
- **Dormant descriptor stat dispatch:** XNU branch
  `work/sudo-fstat-descriptor-dispatch`, root `test/sudo-fstat-dispatch-native`,
  exact commits above. Typed legacy/wide helpers capture/classify once, use
  the retained operand for managed projection/copyout or the retained native
  fd for an explicit callback, release on every acquired path, and never
  fall back after failure. Missing native handling fails closed. Existing
  public wrappers remain unchanged. [Run 47822428967](https://github.com/burdettadam/darling/actions/runs/47822428967),
  job 146640087848, passed **39 memory, 190 adapter, 41 stat checks**, zero
  failures; 9 new dispatch controls use controlled capture/native callbacks.
  Actual Mach-O dispatch and a real native callback are not yet qualified.
  No public activation. Preserve the exact earlier isolated VM profiles.
- **Pending managed Mach-O fstat dispatch candidate:** root `5ab16abc186f9bb6e464895509ecb54320d12ec9`, XNU `b9cca598a0564d0490b8593e573d65595f3edeef`, branch `test/sudo-initial-macho-fstat-dispatch-linux73` on both forks. The XNU merge preserves the native-qualified dispatcher and host controls and joins the signed alias profile. The fixed-path probe now uses the typed dispatcher for legacy/wide managed delivery, rejects invalid fd capture, retains alias lifetime and uses the existing guard-page checks. No native callback is supplied. The observer requires exact `dispatch=1 invalid_fd=1` plus all prior success fields. [Run 47824691076](https://github.com/burdettadam/darling/actions/runs/47824691076) was in progress when recorded; no guest result claimed. Both branch heads and commit parents/trees read back. Preserve earlier profiles; do not promote or enable public routing before completed evidence. Real native callback, older peers and general guest routing remain open.
- **Pending native Mach-O pipe fstat candidate:** root `0c39e782b3de05e502a98e20ec7242db650346cc`, XNU `62f6dadcc279c6ef8af88f6ed702fb03349bfbeb`, branch `test/sudo-initial-macho-native-fstat-linux73` on both forks. The separate signed profile builds on the pending managed candidate and invokes actual server-created pipe provenance and real native fstat callbacks restricted to the test FIFO type. Compare legacy/wide and reader/writer identity across original read-fd closure; require counted copyout failure, absent callback refusal and unregistered FIFO refusal. [Run 47827795201](https://github.com/burdettadam/darling/actions/runs/47827795201) in progress at publication; managed run 47824691076 also in progress, initial contract checks passed. No local compile or guest runtime result yet. Existing native converters are reused; generic native errno mapping remains unqualified. BPF's userspace per-fd table is not preserved by raw capture; require a race-safe BPF alias lifetime solution before generic native callback/public integration. Older peers and startup selection remain gated. No public changes or runtime promotion.
- [Parallel read-only prerequisites](PARALLEL-READONLY-PREREQUISITES-2026-12-05.md):
  root `0aa1c0df0068d47518d33ea496fd1e8c59604c2a`;
  [Server run 47580386272](https://github.com/burdettadam/darling/actions/runs/47580386272)
  passes 132 authority, 282 description, 394 Process, 83 records, 2 account,
  30 path-bound controls. Read-only ordinals are meaningful only within the exact
  canonical key set/volume/generation; mutable records publish none.
  [XNU run 47580388418](https://github.com/burdettadam/darling/actions/runs/47580388418)
  passes 39 memory and 172 adapter controls. Bounded positional vectors preserve
  the cursor, capture input before source RPC and stop on actual short/error copy.
- [Backing stat observations](BACKING-STAT-OBSERVATIONS-2026-12-05.md):
  native timestamps and blocks retained separately from guest metadata.
- [Managed open](MANAGED-OPEN-ADMISSION-2026-12-05.md) and
  [guest pathname](GUEST-PATHNAME-2026-12-05.md): dormant read-only CLOEXEC
  admission, optional NOFOLLOW, counted pathname acquisition and existing
  guest-limit query. Hosted results use controlled RPC/limit fixtures.
- [Sequential read accounting](SEQUENTIAL-READ-ACCOUNTING-2026-12-05.md):
  source bytes and accepted cursor progress separated under the description
  lock. 282 description and 394 Process controls passed at their pinned source.
  Still no actual sequential guest-memory delivery.

## Earlier composed evidence

- [Initial Mach-O run 47501638776](https://github.com/burdettadam/darling/actions/runs/47501638776)
  at root `1b4c9af3c257840072ab0eaf3c92b25ddd612860`: signed initial launch,
  shared memory and negative signing cases passed; evidence recovered without
  rerunning. See [profile](initial-macho/README.md) and
  [receipt](initial-macho/local-evidence/native-attempt-5/verification.json).
  Source closure checked; full core dependencies not independently rehashed and
  executables not reproduced.
- [Native descriptor run 47493625695](https://github.com/burdettadam/darling/actions/runs/47493625695):
  380 assertions, 44 positive transport observations at its original source.
- Broader guest acceptance ledger remains **9 passed / 10 failed / 5 not run**.
  Later narrow native checks do not replace it.

## 7 December follow-up: completed isolated dispatch runs

Both pending workflow runs completed successfully at the exact pinned sources:
managed run 47824691076 (job 146647837677) and native pipe run 47827795201
(job 146658493075). Source materialization, contract checks, source-bound
core build, selected native startup/initial Mach-O execution and evidence
steps all passed. This is workflow/step-level readback; full logs and
archives were not reloaded or independently rehashed. Public stat routing,
BPF aliases, generic native errno conversion and runtime promotion remain
unqualified. Preserve the exact isolated candidates.

## Isolated BPF stat capture candidate (7 December)

- Root and XNU branch `test/sudo-initial-macho-bpf-stat-capture-linux73`;
  root `4bb21ce1147fe319f49a8a76a335a76d8172d402`, XNU
  `d57c067061ad9b6f33bdda7db1520152ed01a6b8`. Both parent/tree/head
  readbacks and root XNU gitlink verified. [Run 47846768304](https://github.com/burdettadam/darling/actions/runs/47846768304) in progress.
- The dormant helper captures a CLOEXEC duplicate under the existing BPF
  table lock, uses Linux SO_DOMAIN and SO_COOKIE to match immutable
  registered socket identity rather than the original numeric fd, snapshots
  mode/rdev and refuses an unidentified packet socket. An already acquired
  snapshot survives registry retirement; a fresh capture after retirement
  fails closed. Public stat and descriptor hooks remain unchanged.
- The signed test-only probe uses synthetic metadata on local sockets because
  the selected native guest fixture has no capabilities. It exercises stale
  numeric-slot replacement, retained cookie/metadata after original close,
  ordinary socket and invalid-fd behavior, and fresh capture refusal. Exact
  observer requires `bpf_cookie_capture=1` in addition to all prior checks.
  No permission changes. This is a candidate, not real BPF qualification:
  no local build, no concurrent stress result, no actual AF_PACKET guest,
  no generic callback integration, no registry-wide dup/close lifetime fix.
  Validate the isolated workflow, then address actual BPF qualification and
  dispatch composition before public routing. Preserve older test branches.

## Independent retained-stat operand adoption candidate (7 December)

- XNU `work/sudo-classify-retained-stat-operand` at
  `19579aafc7d742cd73ef097405e97f6f208450ca`; root
  `test/sudo-classify-retained-stat-native` at
  `a7a5af82711a5b9d7b2fb03e87b213ac11e2c22a`.
  Both exact branch heads, parent commits and trees read back.
  [Run 47847886457](https://github.com/burdettadam/darling/actions/runs/47847886457)
  is in progress. Based on the completed native pipe profile, independent
  of the still-running BPF capture candidate.
- Private `darling_readonly_adopt_retained` consumes an already owned
  CLOEXEC capture into the existing authenticated classifier, without a
  second duplicate. Refuses flagless captures, older peers and failed
  classification, with terminal errors and exactly one cleanup. Invalid
  transfer arguments preserve caller ownership. Original acquire path
  shares the classifier. No public routing or native fallback.
- Focused native controls exercise exact fd transfer, descriptor replacement
  during negotiation, occupied operand rejection, release, older peer,
  flagless capture, classification failure and absent input. Native
  runner preserves the memory, adapter and projection regression suites.
  No local compilation or completed CI result claimed. Next: verify both
  pending candidates before composing snapshot capture and authenticated
  adoption into a private stat dispatcher; retain actual AF_PACKET and
  concurrency qualification gates. No public activation.


## 7 December follow-up: combined retained stat dispatch

- Earlier isolated BPF capture [run 47846768304](https://github.com/burdettadam/darling/actions/runs/47846768304), job 146724497332, and retained operand adoption [run 47847886457](https://github.com/burdettadam/darling/actions/runs/47847886457), job 146728433087, completed successfully at their pinned sources. Workflow/step readback only; the BPF fixture is synthetic socket metadata, not actual AF_PACKET qualification.
- XNU branch `work/sudo-captured-stat-dispatch` at `6f7cbbbbd5cd75a43cc61ef7f1c16d12400d7c0c` joins both candidates. The private legacy/wide dispatcher takes one cookie-aware CLOEXEC capture, adopts that exact alias into the authenticated classifier, and passes an immutable BPF snapshot to the explicit native callback. A BPF identity conflicting with the authenticated route fails closed; capture/adoption errors and absent callbacks are terminal. The test pipe callbacks explicitly refuse BPF. Public stat wrappers and routing remain unchanged. No separate descriptor-number BPF lookup is introduced.
- Native root branch `test/sudo-captured-stat-native`, root `a53aa0afc7f68e2836fa55c69c9c126fb6c3a129`, pins the composed XNU. [Run 47912226887](https://github.com/burdettadam/darling/actions/runs/47912226887), job 146952507977, completed successfully: actual memory, readonly adapter and projection/dispatch controls all passed. Controlled dispatch tests cover BPF snapshot propagation in both ABIs, conflicting authority, missing callback, authentication refusal and unrecognized packet capture. Native controls do not execute a real AF_PACKET guest.
- Isolated signed VM branch `test/sudo-initial-macho-captured-stat-linux73`, root `ccb6031a694eeca1e8e4323bed84ff798c4f7272`, same XNU. [Run 47912408307](https://github.com/burdettadam/darling/actions/runs/47912408307) in progress at publication. Retains previous managed/pipe dispatch and synthetic cookie probe observer; the synthetic probe is not joined to the real server classifier. Exact branch heads and root gitlink read back; no local full build or independently rehashed evidence.
- Next: inspect the VM result, then establish actual authenticated BPF classification/provenance, race-safe registry alias lifetime and native BPF projection using the retained snapshot, without relaxing existing authority or changing public routing. Preserve exact prior profiles and failed evidence. No upstream PR, paid infrastructure, caches, artifact uploads or production changes.



## 7 December follow-up: selected native stat projection

- XNU `work/sudo-native-stat-projection` at `757606975a3295df375f8fdca714cdaba1426f3c`, root `test/sudo-initial-macho-native-stat-projection-linux73` at `889ab39e85b4a6cef4b9d99b02bb4753f6304873`. The private native callback now uses one actual raw fstat on the retained fd, preserves Linux errors, reuses the existing native ABI converters and performs one counted copyout from zeroed storage. Only authenticated server-created FIFO and the captured BPF identity are selected. BPF metadata is applied after Linux-to-Darwin conversion because its rdev is already Darwin encoded. Unsupported native types, malformed snapshots and mismatched backing types fail closed. Existing public stat routing remains unchanged.
- The signed synthetic BPF probe now consumes the same retained socket alias into the actual Server classifier after original descriptor replacement and registry retirement, then checks both ABI projections, exact device number, reserved/missing fields and terminal failure paths. It requires `bpf_authenticated_projection=1` in addition to all earlier observer fields. The server classifier currently authenticates the captured descriptor and process/thread generation; non-FIFO descriptors are classified native, so this is not independent server attestation of BPF device identity or actual AF_PACKET qualification.
- [Run 47915227837](https://github.com/burdettadam/darling/actions/runs/47915227837) queued at publication; combined dispatcher [run 47912408307](https://github.com/burdettadam/darling/actions/runs/47912408307) still in progress. No local full compile or completed guest outcome asserted. Preserve both pinned profiles.
- Next: verify both VM outcomes and qualify BPF alias transactions across dup, dup2, fcntl duplication, close, and fork with actual concurrency controls. Current post-dup numeric bookkeeping may race retirement or slot reuse; avoid treating a successful private snapshot test as a registry-wide fix. Do not grant CAP_NET_RAW or relax authority; genuine AF_PACKET qualification requires an isolated test that preserves the permission boundary. Keep public routing disabled until these gates pass.



## 7 December follow-up: BPF alias transaction candidate

- [Combined dispatcher run 47912408307](https://github.com/burdettadam/darling/actions/runs/47912408307), job 146953129516, and [selected native projection run 47915227837](https://github.com/burdettadam/darling/actions/runs/47915227837), job 146963142880, both completed successfully. Workflow/job readback only; no full log/archive rehash. Synthetic local-socket authentication/projection is not actual AF_PACKET qualification.
- XNU `work/sudo-bpf-alias-transactions` at `7f29cd5f627f0809608a41b0d4e9f7f97da4771f`; root `test/sudo-initial-macho-bpf-alias-lifecycle-linux73` at `34bfa9f82ad4acfe00431bc5aac1249727f6b406`. Exact branch heads and root XNU gitlink read back. The isolated candidate pairs cooperating dup, dup2, F_DUPFD/F_DUPFD_CLOEXEC and public close with BPF registry transactions around the actual kernel mutation. Modern duplicate publication checks the actual destination socket cookie, replaces a target slot once and retains its reference. Full-table BPF replacement of an unrelated target refuses before mutation. Cookie-less legacy behavior and public stat routing remain unchanged; no upstream merge or production activation.
- The signed fixture checks real cooperating duplicate/close wrappers, invalid/self duplication, replacement and last-alias retirement; a pthread writer/reader stress probe runs 512 shared-target replacements and alias churn against 512 private captures, checking the exact retained cookie and corresponding guest device identity. Required observer adds `bpf_alias_lifecycle=1 bpf_alias_race=1`. [Run 47987689214](https://github.com/burdettadam/darling/actions/runs/47987689214) in progress; no local compile or runtime qualification yet. Keep prior VM profiles intact.
- Promotion blockers: the candidate uses a global registry lock around raw close/dup2 (potential blocking on ordinary backing objects), and signal reentrancy, nofile/other-hook lock ordering, raw internal bypasses, open publication and fork snapshot/reference recovery still need review or redesign. Fork is deliberately unchanged until the host-libc atfork lock ordering and child-state contract are established. Actual AF_PACKET and independent server BPF-device attestation remain unqualified. Do not enable public stat routing, change privilege policy, or promote the candidate on the basis of synthetic tests. Next: inspect the isolated workflow, address lock scope/reentrancy, then qualify fork and real device provenance separately.



## 7 December follow-up: isolate capture from blocking descriptor mutation

- XNU `work/sudo-bpf-capture-lock-scope` at `284e9f99ac92c8856ebb5ff2bd9049900d92f32d`, root `test/sudo-initial-macho-bpf-lock-scope-linux73` at `75096c27f62c834f04ea17d11153e18100d6dfb5`. Branch heads and gitlink read back. Split the previous global registry lock into a mutation gate (cooperating descriptor mutations, registration, numeric public lookup) and a short registry table lock (publication, retirement, private kernel-cookie capture). Lock order is gate then table; capture does not take the gate. The table is not held across raw close/dup2. Source and old target identities remain discoverable until publication, so the private capture matches the actual retained object even when a numeric slot still contains prior metadata. This is a contention reduction for private capture, not a complete lock-free mutation design.
- The signed fixture uses a real dup2 between distinct registered synthetic sockets and intentionally delays publication. A pre-started second thread must capture the new kernel cookie and corresponding device metadata before the gate is released; bounded observation, mandatory publication/cleanup, and join are retained. Required observer adds `bpf_capture_progress=1` to previous lifecycle/race controls. [Run 47988562855](https://github.com/burdettadam/darling/actions/runs/47988562855) in progress; earlier [run 47987689214](https://github.com/burdettadam/darling/actions/runs/47987689214) still building. No local compile or completed qualification asserted for either candidate.
- Fork/signal source review: `sys_fork` calls `psynch_inproc_prefork` (signal blocking and psynch lock) before host libc `native_fork`, restores signals in the child before the existing BPF lock reset, and resets only inherited BPF locks, not reference counts or mutable-state consistency. BPF ioctl also has a per-description-to-table lock path. Do not introduce a table-to-description lock inversion or hold an unreviewed BPF gate across host atfork handlers. A coherent fork boundary needs mutation quiescence, consistent child slot/cookie validation and alias-reference reconstruction, with transient private captures and per-description mutable state addressed separately. Avoid masking signals around arbitrarily blocking ordinary close/dup2 or silently returning synthetic errors in reentrant public syscalls. Existing fork behavior is unchanged apart from resetting the new gate alongside the old lock. Remaining gates: mutation-gate blocking and signal reentrancy, nofile/other-hook ordering, open publication, raw bypasses, fork and actual AF_PACKET. No public stat activation, capability changes or upstream PRs.



## 8 December follow-up: native fork inventory and private capture signal boundary

- Alias lifecycle [run 47987689214](https://github.com/burdettadam/darling/actions/runs/47987689214), job 147212039319, and capture lock scope [run 47988562855](https://github.com/burdettadam/darling/actions/runs/47988562855), job 147214918842, completed successfully. The signed synthetic socket lifecycle, concurrent alias/capture controls and in-flight capture progress are qualified at their pinned sources; this is not real AF_PACKET or public stat qualification.
- Fork inventory preflight XNU `work/sudo-bpf-fork-preflight` at `4c17e7fd64691b8596e23f227e53eff82996b9d2`, root `test/sudo-bpf-fork-registry-native` at `bd9e757deee47b90d79ea5b5cea550b6022b5bc0`. [Run 47989702099](https://github.com/burdettadam/darling/actions/runs/47989702099), job 147218696799, completed successfully. Bounded planner validates distinct numeric slots, observed kernel cookies, description identity and exact per-description alias references; transient references, stale descriptors, absent cookies and contradictory identity refuse without publishing output. Actual Linux child exercises inherited cookie and replacement controls. The new locked live preflight is dormant; actual Darling fork is unchanged.
- Signal/capture candidate XNU `work/sudo-bpf-capture-signal-guard` production source at `6e31b1bf0031c0f4f0d87788f9fa0a87ec210c11`, host runner correction at `1df8f799ff574fdbeb7486717b1950dc999991a1`. Shared short-section Linux mask helper extracts the existing psynch asynchronous signal policy, retaining synchronous fault delivery and exact original mask. Private BPF capture masks across the short registry lock only, restores after release on success and failure, and never masks arbitrary blocking close/dup2. Existing psynch behavior remains the same. The live alias fixture now invokes actual fork preflight with an extra reference (must refuse), then verifies coherent aliases after retirement; the guest mask probe checks success, invalid descriptor and unregistered selected-domain failure.
- Native root `test/sudo-bpf-capture-signal-native` at `0629563d195f1d1bfbb7e265ac2f89812d5adebe`. Initial [run 47999624940](https://github.com/burdettadam/darling/actions/runs/47999624940) failed only the new signal-mask harness compilation: GCC GNU mode predefines linux, conflicting with parameter names in the existing compatibility header. All previous native regressions and fork inventory passed. Corrected strict C11 fixture only; [run 47999831337](https://github.com/burdettadam/darling/actions/runs/47999831337) completed successfully at publication. Failed evidence preserved.
- Signed root `test/sudo-initial-macho-bpf-signal-preflight-linux73` at `b892bc50913157b9ea483591ba3c5701330d9b1f`, pins XNU production commit `6e31b1b` (subsequent correction affects native runner only). [Run 47999715733](https://github.com/burdettadam/darling/actions/runs/47999715733) in progress. Observer requires `bpf_fork_preflight=1 bpf_capture_signal_mask=1` alongside prior controls. No claim of completed signed qualification or local full compilation.
- Next: verify both new runs. Design a quiescent fork handoff without holding an unreviewed gate across libc atfork handlers; private capture deferral does not resolve signal interruption of other BPF mutation/table sections, public mutation gate contention, raw bypasses or open publication. Keep public stat/fork routing, privilege and production selection unchanged; retain exact failed and successful profiles.



## 8 December follow-up: return to the sudo critical path

- The earlier private BPF signal/preflight profile [run 47999715733](https://github.com/burdettadam/darling/actions/runs/47999715733) completed successfully. Preserve it and the other isolated BPF branches without making further BPF work a sudo prerequisite absent a demonstrated dependency. Actual AF_PACKET and general fork remain unqualified.
- Server `work/sudo-readonly-path-stat` at `d71bf8b3f0a833938b1f9c2b2667002ad5764d2c`, XNU `work/sudo-readonly-path-stat` at `aff1d54f730cfa5965e94e76c1edf4d8bf648c36`. The XNU candidate deliberately starts from the earlier qualified pre-BPF managed/native descriptor profile. New private capability 2048 (total mask 4095) appends a descriptor-free absolute regular-file pathname stat query. Reuse the effective-credential path resolver, recorded scalar projection and publication recheck. The query follows the final symlink and grants no data access, allocates no lease, changes no cursor, and does not fall back. Guest pathname acquisition is counted; both Darwin ABI layouts reuse existing projection/copyout. Old peers refuse the appended call before invocation.
- Root wire profile `e5ac2331a5bff642c7155963bfbf1c79733f0ac4`: [run 48086558892](https://github.com/burdettadam/darling/actions/runs/48086558892) passed the generated wire/schema/dispatch controls. Root native profile `d9486fdca3a489d73f5697c07be77c6b46963f9f`: [run 48087047591](https://github.com/burdettadam/darling/actions/runs/48087047591) passed the native adapter and projection controls. Historical wire schemas and prior component evidence are retained.
- Root signed profile `test/sudo-initial-macho-path-stat-linux73` at `2fbd66f50e223b8fbf5651956bb39173e1085546`: [run 48087311342](https://github.com/burdettadam/darling/actions/runs/48087311342) in progress at checkpoint. The selected Server fixture compares path and descriptor stat and requires mode-zero metadata to remain visible after effective credential drop denies read access. The signed guest probe requires path/descriptor identity, both layouts, path refusal and output-fault checks; observer requires `path_stat=1`. Do not infer successful guest execution until the run completes. No independent full log rehash or local full build.
- Next critical-path milestone: complete selected pathname classification/public stat routing and coherent read/open/ownership operations needed by sudo, with existing lifetime and no-fallback requirements. Do not route directory/symlink or other unsupported metadata as regular files, expose the inert lease as an unrestricted public descriptor, or activate an incomplete runtime. Prioritize the first unchanged sudo privilege-entry and policy-access witness over general peripheral compatibility, without weakening any acceptance or host-credential boundary. Last complete sudo ledger remains 9 passed / 10 failed / 5 not run (NOT_QUALIFIED).



## 8 December follow-up: typed pathname metadata on the sudo critical path

- Earlier regular-path signed [run 48087311342](https://github.com/burdettadam/darling/actions/runs/48087311342), job 147551197458, passed selected native controls but failed the source build before guest execution: the candidate accidentally changed the RPC generator from executable to non-executable. Server `work/sudo-readonly-path-stat` at `a859c44064bb04d9763c91b3ea5b658915eb5b2e` restores the original generator and fixture modes only. Root `test/sudo-initial-macho-path-stat-linux73` at `852af807cf0bf1c63c4690282c37fdf904360e9c` pins that correction; [run 48092190381](https://github.com/burdettadam/darling/actions/runs/48092190381) still in progress. Retain original failed evidence.
- Server `work/sudo-typed-path-stat` at `8bfdde42c3af01c09c3ddb1ea20f6f71f4f8726c` and XNU `work/sudo-typed-path-stat` at `df5a92c5997dcb1f53d28afdbeb50dfddffa9d50` implement an additive typed pathname stat RPC (capability 4096; total 8191). It supplies the recorded kind separately from mode permissions, resolves absolute paths with effective traversal credentials, accepts explicit final-component Follow or Retain, and shares the existing identity, policy-bound metadata and publication recheck. The old regular-path wire schema remains unchanged. Neither lookup grants file-read access or a descriptor. Both Darwin layouts use shared checked conversion and counted output. No public syscall routing or production selection changes. Review old regular-only refusal precedence on nonregular objects without a reporting policy before promotion; the common typed projection now runs before the regular-only wrapper rejects the kind.
- Root `test/sudo-typed-path-stat-wire` at `7d071c590826c3293797ed430f8cee9b1fbd7d78`, [run 48092822841](https://github.com/burdettadam/darling/actions/runs/48092822841), job 147570779661, passed generated wire and dispatch controls. Root `test/sudo-typed-path-stat-native` at `1b3bf0094d0a7400d2dc69cecb1e32804c2d7302`, [run 48093174581](https://github.com/burdettadam/darling/actions/runs/48093174581), job 147572066864, passed native adapter and stat layout controls.
- Root `test/sudo-initial-macho-typed-path-stat-linux73` at `7c1f89518cb243c6e1fae1af35cacd27108c3cc7`, [run 48093376819](https://github.com/burdettadam/darling/actions/runs/48093376819) in progress. Pins both typed candidates. Selected Server controls check directory and symlink identity against the regular target; signed Mach-O test checks both layouts, literal/followed symlink distinction, same guest-device domain and output faults. Observer requires `typed_path_stat=1` in addition to previous fields. No full local build or independent evidence rehash; completed guest result not yet claimed.
- Next: verify both signed profiles; review the regular-only error precedence, then design/qualify an explicit selected namespace dispatch boundary for public stat/lstat and coherent open/read/ownership operations. Relative anchors, directory descriptors, read completion/cancellation, production admission, mutable ownership and exec/set-ID remain unqualified. Preserve isolated BPF work and prioritize actual unchanged sudo privilege-entry and policy access. Full guest ledger remains 9 passed / 10 failed / 5 not run, NOT_QUALIFIED.


## Next gates

1. Complete one coherent guest metadata/path/descriptor policy: device and
   inode domain shared by stat/statfs/getattrlist, guest timestamp/birth-time,
   allocation, flags/generation and explicit missing-field handling. The
   protected selected-image regular-file stat RPC is native-qualified and the
   XNU legacy/wide converter and private full-object guest copyout have focused
   host coverage. The actual selected Mach-O guest provider has passed the
   bounded private wide stat profile. The retained-alias/legacy profile has passed. Dormant typed fstat
   dispatch has passed native controls. Both isolated dispatcher/actual Mach-O and native pipe fixture workflows
   have passed at their pinned source. Extend real native handling (including BPF
   descriptor aliases, older peers and startup selection) before public stat
   wrappers, relative/directory/device routing, and consistent
   statfs/getattrlist identity. Public syscall activation remains gated. Preserve the current
   one-authority-per-namespace and future-mount collision limits until a
   multi-volume mount-manager policy is implemented. Do not treat backing
   observations or record ordinals as complete public metadata.
2. Solve stable target/image lifetime and irrevocable sequential guest
   delivery, including partial copy, interruption and cancellation. Linux 7.3
   lacks the proposed pidfd-targeted copy interface; do not use a racy numeric
   PID or client-asserted receipt as a substitute. The existing push-reply
   acknowledgment dependency remains held; public managed read routing inactive.
3. Qualify public file operations with the actual guest provider and complete
   authenticated descriptor import/fork/exec inheritance, trusted image
   delivery and Darwin saved-ID/set-ID transitions.
4. Run unchanged sudo/PAM/policy/PTY acceptance, then full installation,
   launchd and application/developer-tool lifecycle gates.

See [detailed descriptor roadmap](READONLY-DESCRIPTOR-NEXT.md). Production
selection, public managed routing, managed exec, general installation and sudo
remain unqualified.

## Standing constraints and recovery

- Keep work on public forks. Preserve `integration/sudo-replacement` at
  `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` and PR #2831's branch at
  `e90c7efd507719a14f83a31f6870991bb04a01ad`. Held acknowledgment, libkqueue
  and native StackPool drafts remain excluded.
- Installation supplies explicit guest ownership; separate Linux backing
  ownership. Reuse libarchive, Composefs, shared authority and descriptor
  mechanisms; SQLite remains the planned mutable-record backend.
- Existing public GitHub hosted runners and `ci-approval` only. No paid
  infrastructure, caches or artifact uploads. Preserve all failed tests;
  distinguish native controls from actual guest qualification.
- Keep exact executed source in test branches and full job logs/receipts in
  linked evidence directories. Use [bounded publication](CHECKPOINT-PUBLICATION.md)
  with parent/tree verification, non-forced leased updates and readback.
- Full run-5 evidence is in the original job log and saved
  `Darling_Initial_MachO_Evidence_2026-12-05.zip` recovery archive. The
  publication index records exact hashes. Do not reload large logs/inventories
  into chat or replay finished uploads. Return only bounded summaries.
