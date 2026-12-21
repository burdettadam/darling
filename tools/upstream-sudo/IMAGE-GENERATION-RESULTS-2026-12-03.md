# Independent installation generations — 3 December 2026

The standalone installation-generation publisher is implemented. Its **38
focused ordinary controls passed**, including actual copying, namespace and
alias checks, no-replace publication, conservative cleanup, retained earlier
generations, and the production CLI's refusal of the ordinary test context.
The root registration and 75 acceptance controls also passed. **Native-root
publication and runtime admission remain unqualified.**

## Implemented publication contract

The [publisher](../install/publish-image-generation.py) requires an explicit
complete-image envelope in addition to the existing component catalogs and
payload manifest. The envelope supplies the root's guest UID/GID/mode, exact
component selection, complete physical namespace coverage, and regular-file
alias groups. It rejects undeclared objects or ancestors, conflicting aliases,
external hard links, changed inputs, and unsupported types or bounds. Symlink
text remains literal; it is never followed to import a host target.

Each generation receives an independent identifier and new payload inodes.
Only explicitly declared aliases share an inode within that new generation.
The producer verifies the complete copied namespace, data, metadata inputs and
alias topology, synchronizes the objects, and publishes one directory through
`renameat2(RENAME_NOREPLACE)`. It retains previous generations and adds no
current selector, volume migration, garbage collector or install/startup hook.

Intended guest metadata remains separate from the fixed native backing policy.
Production output requires native root ownership, private directories `0700`
and regular files `0600`; guest set-ID or execute bits do not become native mode
bits. A later reviewed backing arrangement must make that protected image
usable by the ordinary server. This publisher does not supply that arrangement.

The actual production entry point requires identity-mapped native root and
protected non-ID-mapped ext-family backing. Ordinary positive controls call a
separate component that always emits development/untrusted generations and
receipts. No test or environment switch manufactures a successful native-root
observation. See the [complete contract](../install/image-generation.md).

## Review findings and preserved evidence

Root review found two defects in the first unpublished implementation. Created
objects were remembered by inode numbers after their descriptors closed, so
cleanup lacked the promised live references. The held input tree also lacked a
final check against its named staging leaf. The correction retains nonwritable
references through verification and cleanup and checks the actual `tree` leaf
immediately before publication. Incomplete pin acquisition preserves pending
output instead of selecting weaker cleanup.

Review then found an error path in the intermediate root-pin constructor: a
failed mount observation leaked its new duplicate descriptor. The constructor
now closes that duplicate on failure. The final receipt distinguishes the
generation container from its image-tree root; both native identities are live
observations, not persistent guest object keys.

The [evidence index](local-evidence/image-generation-2026-12-03/index.json)
retains the original 33-control result, the exact unpublished source snapshots,
all new failure controls and their raw logs:

| Observation | Result and interpretation |
| --- | --- |
| Final source-bound ordinary suite | 38/38, no errors or skips, 0.515 seconds; all four source inputs unchanged |
| Four added ownership/substitution controls on the first unpublished candidate | Four failing contract assertions, no execution errors or skips; not a published Git baseline |
| Same four controls on corrected source | Four passed |
| Independent root constructor discriminator on the exact intermediate source | One actual FD-count failure, demonstrating the duplicate leak |
| Same constructor control on final source | Passed; the original caller descriptor remains open and the duplicate is closed |
| Independent replacement of the named input tree after synchronization | Refused before publication; the detached old tree cannot stand in for the replacement |
| Public native ABI control | Compiled local Linux UAPI sizes, offsets, masks and syscall number; no privileged execution |
| Exact new root CTest registration | One registered test executed successfully in an isolated CMake project, using the actual 38-control driver |
| Updated acceptance controls | 75/75, source hashes unchanged |

The constructor discriminator distinguishes the intermediate leak from the
earlier candidate, which did not yet create that duplicate. The earlier
four-control comparison is a new contract-coverage comparison; it is not a
claim that every row was an old native execution failure.

The isolated registration check executes the actual root `add_test` and
`set_tests_properties` block. It does not establish a complete Darling
configuration or build. Future full compositions require the new
`image_generation_publisher` host name. The focused local runner includes the
new driver and passes Python's `-B` flag explicitly alongside isolated mode.

## Failure handling and remaining dependencies

Before publication, cleanup requires the complete created-object inventory and
live pins. Unknown or substituted objects and incomplete pins leave pending
output intact. Once publication has been attempted, an error retains the output
unselected. An ambiguous rename result is recorded as unknown; a known rename
followed by failed synchronization is recorded as published with an overall
failure. No selector converts either outcome into runtime admission.

The current normal installation still supplies partial catalogs. Complete
authored coverage, a private whole-image staging transaction, actual native-root
publication, backing access, generation-aware startup, fresh-volume admission,
and stopped-volume migration remain required. Power-loss recovery has not been
executed. Protection is under the trusted installation owner's protocol and
does not claim resistance to a native administrator rewriting storage.

The earlier corrected native managed-volume experiment remains **25 passed /
two failed**, including its symlink link-count discrepancy across remount.
This publisher neither changes those requirements nor supplies a new guest
result. Candidate 18 remains the last complete guest execution, and replacement
qualification remains **NOT_QUALIFIED**.
