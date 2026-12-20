# Staged installer cutover

`sh prepare-installer.sh /absolute/new-directory` constructs a disposable copy
of the exact pinned installer ef8d5471efaacb3f3c815105387c7ff58bddcac4 and
applies installer-cutover.patch. It keeps the shared CLI/GUI engine and
replaces only its payload-reader source selection with LibarchivePayload and
PayloadHardlinks. XAR adapters, receipt and script logic are unchanged.

The hardlink policy verifies the target was previously installed as a regular
file, checks inode identity, resolves archive-controlled parents using directory
descriptors without following symlinks, handles overwrite using unlinkat/linkat,
and checks the resulting inode. Unlike copying link bodies, this produces actual
filesystem hardlinks. Implicit missing hardlink directories use 0755 subject
to umask. The original installer has other pathname-based file operations; this
helper is not a comprehensive transactional extractor or a guarantee against
hostile concurrent writers. Guest checks must validate the actual file APIs
and permissions before cutover.

The host gate applies the actual installer patch to a disposable pinned source
tree, then builds the copied adapter and filesystem helper. It exercises the
hardlink policy and six ODC/NEWC plain, GZIP and PBZX installation-like cases
with real filesystem inode checks. This does not compile the entire Installer
engine or run scripts/receipts in Darling.

The default installer gitlink and sources remain unchanged. After guest
qualification, publish the source changes to the installer fork, pin both
forks, remove the staging scripts, enable the candidate by default on this
development branch, and run CLI/GUI, XIP, receipt, sudo and inode regressions.
No private Apple code was used.
