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
