# Managed-exec CI performance decisions

This record is for CI development on `work/sudo-managed-exec`. All listed
experiments use standard GitHub-hosted Ubuntu runners. Qualification is
independent of a speed measurement; a successful job alone does not establish
that a configuration is faster. No acceptance steps are removed.

## Validated defaults and recent experiments

| Experiment | Evidence | Decision |
| --- | --- | --- |
| Isolated filesystem authority compiler reuse | [50883591786](https://github.com/burdettadam/darling/actions/runs/50883591786): 32s, 31s uncached; 23s, 24s cached, 11/20 hits per trial. | Enable for ordinary grouped selected qualification. |
| Post-merge selected qualification | [50895351783](https://github.com/burdettadam/darling/actions/runs/50895351783): 21s authority contract, 11/20 hits; both independent VM qualifications passed. | Keep the default. |
| Lower-compression initramfs | [50895883237](https://github.com/burdettadam/darling/actions/runs/50895883237): baseline 15.570s and 14.836s; candidate 15.526s and 15.599s; qualification passed. | Keep existing compression. |
| Expanded same-job Server test compiler cache | [50899622755](https://github.com/burdettadam/darling/actions/runs/50899622755): 83 test targets, 135/294 cache hits, core build 386.15s; qualification passed. Comparable [50879993331](https://github.com/burdettadam/darling/actions/runs/50879993331) core build 389.55s; median compiler calibration 0.0321s in both runs. Different revisions and runners, so the 3.4s difference is not sufficient evidence. | Keep the existing narrower default. |
| ICU two-file unity batches | [50899622755](https://github.com/burdettadam/darling/actions/runs/50899622755): time-unit macros leaked between sources; [50904427259](https://github.com/burdettadam/darling/actions/runs/50904427259): duplicate private time-zone helper. | Retired after [50912760954](https://github.com/burdettadam/darling/actions/runs/50912760954) found another duplicate file-local lock; independent ICU compilation remains the default. |

The repeated ICU unity conflicts establish that this source set is not
suitable for blanket unity builds. The failed lane and its build settings are
removed; no ICU source semantics are changed.

Direct-mode comparison [50928799988](https://github.com/burdettadam/darling/actions/runs/50928799988):
all four trials took 17s at the workflow's existing one-second timing resolution,
11/20 hits per trial, and both independent VM qualifications passed. Retain
preprocessed mode; no meaningful gain was measured.

Next benchmark: compare compression enabled and disabled for the larger private
native filesystem pair using an ABBA sequence, millisecond timing, and independent
test statuses. The existing preprocessed and compression defaults remain unchanged.

## Comparing future measurements

- Prefer paired measurements on one runner with fresh, independent work roots.
- Record stage durations, compiler hit rates, runner calibration and the exact
  source revision. Do not infer whole-pipeline gains from summed Ninja edge times.
- Do not substitute development cache receipts for fresh acceptance evidence.
- Keep VM image, package and source verification, independently initialized
  guest tests, and fresh executable linking intact.

## Pipeline architecture benchmarks (2026-12-22)

| Experiment | Evidence | Decision |
|---|---|---|
| Full CLI generator and sudo prefetch | [51123644072](https://github.com/burdettadam/darling/actions/runs/51123644072) Make serial, Ninja serial and Ninja prefetch | Make remains the full integration default; Ninja-prefetch did not improve compile time or guest qualification. |
| Two-worker native preflight | [51127681687](https://github.com/burdettadam/darling/actions/runs/51127681687) all four trials per phase passed. Before setup: 12.291/3.609s serial vs 2.556/2.771s parallel (first serial cold outlier); after setup: 14.065/13.546s serial vs 7.577/7.582s parallel. [51128890860](https://github.com/burdettadam/darling/actions/runs/51128890860) exact production steps, individual outcomes and existing package receipt path passed. | Two workers by default in full integration; existing guest and delivery steps unchanged. |
| Same-run public source fixture transport | [51127527814](https://github.com/burdettadam/darling/actions/runs/51127527814) 573,440-byte tar vs 151,298-byte gzip-1; source/run binding, digest, mode and links verified. | Prototype passed; not a full runtime artifact or measured CLI transfer speed. |
| DarlingServer native message-test object reuse | [51128476664](https://github.com/burdettadam/darling/actions/runs/51128476664) 18 to 8 compile entries, 10 duplicate compiles eliminated; 7.198/7.583s versus 3.040/3.029s, each trial 6/6 CTests. | Enabled on the active branch after real parent Make/Ninja qualification. |
| Component cache invalidation | [51129310545](https://github.com/burdettadam/darling/actions/runs/51129310545) exact six native message targets: cold, warm and one-target flag change. | Pending; no cross-run acceptance cache enabled. |

All new jobs use standard public hosted runners. Source-fixture transport is not
runtime qualification; do not reuse guest roots, qualification receipts or
unverified build products. Current related-VM lanes already allow overlapping
preparation with an execution lock because simultaneous KVM boot was rejected;
separate-runner boot awaits complete verified runtime artifact transport.

### Architecture follow-up

| Experiment | Evidence | Decision |
|---|---|---|
| Full CLI Make versus Ninja | [51123644072](https://github.com/burdettadam/darling/actions/runs/51123644072): Make 1121s; Ninja 1414s for compile; both 370/370 Darling CTests and 44/44 sudo-recipe CTests passed. Both runners reported 4 CPUs and 0.032s compiler calibration but different CPU models. Both encountered existing guest credential/ownership/authentication and downstream delivery gate failures. Ninja-prefetch completed with a 1419s compile and 370/370 Darling plus 44/44 sudo-recipe CTests; the same guest gates failed. | Retain Make for full integration; no guest qualification claim and no generator promotion. |
| Native message component cache | [51129503559](https://github.com/burdettadam/darling/actions/runs/51129503559): cold 4.216s (0/8 hits), warm 0.621s (8/8 hits), single-target changed 0.934s (7/8 hits); all 18 CTests passed. | Validate scoped development cache use; no cross-run compiled-object acceptance cache or default change based on this small fixture alone. |
| Actual cross-runner binary transport | [51132010125](https://github.com/burdettadam/darling/actions/runs/51132010125): 3,812,720 bytes of six binaries, 1,580,201-byte archive, 0.049s pack, 0.226s restore/verify; all six independent tests passed. Compile 2.696s; job/transfer overhead exceeds this small build. | Adopt receipt tooling independently (regular-only, no privileged files); don't split these small tests into separate jobs by default. Full runtime and VM artifact qualification remain pending. |
| Public Rust archive cache | [51132494484](https://github.com/burdettadam/darling/actions/runs/51132494484): 56 lock-verified archives; cold prefetch 1.874s; restored prefetch 2.595s plus cache restore (~9 MB). | Correctness passed, but retain existing overlapping same-run prefetch/reuse rather than enable slower persistent archive restore. |
| Parent CMake Server object reuse | [51130679976](https://github.com/burdettadam/darling/actions/runs/51130679976) actual parent Make/Ninja graph, six test targets and eight compile entries. | Passed both generators, six CTests per generator and eight exact compile entries. Merged the qualified gitlink. |
| ICU/libc++/linker component caches | [51131459009](https://github.com/burdettadam/darling/actions/runs/51131459009) actual root CMake target-specific matched uncached/cold/warm rebuilds, exact object-byte parity required. | ICU and libc++ passed byte parity; linker requires timestamp reproducibility retry. No cross-run acceptance cache. |

The message-test cache invalidation check was corrected to use a preprocessing-visible input (an unused macro can legitimately hash identically in preprocessed mode). The normal sudo admission failures are unchanged across both generators and require runtime fixes, not widened or bypassed CI gates.

- libc++ actual root graph in [51131459009](https://github.com/burdettadam/darling/actions/runs/51131459009): 114 objects verified byte-identical in each trial; uncached 33.641s, cold cache 41.018s (6/114 hits), warm cache 8.238s (114/114 hits). This supports warm development reuse, not enabling a slower cold acceptance cache. Timings exclude benchmark-only object reset and hash verification.
- Additional DarlingServer filesystem-test object candidate [51133353359](https://github.com/burdettadam/darling/actions/runs/51133353359) preserves individual executable and CTest boundaries, including the two cases that include actual implementation bodies. Await all eight tests and matched timing evidence before promotion.

### Subsequent milestone results

- Parent message object reuse [51130679976](https://github.com/burdettadam/darling/actions/runs/51130679976): Make and Ninja 6/6 each, 8 exact compile entries. The validated Server gitlink was merged in `aa74a2088503a7a799fe8e04705c1198b73a5fcd`. No qualification targets removed.
- Actual ICU rebuild [51131459009](https://github.com/burdettadam/darling/actions/runs/51131459009): 488 objects byte-identical; uncached 170.761s, cold 238.110s, warm 66.063s. Warm build advantage does not justify default cold cache overhead. Linker baseline failed object parity for Options.cpp, which embeds __DATE__/__TIME__; [51165093060](https://github.com/burdettadam/darling/actions/runs/51165093060) retries with SOURCE_DATE_EPOCH pinned to the cctools source commit, retaining exact byte checks and no cache sloppiness.
- Filesystem test object reuse [51133353359](https://github.com/burdettadam/darling/actions/runs/51133353359): 51 to 15 compilations; OFF 35.089/34.846s versus ON 14.502/14.458s, 8/8 CTests in each of four trials. Candidate default ON; actual root Make/Ninja qualification [51164933676](https://github.com/burdettadam/darling/actions/runs/51164933676) passed 8/8 per generator with 15 exact compile entries and was promoted in b9f886e86083cf06aeadb4f01e6a63c633a0235b.
- Independent KVM benchmark branch `work/ci-independent-kvm-bench`: compares two serial fresh boots vs two separately scheduled standard public runners with the same independently verified pinned kernel and nonce-bound inert initramfs. This establishes runner scheduling and boot timing only, not full guest acceptance or runtime artifact portability. No persistent or privileged artifact transport introduced.

- Independent KVM benchmark [51165378225](https://github.com/burdettadam/darling/actions/runs/51165378225): the first serial guest boot passed (2.051s); the second encountered the hosted KVM ACL reset. [51165602082](https://github.com/burdettadam/darling/actions/runs/51165602082) refreshes the existing ordinary-user ACL immediately before each boot, matching the production controller's pre-boot behavior. Do not promote independent-VM scheduling until all lanes pass and full source/runtime transport is qualified.

### Independent runner follow-up

- Linker [51165093060](https://github.com/burdettadam/darling/actions/runs/51165093060): all 40 objects matched byte-for-byte; uncached 41.145s, cold 42.304s, warm 2.329s with 40/40 hits. Timestamp pin fixed reproducibility, but cold cache remains slower. Keep fresh acceptance compilation by default.
- KVM [51165602082](https://github.com/burdettadam/darling/actions/runs/51165602082): ordinary runner KVM open checks passed, but two serial-console nonce checks failed. [51167775236](https://github.com/burdettadam/darling/actions/runs/51167775236) explicitly redirects guest output to the console, suppresses competing kernel messages, and captures bounded failure logs; all four independent boots passed. Serial boots 2.344/2.240s, split boots 2.522/2.319s. Actual wall-clock preparation and execution was 34.4s serial vs 237.8s from first split start to last split end because one fresh runner's preparation was unusually slow. Do not switch the full workflow to split runners based on this measurement.
- Native runtime artifact experiment [51168427755](https://github.com/burdettadam/darling/actions/runs/51168427755): actual native payload and source-built Composefs authority consumer plus resolved libraries (12 files, 30,043,769 bytes), packed 11,921,473 bytes in 0.277s; real build 25.246s. Consumer verified exact receipt, mode and bytes in 0.155s; guest launch harness failed because hosted BusyBox omits setuidgid. Retry uses a static ordinary-ID drop harness in the inert guest; no privileged binaries, guest state or qualification results in the transported archive. Full initial Mach-O runtime transport and full sudo VM acceptance are not established by this experiment.

- [51168858470](https://github.com/burdettadam/darling/actions/runs/51168858470) then exposed that the transported loader is deliberately read-only on the host. The fresh guest copy now marks only the verified ELF interpreter executable, matching production VM preparation (all remaining libraries stay read-only). [51169313514](https://github.com/burdettadam/darling/actions/runs/51169313514) **passed** producer and both independent KVM consumers: 29.136s fresh build, 11,921,471-byte archive, 0.330s package, 12 files / 30,043,769 bytes independently verified, real ordinary identity and authority refusal controls in both fresh guests. Benchmark and regular-only transport tooling merged in `5c4fb56f4e4d77a687591869fb7642ec155f6994`. No default full VM scheduling change: this is a native runtime closure, not the selected Mach-O tree, sudo or privileged guest installation.
- [51169759664](https://github.com/burdettadam/darling/actions/runs/51169759664) exercises fresh real selected core packaging and two independent restorations using the production runtime manifest, exact source and attempt binding, image and loader receipts, and constrained relative symlinks. Local round-trip and wrong-attempt/path traversal tests passed. Actual core build and both independent restorations passed; tooling merged in `437fc45648b99f52d8d036e8bdfde504d1ca1e33`.

### Full-profile handoff follow-up

- [51169759664](https://github.com/burdettadam/darling/actions/runs/51169759664): actual selected production core build 426.572s with 399,055 source files and 9,449 compiled project inputs; 135 exact entries including relative links, 45,733,274-byte compressed archive, 3.963s packaging, independent 3.384s and 3.526s restorations. Source/run/profile receipts and existing production runtime-manifest validation passed. This is build transport, not VM execution evidence.
- [51171986209](https://github.com/burdettadam/darling/actions/runs/51171986209): candidate `work/ci-parallel-selected-vm` builds one selected core and a related child-exec caller via the existing shared-core builder, retains both native message CTests, transports exact separate profile receipts and runs both complete VM controller invocations on independent fresh standard hosted runners. Selected profile/attempt substitution tests passed locally. Both guests retain native Server compilation, fresh signed inputs, retained-memory probe, fresh disks and all existing controller gates; candidate branch only until VM evidence and timing justify promotion. Compare actual runtime manifest bytes to identify a future single-shared-tree optimization.
- [51172549503](https://github.com/burdettadam/darling/actions/runs/51172549503): candidate `work/ci-selected-server-handoff` packages only the fresh native Server build proof closure (fixed payloads, generated inputs, bound ELF objects, link commands and compile database). Each consumer recomputes the existing production verifier's source, tool, system inputs, native deallocation and submission link observations without recompilation or a previous guest report. Local transport and wrong-attempt/traversal tests pass; actual producer/consumer qualification pending. Do not substitute a build receipt for any guest acceptance gate.

### Independent complete VM results

- [51171986209](https://github.com/burdettadam/darling/actions/runs/51171986209): all three jobs passed, including both full independent fresh VM invocations. Producer emitted 45,735,116 and 45,738,130-byte archives; runtime manifests identical. Selected VM 287s; child-exec VM 305s.
- [51176371383](https://github.com/burdettadam/darling/actions/runs/51176371383): both producers and both independent full VM invocations passed. Selected 219s (23.7% shorter than core-only); child-exec 212s (30.5% shorter). Server proof 15,704,875 bytes, real build 81s and packaging 8.045s; production native link verification passed on both consumers. Combined two core archives totaled 91,473,461 bytes, generation 3.831s and 3.822s. Validated tooling merged at `a1af0b326d463a2b8e5fc757be5e0fe5d52220b1`. Both profiles are bounded qualification, not claims of sudo/PAM acceptance.
- Pair follow-up: store exactly identical content rows (including the runtime) once, preserve both profile-specific source inventories and receipts, independently reconstruct each profile, verify even unselected ordinary file contents, reject incorrect source/attempt, traversal, duplicates, hardlinks and differing runtime manifests. Run the existing selected focused host contracts in an independent hosted lane to demonstrate production parity before replacing the existing selected-group workflow. Previous production workflow remains the fallback/default until the paired archive, focused host contract and full VM results pass and timings support promotion. All jobs use standard public hosted runners.

### Full production gate and transport result

- [51180287737](https://github.com/burdettadam/darling/actions/runs/51180287737): all five jobs passed, including 35 focused host contracts, both native producers and both isolated full VM gates. Stored 142 unique entries (129 duplicate entries eliminated). Pair upload 80,289,994 bytes, versus 91,473,461 bytes in the preceding separate-archive run (12.23% less upload); however both consumers download the whole pair (160,579,988 bytes aggregate). Packaging 9.327s; restores 4.435/4.602s. VM execution 262/273s. Overall runner start to final completion 1,448.910s, compared with 1,344.573s for [50895351783](https://github.com/burdettadam/darling/actions/runs/50895351783) legacy selected-group. Separate combined run [51176371383](https://github.com/burdettadam/darling/actions/runs/51176371383) took 988.300s but did not include the focused host gate. The pair format did not establish a whole-pipeline speed win; merge verified transport tooling only, retain the validated legacy default. Runner variability (notably dependency setup and core build) is a confounder.
- Next comparison: upload one common archive plus two profile-specific overlays; every VM downloads only its exact common and profile bytes. All source, attempt, profile, manifest, core inventory and Server native verification remain mandatory. Run legacy selected-group comparison on the same native revision and compare complete wall times, including host contracts.

- [51188662376](https://github.com/burdettadam/darling/actions/runs/51188662376) and [51188726606](https://github.com/burdettadam/darling/actions/runs/51188726606) both passed on the same native source revision. Legacy selected group 1,009.547s, core 370.36s; split full workflow 1,111.127s (35 focused host checks, both producers and independent VMs). Split artifacts common 11,185,888 bytes, selected overlay 34,556,785, child overlay 34,562,859, total uploaded 80,305,532; consumer download 45,742,673/45,748,747, aggregate 91,491,420 instead of the previous paired 160,579,988. Restore 3.476/4.181s; guest 246/264s. Split transport qualified but end-to-end was 10.1% slower; retain the existing legacy default and merge tooling only. Next benchmark: overlap consumer checkout, dependencies and locked source setup with producer jobs; wait for both successful same-attempt producers and exact artifacts before restoration and launch.

- [51194535422](https://github.com/burdettadam/darling/actions/runs/51194535422): all five jobs passed, including all 35 focused host contracts. Independent VM preparation completed in 118/120s while native builds ran; both consumers then waited ~698/705s for successful same-attempt producers. VM execution 258/228s. Complete qualification 1,095.397s vs split 1,111.127s and legacy 1,009.547s. Core build varied substantially (499.33s vs 389.05s split and 370.36s legacy); overlap removes dependency setup from the critical path but does not establish a faster whole-pipeline default. Merge independently validated join tooling; retain legacy default pending role-specific setup and prefetch benchmarks.

### Selected-group default (2026-12-22)

Candidate run [51215712073](https://github.com/burdettadam/darling/actions/runs/51215712073) passed all five jobs in 12m 53s versus the 16m 50s legacy reference (23.5% less wall time). The selected-group route now defaults to the reusable parallel workflow; the explicit legacy route remains available. The active-branch caller is subject to a post-promotion qualification run. Standard hosted runners only.

### Matched selected-group comparison (2026-12-22)

All five functional gates passed in runs 51242566430 (active Make default, approximately 20m under concurrent runner allocation), 51242835738 (prefetch, 867s), 51242845830 (prefetch + Ninja/isolated ccache, 782s), and 51242855159 (additional parallel image conversion, 1212s). The matched batch favored Ninja by 85s versus prefetch alone; it was only 9s slower than the earlier 12m53s record (within runner variance). Default the matched winner; leave parallel image conversion experimental. Report both legacy and fastest qualified reference timings. Rust helper handoff run 51242772004 passed both independent consumers (2.935s and 3.424s restore, 66.714s fresh compile); only the standalone verified transport is merged, not yet activated inside guest qualification. No paid runners.

### Full sudo integration critical-path follow-up (2026-12-22)

Full source-build benchmark [51123644072](https://github.com/burdettadam/darling/actions/runs/51123644072), Make lane: job elapsed 38m15s; initial dependency setup 8m47s (slow Azure archive, including a 5m20s CMake download); fresh CLI compile 1121s; host assembler 60s; 370 Darling CTests 156s; 44 sudo recipe CTests 65s. This run did not establish full guest acceptance. The current full gate #267 is [51248445557](https://github.com/burdettadam/darling/actions/runs/51248445557). The selected-profile producer reuse does not replace the full CLI source/install/guest qualification.

Opt-in `[ci full-speed-benchmark]` on a full-acceptance push runs the same complete gate for three fresh Make configurations (standard ubuntu-26.04 only, max two concurrent): baseline, prepared (bounded signed APT acquisition/fallback, direct build-dep with dpkg-checkbuilddeps, bounded exact recursive source materialization), and lean-debug (prepared with identical -O2/-DNDEBUG and line-table-only debug metadata). All native, guest, PAM, policy, delivery, package and ledger steps remain unchanged; each lane emits phase timing/status and runner calibration. Baseline remains the production default until the matched candidate passes qualification or establishes exact parity with existing functional failures. Do not treat a faster blocked or incomplete run as qualified. 

### Follow-up qualification (2026-12-22)

Selected-group post-merge [51247482578](https://github.com/burdettadam/darling/actions/runs/51247482578) passed all five jobs (994s); the matched integrated Rust handoff [51247882896](https://github.com/burdettadam/darling/actions/runs/51247882896) passed all five jobs (910s, 8.5% shorter). Both independent guest lanes actually restored verified helpers (4.054s and 3.773s); no fresh fallback and no guest qualification evidence reused. Enable the integrated same-attempt producer proof by default; the historical 776s API-rounded record remains faster and runner timing varies.

Full run #267 [51248445557](https://github.com/burdettadam/darling/actions/runs/51248445557) took about 66m21s including initial setup ~8m, project build dependency acquisition ~16m33s, fresh CLI compile ~30m21s, and later existing guest acceptance failures. Full-speed benchmark #268 [51257835976](https://github.com/burdettadam/darling/actions/runs/51257835976) stopped all three lanes in the diagnostics test before compilation (the fixture did not supply the new mode variable). The concurrent fixture repair in 620c9a7 passes all six local diagnostics tests; rerun the full matched experiment without changing any acceptance requirements.

### Default full-integration configuration (2026-12-22)

Corrected [#270 baseline](https://github.com/burdettadam/darling/actions/runs/51260256971) 1689s elapsed / 1048s CLI compile; [#271](https://github.com/burdettadam/darling/actions/runs/51260555018) prepared 1539s / 989s, lean-debug 1422s / 904s. Both #271 lanes completed the build and identical 372/372 Darling + 44/44 sudo-recipe CTests. All 24 named acceptance gate outcomes match #270 exactly: 10 passed, 10 failed, 4 not run. This is performance and qualification parity, not full sudo acceptance. The earlier APT invocation error was fixed in 1457529b. Default lean-debug only on the active sudo development branch; manual baseline/prepared choices remain; all other branches keep their existing default. No runtime gate is weakened. 

Selected group [#498](https://github.com/burdettadam/darling/actions/runs/51260127932) passed all five jobs; both Rust helpers truly reused (4.175s, 4.153s), but total 1145s due to slower core producer (927s). Keep verified Rust reuse, not the claim that every run matches the prior 776s record.

### Full compiler reuse experiment (2026-12-22)

Opt-in `[ci full-cache-cold]` and `[ci full-cache-warm]` with `[ci full-acceptance]` on the active public fork only. Cold starts with an empty private 1G ccache and publishes bounded ordinary compiler object records after the fresh full CLI/host CTest/unchanged sudo build succeeds; warm restores the matching toolchain/configuration namespace (fails on cache miss), resets counters, then repeats fresh configure, build, link, install and all guest gates. Compiler content and preprocessed inputs are checked, no sloppiness or hardlinks. No runtime installation, guest state or acceptance receipt is cached. Measure actual cache hits and timing against #271; require functional gate parity before enabling another default. The [first attempt](https://github.com/burdettadam/darling/actions/runs/51266229561) stopped at saved-ID source review before building. Keep the reviewed compiler recipe for both upstream sudo layouts and restrict this experiment to the CLI compiler cache. Standard hosted runners only; no larger cache provisioning. Lean-debug remains the default until this experiment is validated.

### Cold cache and standalone PPC assembler results (2026-12-23)

Full cold-cache [#277](https://github.com/burdettadam/darling/actions/runs/51270894273) completed the source build and both complete host suites (372/372 + 44/44; 1390s CLI compile). It published 207040 KiB of ordinary cache records (326 hits and 16237 misses). Guest acceptance remains failing, so this is a usable compiler seed, not a successful full acceptance. Launch the warm trial without changing the cache identity (build integration, cache helper or Debian control). The active branch has advanced since the seed, so this also measures cross-revision reuse; compare compiler inputs, actual hit counts and gate outcomes and retain runner calibration. No cache-based default change until measured.

The independent [PPC assembler benchmark #1](https://github.com/burdettadam/darling/actions/runs/51275242392) built the same pinned source in separate fresh prefixes on one standard runner: full cctools 61s, assembler-only 14s (47s/77% saved). Both emitted byte-identical PPC object files and rejected invalid input. The full cross-toolchain recipe is unchanged; require the full 372-test source qualification and existing guest gate parity before adopting the reduced prerequisite in the integration path.

### Same-run sudo layout compilation reuse experiment (2026-12-23)

Opt-in `[ci sudo-cache]` on the active public fork, alongside a full acceptance request. Only the actual independently configured sudo build CTest receives the selector. The reviewed `darling-clang` and configure recipe remain unchanged. The isolated layout creates a private 128M ordinary compiler cache; the system layout reuses that same run's cache with fresh configure, make, link, stage, signature, manifest and guest checks. The scoped make-only HOST_CLANG launcher invokes the actual /usr/bin/clang through ccache (compiler content and preprocessed inputs checked, no direct mode, path normalization or sloppiness). Cache counters are reset for each layout and reported alongside actual make timing. No sudo cache is published or restored across jobs. Zero or low system-layout hits are a valid negative benchmark; do not relax compiler input checking to improve them. Preserve the existing CLI cache namespace while benchmarking, and do not promote until host suite and guest-gate parity are demonstrated.

### Combined candidate and cache-miss handling (2026-12-23)

The explicit combined trial uses `[ci full-cache-auto] [ci full-assembler] [ci sudo-cache]` with the full acceptance marker. Auto chooses a matching compiler seed when available, otherwise verifies an empty private object directory and changes the actual build mode to cache-cold; only that fresh successful source/host build can publish a seed. A prefix match is distinguished from a real miss using the pinned restore action's matched-key output, not its exact-key boolean. Invalid keys or a partial restore cannot be relabeled cold. Strict cold and warm trials remain unchanged. All three candidates remain opt-in until the independent and combined qualification results establish parity, and the existing CLI cache identity is unchanged.

### Promote validated full integration defaults (2026-12-23)

All four completed runs independently passed 372/372 Darling host tests, 44/44 upstream sudo recipe CTests and the system-layout build. Each had exactly the same 24 named gate outcomes (10 passed, 10 failed, 4 not run). The existing credential/PAM/runtime blockers remain; no acceptance requirement is removed.

| Run | CLI build seconds | PPC assembler seconds | CLI cache hits | Total elapsed from job logs |
| --- | ---: | ---: | ---: | ---: |
| [#277 cold cache](https://github.com/burdettadam/darling/actions/runs/51270894273) | 1390 | 60 | 326/16563 | about 31m |
| [#280 warm](https://github.com/burdettadam/darling/actions/runs/51276581853) | 698 | 80 | 16556/16563 | 22m56s |
| [#281 minimal assembler](https://github.com/burdettadam/darling/actions/runs/51276896554) | 994 | 21 | disabled | 24m38s |
| [#282 warm plus sudo reuse](https://github.com/burdettadam/darling/actions/runs/51278506330) | 660 | 80 | 16556/16563 | 22m56s |
| [#284 combined](https://github.com/burdettadam/darling/actions/runs/51280128254) | 785 | 25 | 16556/16563 | 25m29s |

The independent PPC comparison proves 61s versus 14s, and both integrated minimal variants passed the full source/host qualification. Warm CLI cache saved 49.8–52.5% relative to the cold cache compilation on these variable runners; the combined run is not the fastest observed wall-clock result. The same-run sudo cache had 0/283 hits in the separately configured system layout in both #282 and #284 (and 0/283 in isolated); no reason to enable it. Leave it explicitly experimental, not a default.

The active development branch now defaults to auto cache resolution (warm on a matching prefix; cold and publish only on a genuinely empty cache miss) and the validated minimal PPC assembler. Manual baseline, prepared and lean-debug configurations still use the full assembler; strict cold/warm benchmark markers remain available and unchanged unless an explicit assembler marker is supplied. Other branches keep prior defaults. The post-promotion run uses the ordinary full-acceptance marker, not an experiment marker. No paid runner or larger cache provisioned.

### Full integration throughput tuning (2026-12-24)

The ordinary post-promotion [#295](https://github.com/burdettadam/darling/actions/runs/51376627834) took about 25m40s despite 16556/16563 (99.96%) preprocessed cache hits: 747s CLI build, 217s host CTest, 84s isolated sudo recipe CTest, about 99s system layout, 141s project dependencies (overlapped with source checkout), 26s minimal assembler. Existing guest qualification still fails; the build and both complete host test suites pass. Optimize critical-path work rather than skip tests.

Compiler cache v2 derives its compatibility namespace from the actual bootstrap toolchain, Debian dependency declaration, host platform and exact strict cache policy, not incidental orchestration script contents. Compiler content, flags and preprocessed input remain checked for every object; direct mode remains disabled. The immediately preceding v1 recipe's prefix can be reconstructed for the same toolchain/dependency inputs, and migrated only after a fresh successful CLI and isolated recipe build. Auto refresh publishes only for a migrated namespace or at least 1000 misses and at least 10% misses (or an actual cold seed); no publication for the usual 99.96% hit rate. Only the standard matrix lane may publish. The cache remains capped at 1G and no installed binaries, receipts or guest state are transported.

The explicit [ci full-integration-tuning] trial compares the ordinary default, six warm compile workers (only 4-CPU hosted runners with at least 8 GiB available memory; cold fallback is not an oversubscription result), and bounded overlap of the independent host CTest and isolated sudo recipe CTest (split the existing CPU budget, separate build/fixture/stage directories, join both before phase sealing or guest execution). Record actual compilation workers, suite workers and suite wall time; compare complete JUnit membership and all gate outcomes. The standard lane remains default until measured, no extra paid runners, and the negative same-run sudo compiler cache remains disabled.

### Full host CTest cost-priority experiment (2026-12-24)

The #295 log identified long host tests: guest resource metadata 75.54s, guest metadata declarations 59.85s, runtime-support metadata 51.95s, certificate archive 46.18s, classic-gen 40.97s, and several Server tests in the 23–38s range. The 17.36s XNU readonly-open test finished last. Fresh CTest builds do not have historical cost data. The opt-in `[ci full-cost-priority]` matched pair uses the supported CTest COST property to prioritize 25 measured long-running tests, leaving explicit project costs untouched and retaining all tests, commands, dependencies, resource locks, timeout and fixture properties. No qualification is removed. The candidate validates these properties and full fixture membership in a standalone multi-directory CMake project before configuring the full build. The CLI build now also emits user/system CPU seconds and wall time for both lanes. Compare actual host suite elapsed time and full gate parity before changing the default; use only standard hosted runners (max two concurrent).

### Host suite scheduling promotion and next warm-graph comparison (2026-12-24)

| Matched run/lane | CLI compile | Host CTest | Isolated recipe CTest | Both suites wall |
| --- | ---: | ---: | ---: | ---: |
| #353 standard | 621s | 179s | 71s | 258s |
| #353 six warm workers | 490s | 144s | 64s | 215s |
| #353 host overlap | 453s | 213s | 84s | 213s |
| #357 standard | 710s | 200s | 70s | 277s |
| #357 cost priority | 593s | 182s | 72s | 261s |

[#353](https://github.com/burdettadam/darling/actions/runs/51543261378) had 16528/16571 compiler hits on all three lanes and identical outcomes (377/378 host CTests, 45/45 recipe CTests, nine passed/eleven failed/four not run named gates). The same XNU transition fixture failure was repaired independently; do not promote either experimental lane based on failed host qualification. [#355](https://github.com/burdettadam/darling/actions/runs/51545683663) standard passed 378/378 + 45/45; the cost fixture exposed incorrect CMake get_test_property argument order, corrected by 306c8ac3. [#357](https://github.com/burdettadam/darling/actions/runs/51548630315) passed the corrected standalone fixture, applied 21 previously unset cost hints, passed all 378 identical named host tests plus 45 recipe tests on both lanes, and had identical named gate outcomes (10 passed/10 failed/4 not run). Promote cost hints for the ordinary active-branch auto-cache configuration; prior benchmark markers retain their controls. Host suite wall time was 9% lower on the candidate, both-suite duration 5.8% lower; the CLI build itself was also 16.5% faster despite no compiler scheduling change, indicating substantial runner variance. Do not attribute total elapsed improvement to test ordering alone. Existing guest acceptance remains incomplete.

Explicit `[ci full-warm-graph]` runs three matched fresh complete builds, all with validated cost hints: ordinary Make/4 workers/separate suites, warm Ninja with the same CPU budget, and Make with six warm workers plus the two independent suites overlapped within the existing test CPU budget. Earlier cold Ninja was slower (1414s versus 1121s); a separate warm experiment is warranted because 99.74% of actual compiles hit strict preprocessed cache and the current Make build spends substantial CPU on process and filesystem work. Keep exact same sources/flags, fresh linkage/install/signing and full gate membership, and compare real compiler hits, user/sys/wall and results. Auto cold fallback uses Make and cannot be counted as a warm Ninja result; six workers still require four CPUs and at least 8 GiB available RAM. Only the standard lane publishes ordinary compiler-cache records. No paid runners or relaxed input checking. Neither candidate is enabled by default until it passes the repaired host suite and matches all current named guest gate outcomes, with measured improvement.

### Independent assembler/configure overlap (2026-12-24)

Full #357 spent 20–22s on the standalone PPC assembler and 25–27s on CLI CMake configure. The assembler uses a verified pinned source checkout, separate prefix and out-of-tree build directory and is needed by the later host CTest suite, not by the CLI configure or compiler. An explicit `[ci full-prep-overlap]` matched pair retains the same source/build/install/gate membership, cost priority, same strict compiler-cache policy and standard hosted runner. The candidate reserves one CPU for CLI configuration and starts the existing assembler build concurrently on runners with at least four CPUs. The full assembler status, executable check and configure status are required before CLI compilation; an earlier configure failure drains the assembler and retains both logs. Measure elapsed time for the combined preparation interval, actual CPUs, and the unmodified all-gate result. Keep the serial default unless the candidate saves time and has complete host qualification and identical guest-gate results. No paid runner.

The candidate runs seven focused worker cases covering both serial and parallel setup, a two-CPU fallback, assembler failure, configure failure, both failing, and a missing executable. The full build also reports CPU model, available memory and cgroup CPU quota so future measurements can be interpreted against runner variation.

### Warm graph and preparation decisions (2026-12-24)

| #359 lane | CLI build | compiler hits | both host suites | host + recipe CTests |
| --- | ---: | ---: | ---: | ---: |
| Default Make | 446s | 16564/16571 (99.96%) | 195s | 378/378 + 45/45 |
| Warm Ninja | 2621s | 406/16571 (2.45%) | 317s | 378/378 + 45/45 |
| Six warm workers + overlap | 818s | 16564/16571 (99.96%) | 353s | 378/378 + 45/45 |

All three [#359 lanes](https://github.com/burdettadam/darling/actions/runs/51566601716) had identical 24 gate outcomes (10 passed, 10 failed, four not run). Keep strict warm Make with four workers and separate host suites. Ninja switched most actual compiler inputs/cache keys and is not a viable warm default; do not relax checking to recover hits. Combined oversubscription was slower on this batch; keep it opt-in rather than claim a gain based on earlier runner variation.

[#361](https://github.com/burdettadam/darling/actions/runs/51568395825) preparation interval: serial 56s (24s assembler + 31s configure), overlapped 34s (25s assembler + 34s configure). Candidate passed 378/378 + 45/45, with 10/10/4 named outcomes. Serial control failed a timing-sensitive process filesystem fixture (seed numbered writable process fixture returned -16); subsequent ordinary [#363](https://github.com/burdettadam/darling/actions/runs/51605560396) on the current Server identity work passed 378/378 + 45/45 and matching guest boundaries, with 62s serial preparation on the same CPU model as the #361 candidate. Promote this independent overlap for the ordinary active-branch auto-cache build, preserving low-CPU serial fallback, exact producer checks and historical controls. Hardware differed in #361, so the 22s observed reduction is not a guaranteed whole-pipeline gain.

### Metadata catalog grouping candidate

The catalog finalizer scans all sorted declaration keys once to discover components and then again for each component to produce its JSON. `[ci full-metadata-grouping]` compares the unchanged finalizer and opt-in single-pass grouping of sorted records by component. Preserve every declaration rule, exact raw record string, ordered output, catalog digests, manifest bytes, install rules, and component limits; no qualification or content is omitted. The candidate runs a same-run fixture with 2050 records, 16 components, punctuation/semicolon/backslash data and the 129-component refusal, comparing exact catalog and generation bytes with the original. Then it builds and installs the real CLI and runs all host and guest gates. Both lanes use promoted preparation and cost scheduling; compare actual configure and total elapsed timings before enabling grouping. No paid runners.

### Metadata comparison retry (2026-12-24)

[#365](https://github.com/burdettadam/darling/actions/runs/51630233550) ordinary lane passed all 378 host plus 45 sudo recipe tests, with 16487/16571 strict compiler-cache hits (99.49%), 897s CLI compilation, 226s host CTest, 318s combined suites and 41s overlapped preparation. The candidate never reached its CLI configure: the synthetic fixture had a bracket-literal boundary collision (CMake parse error at line 2052), not an observed catalog mismatch. The active branch already contains the first quoting repair. Match the reviewed producer helper's complete closing-delimiter boundary check, add adversarial boundary assertions, and retry the pair. In the metadata candidate only, explicitly select the grouped finalizer in every fixture project using the shared declarations helper, including the expensive resource/runtime-support metadata tests. This benchmarks the actual code in those regressions as well as the real CLI configure/install, while preserving sanitized child environments and every existing assertion and CTest membership. No default grouping promotion until real parity and performance evidence.
