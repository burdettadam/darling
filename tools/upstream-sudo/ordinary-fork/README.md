# Ordinary CLI fork diagnostic

Request only the `fork` profile of Managed exec validation on Linux 7.3
on `burdettadam/darling` branch `work/sudo-managed-exec`. A push on that
branch can also request it with `[ci ordinary-fork]`. The job requires
the usual CI environment approval. It adds Ubuntu's `busybox-static` and
`cpio` to the existing managed VM dependencies for a minimal initramfs.

The workflow builds the normal CLI from the checked-out pins with
`DARLING_TEST_ORDINARY_FORK_OPERATIONS=ON`. It checks the launcher, both
loader installations, Server and guest inputs in a networkless VM.
The ordinary UID 1000 shell starts four batches of eight children.
The report requires 32 distinct successful waits, Darling shutdown,
guest power-off and QEMU reaping. This tests ordinary fork only.
The selected fork refusal, production sudo provider and managed
replacement qualification remain unchanged.

Run `python3 -I -B tools/upstream-sudo/ordinary-fork/tests.py` for host
receipt controls. Host tests alone cannot produce the guest report.
