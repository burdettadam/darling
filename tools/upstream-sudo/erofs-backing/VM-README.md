# Linux 7.3 EROFS investigation

This is a bounded continuation of the native EROFS backing comparison. It changes
the kernel on which the existing probe runs by booting a disposable Linux VM on
the existing public GitHub runner. It does not change the runner host kernel or
the existing eleven-file native probe profile.

The earlier Linux 7.0.0-1020-azure run rejected `FSCONFIG_SET_FD` for the EROFS
`source` parameter with `EINVAL` and `e Non-string source`. Its directory controls
passed, but no mounted EROFS actor or remount comparison ran. Those observations
remain in [the original report](../EROFS-BACKING-RESULTS-2026-12-04.md).

## Fixed environment

The new workflow is `EROFS backing on Linux 7.3`, on
`burdettadam/darling:test/sudo-erofs-linux73`. It uses the existing public
`ubuntu-26.04` runner and `ci-approval` environment. The job has a 30-minute ceiling.
The ordinary controller is bounded to 1,650 seconds, root preparation to 900
seconds, VM execution to 360 seconds, and the unchanged native probe to 180
seconds. The VM uses KVM, two virtual CPUs and 2 GiB RAM. An unavailable KVM device
is a blocker; there is no silent accelerator or mount-recipe fallback.

[vm-kernel.json](vm-kernel.json) pins Ubuntu's Linux **7.3.7-070307-generic**
mainline image and matching modules, plus the Ubuntu 26.04 root filesystem image
dated 2026-11-08. Before root extraction, the ordinary controller checks each
artifact against both its committed SHA-256 and its upstream signed checksum
manifest. Public signing keys must match their full pinned primary fingerprints.
The root helper independently checks the three artifact hashes again.

The base root filesystem is pinned; packages installed into it come from its
authenticated Ubuntu apt repositories. Their exact package inventory, commands
and preparation output are recorded. This is an observed environment, not a
claim that apt selection or the resulting root filesystem is reproducible. The
inert native executable is compiled by the **host** gcc and its bytes are bound
into the VM invocation; the guest compiler inventory does not describe that
compilation.

The external Linux and Ubuntu packages are test inputs, and QEMU and e2fsprogs
are invoked tools. No implementation from those projects is copied into Darling,
and no VM, root filesystem, kernel or package binary is added to the repository.
Canonical describes mainline builds as diagnostic builds, not supported
production kernels; this pin is an investigation input.

## Execution and evidence

1. `vm-run.py` runs as the ordinary runner user. It verifies the public-fork
   workflow/ref, exact checkout commit, original eleven source files and separate
   seven VM source files. All files must equal their committed bytes.
2. `vm-prepare.py` runs as actual root in private mount and PID namespaces. It
   prepares the trusted root filesystem, matching modules and dracut initramfs,
   copies only the bound source files and payload, and builds a sparse 4 GiB ext4
   image. Normal unmounts and removal of the temporary root tree are required.
   The outer unshare lifetime is tied to its PID-namespace child.
3. Ordinary-user QEMU boots the pinned kernel and initramfs with an explicit
   nonce and SHA-256 of the complete invocation. It uses a writable qcow2 overlay
   over the read-only base image. The VM has **no network interface and no shared
   host folders**. Network access exists only during preparation.
4. `vm-init.sh` mounts proc/sys/dev as needed, establishes the disposable private
   root fixture, and invokes `vm-guest.py`. The wrapper requires actual root
   identities, complete UID/GID maps, the exact observed 7.3 release, a writable
   ext4 `/root`, bound source/payload bytes, and the expected kernel artifacts.
   The copied kernel configuration is artifact provenance, not cryptographic
   attestation of the running kernel.
5. The wrapper invokes the existing `native.py` unchanged, as native Linux code.
   Actor UID/GID are fixed to 1001. Source/tool stability, invocation bindings,
   exact native stdout/stderr hashes and native cleanup observations are required.
   Native `outer_mounts_unchanged` refers to the VM namespace; the host controller
   records its own separate host mount comparison.
6. After QEMU exits, the ordinary controller materializes a disposable raw disk
   copy and asks e2fsck to replay only its journal. This compensates for the
   forced-poweroff transport; it is not a whole-filesystem consistency test.
   It uses debugfs to inspect and extract only seven fixed regular output files,
   with length, owner and link-count bounds. The host never mounts guest content.
   It verifies the exact output bytes against the guest receipt and the original
   invocation, then rechecks the read-only base/boot artifacts and source/tools.

The workflow prints structured host/preparation/guest/native receipts, exact
native outputs, before/after source and tool inventories, bounded command logs,
and a bounded serial-console tail. Missing outputs and preparation, boot or
native failures remain failures. The disposable images stay in the ephemeral
runner; they are not published as repository or Actions artifacts.

The guest output set is fixed: `guest-report.json`, `native.json`, `native.stderr`,
`sources-before.json`, `sources-after.json`, `tools-before.json`, and
`tools-after.json`. Kernel, base image, payload, source, nonce and invocation
digests join the host and VM receipts. A serial-console message alone cannot
satisfy the result contract.

## Boundaries retained

The retained source-FD EROFS mount recipe, wrong-digest rejection through that
same recipe, access controls, one retained root FD between lazy operations,
identity checks, exact FID flags, native mapping/execution, normal unmount and
remount comparison all come from the unchanged native probe. There is no path
mount, loop-device fallback, inode-number substitute or privilege relaxation.

A passing run establishes only the recorded native Linux backing comparison.
It does not admit a package into production or qualify Darling guest execution,
guest-root authority, sudo, trusted generation selection, OverlayFS copy-up,
package lifecycle, migration, power-loss recovery or continuous integrity.
All ten existing wider-qualification fields must remain explicitly false.

## Primary upstream references

- [Linux 7.3 EROFS merge](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/+/8f421dfec2347c67f5f8c261fbfdee407ac5e20f)
- [Canonical mainline builds and signing fingerprint](https://canonical-kernel-docs.readthedocs-hosted.com/reference/mainline-builds/)
- [Pinned mainline artifacts](https://kernel.ubuntu.com/mainline/v7.3.7/amd64/)
- [Ubuntu image checksum verification](https://ubuntu.com/docs/public-images/public-images-how-to/verify-image-checksum/)
- [Pinned Ubuntu root filesystem](https://cloud-images.ubuntu.com/resolute/20261108/)
- [QEMU direct Linux boot](https://www.qemu.org/docs/master/system/linuxboot.html)
- [dracut kernel command line](https://dracut-ng.github.io/dracut/man/dracut.cmdline.7.html)
- [e2fsck journal-only semantics](https://github.com/tytso/e2fsprogs/blob/master/e2fsck/e2fsck.8.in)

Implementation and local refusal checks are not native execution evidence.
Append the actual hosted run and its result to the project checkpoint after it
completes; do not infer success from the availability of Linux 7.3 artifacts.
