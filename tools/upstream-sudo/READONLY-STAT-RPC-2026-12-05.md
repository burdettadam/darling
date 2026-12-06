# Authenticated regular-file metadata transport — 5 December 2026

Candidate Server `fe5d626c9a07748803c6d7cc2602d70c005d875f` and XNU `c8a8e2ba315c7420d62d1ca58a2e7f717c877de6` append private regular-file
stat RPC number 134 and capability bit 1024; the existing 133 schemas retain
their previous order. The shared tuple is transported as explicit bounded
scalars, not native structs or guest addresses. Existing writer selection pins
the admitted lease; authority status and the policy projector produce metadata,
then Process/Thread/image/lease publication is rechecked before output.

The guest adapter negotiates the new capability before invoking the appended
call. Both sides share structural validation of required groups, identity,
mode, owner sentinels, nanosecond range and absent-birth fields. The existing
Darwin projector retains its independent width checks. Unbound policy returns
ENODATA; missing birth remains absent. No cursor or flags mutate, no backing
descriptor crosses the interface, and no public routing is activated.

Completed focused native Server and XNU validation with the corrections recorded below. Positive generated reply and
dispatcher controls use the existing controlled transport/backend fixtures;
actual Process controls exercise refusal without selected startup provenance.
The earlier typed-generation reporting tuple remains separate historical
native evidence. Run 47667281830 adds the actual protected selected-image
Server/provider join, but its client is native ELF, not a Mach-O guest.

Protected format-2 reporting policy and selected-image native provider
acceptance are now joined in [run 47667281830](https://github.com/burdettadam/darling/actions/runs/47667281830).
The actual Composefs/Server VM exercises the authenticated regular-file stat
RPC on the selected image and preserves the absent birth-time availability
mask. The device collision check and namespace reservation have explicit
limits documented in
[GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md](GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md).

Still required: actual Mach-O guest provider execution, path/directory and
volume/getattrlist metadata, public stat copyout/routing, sequential delivery
lifetime/cancellation, managed exec/inheritance and unchanged sudo. Do not
change held acknowledgment, production selector, or protected integration/PR
branches. No paid infrastructure, caches, artifacts, or upstream PRs.

## Initial validation and correction

[Server run 47589847808](https://github.com/burdettadam/darling/actions/runs/47589847808) passed the
existing native description, Process and authority regressions but the wire
fixture failed four expectations. The three status assertions used the old
1023 mask; the truncation assertion expected BAD_MESSAGE although the generated
receiver returns COMM_ERROR for a short reply. The full failed decoded log and
receipt are retained under [initial-server](local-evidence/readonly-stat-rpc-2026-12-05/initial-server/).
Server `fc29c53268c02e11755b32c2b25292573508653d` corrects those fixture expectations (including the remaining
dispatcher mask) and restores prior script modes. Production sources are
unchanged from the initial candidate. Only the affected generated protocol
suite is rerun; successful native regressions remain tied to their original
executed root. The XNU candidate remains unchanged.

The [first focused correction run 47590169820](https://github.com/burdettadam/darling/actions/runs/47590169820)
passed all generated schema, protocol, dispatcher, and queue controls. Its
legacy registration fixture did not compile because fortified libc marks
an unchanged acknowledgment write with warn_unused_result. Full evidence is
retained under [wire-correction-1](local-evidence/readonly-stat-rpc-2026-12-05/wire-correction-1/).
Server `0ba642411f666eecd71aee726eb47a6e26b123e9` makes unused-result nonfatal **only** in the legacy
extracted registration fixture; the diagnostic remains visible. The held
acknowledgment implementation and all production files are unchanged.

## Final verified checkpoint

- [Initial Server run 47589847808](https://github.com/burdettadam/darling/actions/runs/47589847808)
  at root `d5c86bbbb236861631851cf1414d223cbe7cb1a0`, Server `fe5d626c9a07748803c6d7cc2602d70c005d875f`, passed 294 descriptions,
  394 Process, 141 authority, 83 records, 2 account, 30 path-bound and 1
  independent resume controls (945 passing native controls), then failed the
  four wire fixture expectations described above. Its failed full job is
  preserved; the passed suites are not represented as a fully successful job.
- [XNU run 47589847797](https://github.com/burdettadam/darling/actions/runs/47589847797)
  at the same initial root passed 39 memory, 190 adapter and 24 projection
  controls (253). It compiles the shared stat contract and generated prototypes
  and tests the dormant adapter with a controlled RPC peer.
- [Final wire run 47590304621](https://github.com/burdettadam/darling/actions/runs/47590304621)
  at root `934e8913b06cbfbefce770bdc33d5ed5d3c640fc`, Server `0ba642411f666eecd71aee726eb47a6e26b123e9`, passed 13 generator
  tests and 625 checks (394 protocol, 7 no-CLOEXEC, 176 dispatch, 24 queue,
  24 registration). The legacy registration fixture still reports the
  unused-result warning, scoped to that fixture; it is not suppressed.
  The Server changes after the initial tested commit are test-only.
  XNU and all production Server contents remain unchanged from the initial
  candidate.

[Evidence directory](local-evidence/readonly-stat-rpc-2026-12-05/) contains
the failed and passing logs and source-bound receipts. The later selected-image
run verifies the private tuple against the actual protected authority and
retained Server Process; it does not execute a Mach-O guest or public stat
wrapper. Capability 1024 indicates implementation support, not public routing.
The RPC transports a private tuple only; the held acknowledgment path remains
unchanged. Unchanged upstream sudo remains NOT_QUALIFIED.
