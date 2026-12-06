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

Pending focused native Server and XNU validation. Positive generated reply and
dispatcher controls use the existing controlled transport/backend fixtures;
actual Process controls exercise refusal without selected startup provenance.
The previously verified typed-generation reporting tuple is a separate native
result, not an end-to-end selected Mach-O stat operation.

Still required: protected startup reporting policy and collision-free device
assignment, actual provider/selected-image acceptance, path/directory and
volume/getattrlist reporting, public copyout and routing, sequential delivery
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
