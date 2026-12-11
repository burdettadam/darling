# Owned ordinary Task/Thread lifecycle observations

This increment adds an explicit native-fixture observation to the same five
ordinary execution cases. It descends from
`4c7fe75c67e263d52479c66ff6145774b8ebc04f`; the previous five-case guest pass
is [run 48838258456](https://github.com/burdettadam/darling/actions/runs/48838258456)
at runtime source `7295e9e2be742c9316957cf8c6c8af248597fc7c`.

The new exact-source gate also passed:
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062),
job `150278414210`, attempt 1, at runtime source
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, tree
`393bdd8f3cd30bb25bdba5c3f7d5831a271a2547`. This later documentation update has
no runtime change from that tested source.

**This observes release of the fixture's own retained references. It does not
observe final predecessor destruction or establish completion of every old
operation. Restricted startup remains inactive. Unmodified sudo remains
NOT_QUALIFIED; the last full ledger is 9 passed / 10 failed / 5 not run.**

## Exact guest result

All 17 focused groups, the production core build and all five ordered VM cases
passed. The hosted initial contract suite passed all 75 tests and the VM
contract suite passed all 57, with no hosted skips. The guest observed Linux
`7.3.7-070307-generic`, x86_64.

Both ordinary records contain the selected lifecycle observation, joined to
their exact native child, Process identity, attempt 1 and image sequence 1.
Each records distinct current replacement Task/Thread contexts, successful
predecessor releases, an intact replacement after those releases, exactly two
Task and two Thread reference releases, and fresh current-context observations
after all four fixture-owned references have been released. Both guests
continued through X and completed their ordinary output/EOF contract.

The original replacement retains `[1,1,1]` descriptor presence at both Admit
and Confirm; the closed-stderr case retains `[1,1,0]`. Both still have one fresh
replacement memory capture, two native exec events, capture generations
`[1,2]`, held phase-2/3 samples, successful phase-3 observer detach, restored
signal masks, and completed process/namespace/root/prefix cleanup. All five
cases preserve their payload and initial descriptor contract. The unsigned
and tampered cases continue to pass by expected refusal.

| Actual receipt or output | Observed bytes | Unchanged limit |
| --- | ---: | ---: |
| Namespace before parent augmentation | 253,074 | 256,000 |
| Initial five-case result | 40,509 | 49,152 |
| Closed-stderr actor combined output | 4,249 | 131,072 |
| Native outer report | 269,270 | 2,097,152 |

The producer retains 2,926 bytes of namespace headroom and the initial result
retains 8,643. These are actual canonical serialization measurements from the
workflow, separate from the historical local size estimate. The parent adds
24 bytes to the namespace result; its after-parent measurement is 253,098.
No transport limit, timeout or qualification boundary was widened.

The complete decoded terminal log is 1,296,532 bytes, SHA-256
`7c64ffb2d6fc8606c8623af84e131c081e9ce759252a4e30b64a0298250e306f`.
All five bounded case projections retain their small lifecycle observations.
Eight complete smaller reports were recovered with their printed lengths
verified. The large native report still has only its declared head/tail
excerpt plus the projections; its omitted body was not reconstructed. That
report's reference is SHA-256
`637c156281e8f0f8e790725df8c820be83b9e84251fd18d9669336e5b8e4e025`.

## Existing mechanisms and observation order

The native controller uses `Thread::kernelSync` and admitted
`withImpersonation` to read the production current Task/Thread hooks for its
own live registered Process and main Thread. No production hooks or ownership
rules are replaced.

1. While the guest waits before the E barrier, retain its exact predecessor
   Task and Thread. Prepare the existing kernel-cleanup fallback before the
   first retain, so an exception can submit cleanup without allocating work.
2. While the replacement waits before X, observe and retain its current Task
   and Thread. Require both to differ from the still-retained predecessors.
3. Leave impersonation and release the fixture's predecessor Thread retain,
   then its Task retain, on the kernel work lane. Clear each owned slot before
   releasing it. No released pointer is read or compared again.
4. Re-enter the admitted observation and require the current contexts to equal
   the retained replacements. Require the original C++ Process/Thread and
   registry entries to remain live, and the ordinary guest to remain untraced.
5. Release the fixture's replacement retains in the same order. Observe fresh
   current hooks and registry state, require all four owned slots to be empty
   and exactly two Task/two Thread reference releases, then permit X.

Each impersonation also checks that the kernel work lane's own current
contexts are restored. Failure cleanup owns its captured state until its
prepared kernel work executes or the fixture process exits. The existing
observer failure path may exit before queued cleanup finishes; no failure-path
completion is claimed and it does not emit a successful lifecycle receipt.
The successful path finishes all fixture-owned releases before guest
continuation and the existing independent registry-retirement checks.

## Explicit selection and bounded receipt

The core build option `--ordinary-context-lifecycle` requires the existing
closed-stderr five-case profile. It changes no guest compiler definitions or
production configuration. The core inventory and receipt must both select it;
the resulting binding uses format 9. Native invocations append the same flag
only to the two ordinary replacement cases. Original binding/result formats
7/9 and 8/10 remain valid and unchanged when this option is absent.

The selected result uses format 11 and `ordinary_context_lifecycle_observed`.
Both ordinary native records must contain an exact
`ordinary_context_lifecycle` receipt with Process, native child, attempt and
image-sequence joins. It records the own-reference counts and current-context
observations; it explicitly leaves final predecessor destruction, all-old-work
retirement, Mach observer retirement and observer reset unqualified.

The cohort stays at five ordered cases. Existing per-case timeouts, the
48 KiB initial-result bound, 250 KiB namespace producer bound, 256 KiB pipe
bound and guest/actor output bounds are unchanged. The bounded diagnostic
projection retains the full small lifecycle record inside each ordinary
record. A size estimate from the prior actual namespace telemetry is only a
projection; the exact guest run must still satisfy the unchanged limits.

## Validation at source preparation

- All 75 initial contract controls pass locally. Added controls cover explicit
  native-only selection, both exact source-bound receipts, refusal of missing
  releases and widened claims, and the unchanged five-case aggregate bound.
- VM contract controls pass 56 with one pre-existing local loader-ownership
  skip. Format 11 has the same aggregate receipt limit as format 10.
- The complete actual native-fixture target compiles and links without
  diagnostics in 5.34 seconds; focused compilation is not guest qualification.
  Native source SHA-256 is
  `dace380bcf8b84dd331d1d6533a22283e253448f6750d45be2b77b8fb83b9fc7`.
  The fixture-only internal
  hook include directory leaves the 42 shared production translation-unit
  compile-equivalence checks unchanged.
- Independent ownership and integration review found no blocker in the
  native implementation, explicit binding, receipt joins or unchanged limits.
- Exact-source hosted production build and VM lifecycle observations were
  pending at source preparation. The completed result above supplies this
  increment's evidence separately from the earlier five-case pass.

## Remaining boundary

This untraced owned-context cohort provides no traced-guest contract evidence.
The ordinary native observer's earlier Linux detach also remains separate
from Mach observer retirement and any continuous descriptor authority through
the later credential commit. Restricted disposition, selected child lifecycle
and unchanged sudo/plugins remain separate work. Continue through the existing
owners and transaction mechanisms without turning this fixture receipt into a
production authorization flag.
