# Archive consolidation candidate

This directory is a non-production candidate based on the active
`work/libarchive-modernization` branch. The installer gitlink remains
`ef8d5471efaacb3f3c815105387c7ff58bddcac4`. No installer executable or
installation policy is changed. The GitHub integration denied creation of an
installer-fork branch, so the candidate is staged in the parent for review
and migration to the submodule when write access is available.

## Qualification

The decoder uses libarchive's CPIO reader and gzip filter directly, with
bounded input/output buffers and independent temporary-file member Readers.
It adapts symlink targets to the existing installer contract. Hardlinks
are deliberately rejected until Installer supports their representation.
PBZX is not changed. No disk extraction, receipt writes or scripts are run.

With matching installer sources initialized, run:

    sh src/libarchive-xar/payload-candidate/tests/payload-probe.sh

Set CXXFLAGS and LDLIBS to use the pinned libarchive headers and host build.
The initial Linux host run used the pinned 3.8.11 headers and local
libarchive.so.13 (not a pinned 3.8.11 runtime). Four raw/gzip ODC/NEWC
cases passed, including metadata, symlink data, short reads and independent
member reads; two truncated CPIO cases were rejected. Two corrupted gzip
CRC cases were accepted, so the release qualification exits 1 on purpose.
The pinned upstream gzip filter source contains a TODO to verify trailer
length and CRC (archive_read_support_filter_gzip.c, consume_trailer).

## Required before switching

- Verify the exact pinned host and Darwin guest builds.
- Fix or contribute upstream gzip CRC/ISIZE validation; ensure the full
  compressed stream is consumed, including concatenated members and trailers.
  Do not bypass integrity failures or silently switch to the old decoder.
- Qualify PBZX's sequential input and explicit end/error handling, or retain
  its current payload path until a separate migration.
- Qualify hardlinks, file modes/ownership, large members, resource exhaustion,
  malformed headers, filesystem path policy, scripts, receipts and CLI/GUI.
- Move the adapter and tests to the installer fork, pin the commit in the
  parent, and remove the retired source files only after passing the gates.

## Synchronization

Before each development batch, fetch the active parent and merge its changes
into this topic branch; never force-push either shared branch.

    git fetch origin
    git switch work/archive-consolidation
    git merge --no-edit origin/work/libarchive-modernization

Recheck installer and libarchive gitlinks after each merge. Keep the XAR
qualification suite intact and do not merge this candidate into the active
libarchive branch until qualified. No private Apple code was used.
