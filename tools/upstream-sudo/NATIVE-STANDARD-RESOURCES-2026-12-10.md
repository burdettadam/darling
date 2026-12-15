# Native standard resources — 2026-12-10

This increment adds a checked private null-device resource to selected startup,
retains it through the existing Process lifetime, and shares the native
standard-descriptor installer with the existing startup pipe handoff. Private
exec carriers are kept above standard slots. Restricted startup, selected native
fork and executable privileges remain inactive. Unchanged upstream sudo remains
**NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**; production switches stay off.

## Source cohort

This root checkpoint descends from
`b2fb897bc88b360aea43f48a0aee5b8e0e6686b3` and uses the user forks' existing
`work/sudo-managed-exec` branches.

| Component | Published dependency commit |
| --- | --- |
| darlingserver | `b777af13644abac9572015b83c7a12e75cecfd07` |
| darling-xnu | `88f5f634e3cef71205f17a7313cd0538e4063538` |
| darling-dyld, unchanged | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc, unchanged | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

The published Server and XNU trees match the locally tested candidates. Both
dependency commits use `[skip ci]`.

Exec protocol **5**, startup contract **2** and sealed environment format **ENV1**
are unchanged. This work adds no public Darwin API or new RPC schema.

## Checked resource and existing lifetime

The explicit startup guard can acquire the fixed native null device after the
ordinary native identity transition. `NativeNull` checks the opened object and
access flags, retains one close-on-exec descriptor above slots 0–2, and supplies
owned duplicates from that retained resource. The producer accepts no guest
pathname or caller-supplied descriptor as its source.

The guard, `StartupFilesystem` and the accepted initial Process share that same
owner through their existing handoff. Initial attachment installs the grant in
`ProcessState::startupNull`; it consumes no entry in the 256-entry handle/pipe
table. The new resource is acquired by the candidate after the existing blocking
memory-capture phase. Exact Process, Thread, image and attachment checks remain
the publication boundary. Concurrent and repeated check-ins preserve the
accepted state, and refusal does not consume the pending startup owner.

Successful attachment releases the startup singleton reference. Guard readiness
and retirement release the producer reference. Ordinary exec preserves the
Process filesystem owner; retained operations and descriptor observations keep
their normal reference lifetimes. The dormant development fork path explicitly
refuses propagation of this private startup resource. Legacy startup is
unchanged.

Standard-descriptor observations now distinguish the granted native null node
from an unsupported native object. That classification retains the existing
private owner and does not prove which alias or native standard slot was
supplied. A checked null source is one prerequisite for a later authoritative
slot plan; it does not itself activate that plan or restricted startup.

## Native installation and private carriers

The shared native installer consumes an already-authorized fixed-slot plan. It
opens no pathname and grants no credential or descriptor authority. It checks
the input shape, relocates owned references above standard slots and validates
the complete prepared plan before the first `dup2`. This prevents one installed
alias from overwriting an input needed for another slot. Every supplied owner
is retired on return, including rejected input.

The existing startup pipe receiver uses this helper with its existing pipe and
direction validation. Preparation failure leaves preceding standard slots
unchanged; failure after installation starts remains terminal for that startup
child. The helper does not promise rollback of a partially applied plan or
establish that other native descriptor-table users are quiescent.

The XNU exec caller relocates private executable-image, listener-pipe and
environment carriers above slots 0–2. An owned lifetime duplicate also starts
at descriptor 3. Closed standard slots therefore remain closed at checkout and
native exec instead of being occupied by these private carriers. Duplication
failure retains the original owner for cleanup; the carrier relocation retries
interruption. Borrowed lifetime-descriptor flags and the existing cancellation
and returned-exec-failure paths remain intact.

The optional ordinary-replacement harness now prepares the resource through the
real startup producer, with the relevant inputs bound in its existing exact
source inventory. Focused inventory controls pass as recorded below. This
does not add a guest null-device pathname, restricted execution case or a
replacement qualification claim.

