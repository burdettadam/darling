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
