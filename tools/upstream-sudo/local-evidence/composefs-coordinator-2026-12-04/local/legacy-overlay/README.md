# Legacy OverlayFS fixture correction

Attempt 2 reached the native VM but stopped before the startup coordinator. Its
normal startup actor produced no protocol records and reported `errno=22` from
the legacy OverlayFS mount. The preserved input is
[attempt-2 native.json](../../attempt-2/guest/native.json); the receipt binds its
bytes and the exact diagnostic.

The fixture had supplied one lower directory and no upper directory. The
[public upstream OverlayFS implementation](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/+/fa2933aac170dd19c6a7f0d7b81a8f537e40915c/fs/overlayfs/super.c)
rejects that combination with `EINVAL`.
[Kernel documentation](https://docs.kernel.org/filesystems/overlayfs.html#multiple-lower-layers)
describes readonly overlays using multiple lower directories, with the leftmost
layer on top.

The C++ fixture now creates a fresh root-owned private `legacy-empty` sibling of
the existing mountpoint and supplies the authored tree followed by that empty
bottom layer. Both paths are derived from held directory descriptors. The
resulting mount must report OverlayFS and readonly, nosuid and nodev flags.
`StartupDirectories` still retains exactly the authored lower and mounted
prefix. All temporary descriptors retire before clone. Existing bounded fixture
cleanup covers the added sibling, so the Python observer and arguments do not
change. The fixture uses no upper or work directory.

## Local verification

`receipt.json` records commands, working directories, exit codes, durations,
source hashes, the rebuilt native consumer hash and log hashes. The actual
Composefs authority consumer compiled successfully, its ordinary-user refusal
checks passed, and `git diff --check` passed. An independent lifecycle/cleanup
review found no blocker.

These local checks did not execute the repaired native mount. That remains for
the next native VM run. Production startup selection, runtime admission and
unchanged-sudo qualification remain disabled. This correction changes only the
C++ investigation fixture and its evidence. No upstream code or restricted Apple
material was copied.
