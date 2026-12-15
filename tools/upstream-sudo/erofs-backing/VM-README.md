# Linux 7.3 EROFS investigation

This is a bounded continuation of the native EROFS backing comparison. It boots a
disposable Linux VM on the existing public GitHub runner and keeps the runner
host kernel unchanged. The same preparation, boot and receipt transport now has
two explicit modes: the original native comparison and the C++ authority join.
The earlier passing comparison remains evidence for its recorded sources only.

The earlier Linux 7.0.0-1020-azure run rejected `FSCONFIG_SET_FD` for the EROFS
`source` parameter with `EINVAL` and `e Non-string source`. Its directory controls
passed, but no mounted EROFS actor or remount comparison ran. Those observations
remain in [the original report](../EROFS-BACKING-RESULTS-2026-12-04.md).

## Fixed environment

The new workflow is `EROFS backing on Linux 7.3`, on
`burdettadam/darling:test/sudo-erofs-linux73`. It uses the existing public
`ubuntu-26.04` runner and `ci-approval` environment. The job has a 30-minute ceiling.
The ordinary controller is bounded to 1,650 seconds, root preparation to 900
seconds, VM execution to 360 seconds, and either native component to 180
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
   workflow/ref, exact checkout commit, eleven shared native source files and
   eight VM source files. All files must equal their committed bytes. Authority
   mode also binds the exact server gitlink and its C++ compilation inputs.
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
5. The wrapper invokes the selected component as native Linux code. Comparison
   mode invokes `native.py`; authority mode invokes `authority.py` and the actual
   compiled C++ consumer described below.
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

The comparison output set is fixed: `guest-report.json`, `native.json`, `native.stderr`,
`sources-before.json`, `sources-after.json`, `tools-before.json`, and
`tools-after.json`. Kernel, base image, payload, source, nonce and invocation
digests join the host and VM receipts. A serial-console message alone cannot
satisfy the result contract.

## C++ authority mode

The test branch push and dispatch default select `authority`. An explicit
dispatch with `investigation=comparison`, or the controller's default
`--mode comparison`, retains the original comparison mode. There is one VM
preparation and boot implementation, with one fixed output set per mode.

Authority mode uses input format 2 with an explicit `mode: authority`; comparison
mode keeps input format 1. Authority mode replaces `native.json` and
`native.stderr` with `authority.json` and `authority.stderr`. The component's
receipt kind is `darling-erofs-authority-native`. A passing comparison receipt
cannot satisfy the authority result contract.

Before compilation, the ordinary controller requires the checked-out server
commit to equal the root repository's gitlink. It inventories the test/build
script, every compiled C/C++ unit, both generation scripts, and every file in the
five header/include roots used by the build. It checks each against the server
commit, rejects added or missing inputs, caps membership at 512 files and bounds
the copied source bytes. The C and C++ driver names, resolved executable hashes
and versions are recorded. The ordinary compiler invokes
`tests/build-erofs-authority.sh`, then runs the actual ordinary-refusal control.
The compiled executable is bounded to 16 MiB and SHA-256 bound to the invocation.
Both source and executable stability are checked before and after execution.
The guest installs the normal C++ and OpenSSL runtime dependencies through the
same authenticated package preparation and records their versions. This does
not attest the complete compiler or shared-library closure.

`authority.py` reuses the real publisher fixture, mount-from-held-image-FD
function, PID/mount namespace supervisor, ordinary-actor observation, same-UID
sibling test and cleanup helpers. Its explicit fixture variant adds absolute and
parent symlinks and makes the existing relative link resolve to the payload.
The comparison fixture's authored inputs remain unchanged by that variant.

After entering the authority PID and private mount namespaces, the supervisor
mounts a fresh procfs view with read-only, nosuid, nodev and noexec flags. Its
mount ID must differ from the inherited outer view, and `/proc/self`,
`/proc/thread-self`, status PID/TGID and NSpid must agree with supervisor PID 1
before the C++ child starts. This satisfies the existing production thread and
namespace checks; those checks are not relaxed. The protocol's legacy
`host_pid` field denotes an **observer proc-visible PID**, shared by the parent,
consumer and sibling in this procfs view, rather than a host-global PID.
Normal procfs unmount must restore the inherited mount ID after child and EROFS
cleanup. Native, guest and host validation require both
`private_proc_verified` and `private_proc_removed` observations.

The C++ consumer uses the real typed EROFS capture while native root and
nondumpable. It closes the borrowed policy/image/root descriptors, permanently
drops native IDs and capabilities, enables no-new-privileges, and constructs the
existing filesystem authority. The root parent independently observes the
ordinary UID/GID/groups/capabilities through procfs before releasing the child.
A same-UID sibling without an inherited backing descriptor must fail all four
direct-path and procfs access attempts. The C++ fixture exercises shared guest
metadata and permission decisions, path resolution and retained open-description
semantics, then retires its references and checks descriptor retirement. The
existing Process/Thread fixture stubs bound the process integration; this is not
a running Darling server or guest process.

A second bounded C++ child deliberately changes its own dumpability only after
the sibling has exited. The authority must refuse without publishing data,
remain withdrawn after dumpability is restored, and retire the retained root.
This is a confinement-loss refusal test; it makes no claim of continuous
confidentiality during the deliberate loss of confinement.

The mounted-root/image relationship comes from the Python mount-from-held-FD
step. The C++ API does not claim that Linux exposes an independent cryptographic
attestation linking those two descriptors. The original policy digest, selected
image digest, actual EROFS object binding and mounted tree are separately checked.
Successful capture and authority reads do not activate production or establish
trusted startup selection.

Ordinary input and receipt controls run with:

```sh
python3 -I -B tools/upstream-sudo/erofs-backing/vm-controls.py
```

They exercise schema and digest refusals, bounded regular-file reads, source-map
confinement, fixture isolation and rejection of a comparison receipt relabeled as
an authority result. They perform no root capture, mount or privilege transition.

## Boundaries retained

The retained source-FD EROFS mount recipe, wrong-digest rejection through that
same recipe, access controls, one retained root FD between lazy operations,
identity checks, exact FID flags, native mapping/execution, normal unmount and
remount comparison are the scope of the original comparison mode. Authority
mode separately tests the production-linked C++ join and reuses the source-FD
mount recipe. There is no path
mount, loop-device fallback, inode-number substitute or privilege relaxation.

A passing run establishes only its explicitly selected native Linux component.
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
