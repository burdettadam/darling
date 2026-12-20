# Installer infrastructure qualification

This branch follows work/sudo-libarchive-20261220. The installer component
includes work/receipt-file-info-20261220 and the staged native plist write.
No new runtime dependency or external receipt format is introduced.

## Staged receipt milestone

The existing plist is never truncated in place. A complete replacement is
written to a sibling temporary file, synchronized, closed and renamed.
This is per-file atomic publication, not atomic package installation.
The BOM remains separate; directory-entry durability, multi-file recovery,
concurrent installs and arbitrary script effects are not yet covered.

Run the host smoke test after initializing the installer submodule:
`python3 tests/installer-infrastructure/receipt-staging.py`.
The test isolates POSIX helpers rather than exercising CoreFoundation.
Before activation, qualify actual guest installer and pkgutil receipt
serialization (binary plist and XML output), upgrades, failure paths,
BOM ownership lookup, and the existing signed sudo package checks.

## BOM consolidation

The existing bomutils pin c2796cb contains CLI readers/writers but no
standalone library target in its source layout. Do not shell out to parse
lsbom text for internal metadata; first extract a common structured reader,
verify license compatibility and compare against the installer's existing
BOM reader, including multi-leaf, symlinks, modes, owners and malformed input.
Keep native BOM files and their interoperability.

## Transaction management

The existing SQLite submodule is already pinned; investigate using its guest
library for internal durable attempt/phase records rather than replacing
native receipts. A SQLite transaction cannot atomically commit filesystem
writes and arbitrary package scripts. Establish a recovery protocol for
interrupted attempts, serialize writers, and prove idempotent recovery before
changing install or uninstall behavior. Avoid a second source of truth for
pkgutil; any index must be rebuildable from native receipts.

## Merge gate

Do not merge into the sudo swap branch until component pins are synchronized
with the latest validated archive/compression work, the full guest package
regression passes, and existing sudo qualification remains green.

Provenance: existing public Darling installer and bomutils source layout,
standard POSIX filesystem semantics, and synthetic host tests. No private
Apple code was used.