## Validation

All final commands below exited zero. These are focused host controls, a
production Server build and a harness translation-unit compile. No full
guest-core build or current-cohort guest execution is claimed.

| Scope | Result |
| --- | --- |
| Standard-descriptor classification and lifetime | 34 controls passed |
| Existing startup owner and resource retirement | 19 checks passed |
| Shared native standard-descriptor installer | 14 controls passed |
| Existing coordinator and startup producer | 133 checks passed |
| Actual XNU exec caller body | 154 checks, 0 failures |
| Production Server build | Passed |
| Initial Mach-O harness translation-unit compile | Passed with CMake-generated production compile flags |
| Native null inventory observation and refusal | 2 controls passed |
| Existing ordinary receipt and default-profile propagation | 3 controls passed |

The descriptor controls cover real null-device I/O, validation, allocation
cleanup, session separation, unchanged handle capacity, ordinary completion
and final resource lifetime. The startup-owner control uses a real guarded
child and checked null capture, followed by the existing Legacy refusal and
retirement checks; it does not fabricate a protected selected attachment.

The XNU caller controls cover low private-image and listener descriptors,
interrupted relocation, duplication refusal and the inherited lifetime
duplicate. The fixture uses controlled syscall/RPC boundaries and keeps its
selected route disabled. It does not execute the selected Bind RPC or prove
all standard-slot combinations in an actual guest.

The initial Mach-O harness check compiled its actual translation unit with the
production compile flags generated by CMake. It did not link the harness target
or run a guest. Its receipt confirms that compilation did not change the source
and records SHA-256
`a4d2e302c2aa1baff4a096a46df55dae90487ef5944be8d1a8b6330d0f6b2874`.

The inventory checks exercise a real `/proc` observation of the null resource,
canonical metadata and distinct-role refusal. The three existing contract
checks preserve ordinary-replacement receipt validation and default-profile
propagation. These are observer/helper and schema controls; they do not execute
the full protected startup or privileged guest path.

Evidence includes the retained component receipts under
`recovery/restricted-startup-null/` and
`validation/restricted-startup-null/xnu-carriers-first.log` and
`validation/restricted-startup-null/native-server-attempt1.log`. The harness
compile is recorded in `initial-harness-compile-receipt.json` and
`initial-harness-compile-attempt1.log` in that validation directory. The inventory
and propagation logs are `validation/restricted-startup/null-fixture/server-inventory-first.log`
and `validation/restricted-startup/null-fixture/initial-contract-first.log`.
No hosted CI or VM run has been dispatched for this increment. Prior failures
remain preserved.

## Qualification and remaining work

The prior bounded ordinary replacement passed in
[run 48684239372](https://github.com/burdettadam/darling/actions/runs/48684239372),
job 149642713258, at root
`2f610fba0ca9b76748e15c4b5ef58c8e211bcd75`. That result belongs to its exact
earlier source cohort. Neither this resource work nor the preceding host-tested
startup preparation inherits a new guest execution result from it.

Next gates remain:

1. Establish independent authority for actual standard-slot disposition and
   the serialization needed to apply a complete native slot plan.
2. Complete the observer transition required before executable privilege
   changes, preserving the existing ordinary behavior.
3. Validate the next exact matched cohort in the guest, with restricted startup
   requiring its own distinct acceptance evidence.
4. Join selected native fork to child-owned memory and replacement-channel
   lifetime, then complete unchanged sudo/plugin and delivery acceptance.

Installation-authored guest UID/GID/mode remains authoritative. A native device
resource, metadata match or host control does not confer guest privilege.

The preceding checkpoint is retained exactly in
[startup preparation history](CHECKPOINT-HISTORY-THROUGH-STARTUP-PREPARATION.md).
The [current checkpoint](LATEST-CHECKPOINT.md) keeps the qualification scopes
separate. No upstream PR, production activation or change to the sudo ledger
follows from this increment.
