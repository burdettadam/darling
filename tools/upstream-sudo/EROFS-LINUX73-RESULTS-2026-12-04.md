# EROFS on Linux 7.3: native results and architecture decision

4 December 2026, America/Denver.

**Linux 7.3 removes the observed source-FD mount blocker.** The unchanged native
comparison passed inside an actual Linux `7.3.7-070307-generic` VM, including
read-only enforcement, lazy access after privilege drop, object identity and
same-image remount stability. The corrected final workflow passed end to end at
source `042f41aaa3efb138af79e00f5f6c2186aa96f6be`, including preparation,
guest validation, exact output recovery and host stability checks. Both earlier
harness failures remain preserved as failed attempts.

This continues the [Linux 7.0 investigation](EROFS-BACKING-RESULTS-2026-12-04.md)
under the same [architecture boundaries](ARCHITECTURE-BOUNDARIES-2026-12-04.md).
The user explicitly authorized the Linux 7.3 continuation. No runtime, server,
archive installer or production activation implementation changed. Unchanged
upstream sudo remains **NOT_QUALIFIED**.

## Exact attempts

| Attempt | Source | Hosted run / job | Observed result |
| --- | --- | --- | --- |
| 1 | `0d7091e8b7ee8b492b8ce0db78b78a146d4b87a6` | [47317694671](https://github.com/burdettadam/darling/actions/runs/47317694671), job `144988826593` | Blocked before preparation/boot. Signatures and all three download hashes passed, but host inspection extracted only the kernel image package; the configuration was in the matching modules package. |
| 2 | `3dfb720d459a9b390d83e58a430fb35590d5c7d4` | [47318035059](https://github.com/burdettadam/darling/actions/runs/47318035059), job `144990011759` | VM boot and native comparison passed. Guest wrapper and workflow failed because inherited umask `0000` created native outputs with mode `0666`, which the wrapper correctly refused. |
| 3 | `042f41aaa3efb138af79e00f5f6c2186aa96f6be` | [47318980355](https://github.com/burdettadam/darling/actions/runs/47318980355), job `144993237889` | Workflow, host controller, preparation, guest wrapper and native comparison all passed. |

All attempts are retained in the [evidence directory](local-evidence/erofs-linux73-2026-12-04/README.md).
The original eleven native inputs are byte-identical to the diagnostic Linux 7.0
source. Their common source digest is
`1a2114987571c8642f5d1784aa3caa1027d937decd30bbdd70fe0604d0090098`.
The seven VM recipe files have their own separate source map and digest.

The package fix extracts the same pinned image/modules pair for ordinary host
inspection that the root preparation helper already used. The result-file fix
sets umask `0077` only around the existing native launch and restores it in
`finally`. The native fixture keeps its explicit modes through its existing
`fchmod`/`chmod` operations. A focused ordinary-user check verified `0600`
outputs, exact output bytes and umask restoration on success and launch error.
The host diagnostic correction retains already-bound native observations even
if a later validation gate fails; none of the passing conditions is relaxed.

## Environment actually exercised

The existing public `ubuntu-26.04` runner still boots Linux
`7.0.0-1020-azure`. It supplied KVM to an ordinary-user QEMU process. The test VM
used two virtual CPUs, 2 GiB RAM and a disposable overlay over a 4 GiB ext4 root
disk. No guest network interface or host-folder share was attached during the
test. The existing `ci-approval` environment was used; no new host or paid
infrastructure was provisioned.

The kernel and modules came from Canonical's pinned mainline 7.3.7 build
`070307.202611301251`; the base system was the pinned Ubuntu 26.04 cloud root
archive dated 2026-11-08. The committed artifact SHA-256 values and full public
signing-key fingerprints are in [vm-kernel.json](erofs-backing/vm-kernel.json).
Both signed checksum manifests and all artifact hashes passed in the actual
jobs. Root preparation independently rechecked the artifact hashes.

Additional guest tools came from authenticated Ubuntu apt repositories,
including fixed `erofs-utils=1.9.1-1`; exact package versions and preparation
commands are recorded. This is environment provenance, not a reproducible
root-filesystem claim. The inert executable was compiled by the **host** gcc,
and its exact bytes were bound into the guest invocation. The guest compiler
inventory is not substituted for that host compilation record.

The observed guest kernel image hash was
`a5653e5194a2870f42e66d7dfb04451c6d966655f955ab119ef3c62272fbabf4`;
the copied configuration hash was
`79224b18198b667f7b1b3a611d0c12ad39b60e20435df4c21ab854225d5964a0`.
The configuration included `CONFIG_EROFS_FS=m` and
`CONFIG_EROFS_FS_BACKED_BY_FILE=y`. The wrapper checked the actual uname and
descriptor-bound ext4 mount for `/root`. Copied configuration is recorded as
artifact provenance, not running-kernel cryptographic attestation.

```mermaid
flowchart TB
    A["Existing public runner: Linux 7.0"] --> B["Pinned kernel and authenticated rootfs"]
    A --> C["Exact source and inert payload"]
    B --> D["Disposable ext4 VM: Linux 7.3.7"]
    C --> D
    D --> E["Unchanged native EROFS comparison"]
    D --> F["Protected result files"]
    E --> F
    F --> G["Offline extraction and digest checks"]
```

## Native result

The decisive operation was the original call:

    fsconfig(context, FSCONFIG_SET_FD, "source", NULL, image_fd)

On Linux 7.0 it returned `EINVAL` / `Non-string source` before any EROFS mount.
On Linux 7.3 the same fixed recipe mounted the verified, already-open image FD.
The mount record and filesystem magic identified actual EROFS, with
`ro,nosuid,nodev`. A root write attempt returned `EROFS` (30). There was no loop
device, pathname-source fallback, alternate handle request or inode substitute.

| Case | Access and lifetime result | Identity / isolation result |
| --- | --- | --- |
| Strict private published directory | Preopened read passed; lazy open refused with `EACCES`, as expected. It retained a root FD and one control-file FD. | Native root reacquisition and all four sibling access attempts refused. |
| Separate readable directory projection | Lazy sampled reads, data/executable mappings and inert Linux exec passed with one retained root directory FD between operations. It is not a read-only filesystem. | Ten paths formed nine FID groups; explicit hardlink pair preserved; equal-content independent file stayed distinct; reopen identities stable. All four sibling attempts refused. |
| EROFS image of that projection | The same access/mapping/exec behavior passed with one retained root directory FD, now on an actual read-only filesystem. | The same ten-path/nine-group alias topology and stable reopen identities passed. All four sibling attempts refused. |
| EROFS remount of the same held image | Normal unmount and remount completed. This case repeated identity checks; it did not repeat lazy data reads or execution. | All ten object identities matched the preceding EROFS mount. |

The projection and EROFS cases each completed 33 partial-read samples, for 66
in total. The three identity-bearing cases made 60 successful FID observations
across ten objects and close/reopen pairs. The required request remained
`AT_EMPTY_PATH | AT_HANDLE_FID` (4608). FIDs established identity only; no
open-by-handle access was performed.

Actors and independently inspected same-UID siblings had native real,
effective, saved and filesystem UID/GID 1001, supplementary group 1001, zero
effective/permitted/inheritable/ambient capabilities, `NoNewPrivs=1`, and
dumpability disabled. The capability bounding set remained nonzero. All twelve
ordinary-sibling direct/proc access probes across the three access cases
returned `EACCES` (13).

The wrong-digest control refused before mounting through the same common
verification-and-mount function, with unchanged mount information. The held
image's bytes/stat identity remained stable across the comparison. Native
descriptor retirement, child and namespace reaping, normal mount removal,
private fixture removal and unchanged native outer mounts passed.

## Receipt integrity and limits

The final run's exact native stdout is 34,354 bytes with SHA-256
`179ce93bc09eeeef20c23f05c21866664c16a6c2f3ed0e6a95fdfc726fab5caa`.
All seven extracted guest files reconcile with the host transport hashes; native
stdout/stderr also reconcile with the guest receipt. Native stdout and stderr
were created with mode `0600`. All 18 source hashes match the exact tested
commit, and host/guest before-after source and tool inventories agree.

The final VM recipe digest is
`2fc87fd77cfa2346f1ffdc5adcf01a708d4eaead2ec457b8a4c4cc5b2ba51d18`.
The source-bound nonce, whole-input digest, payload hash, kernel image/config
hashes and observed kernel agree across the host and guest receipts. Preparation
removed its staging root and mounts. The native probe removed its fixture and
mount and reaped its children/namespace; the guest independently checked those
receipts. QEMU exited zero and was reaped. The host separately observed unchanged
mounts and unchanged base/kernel/initramfs/config artifacts. These are distinct
host and VM cleanup observations.

The final EROFS image hash is
`a72f5e1f1fb1ac73058567f19e58db20fe59af5d4bcb6f02195860743401c995`.
Its UUID includes the invocation identity; a different attempt need not produce
the same image. No source-bound probe or VM recipe input changed after the final
run. The results checkpoint adds only documentation and compact evidence.

Attempt 2's exact native stdout hash is
`8493c64646792c1debda2a92e4222c88c7a27f813cd9f0b3505c00ec0d34176f`.
It matches the guest receipt and the host's offline extraction receipt. All
seven extracted files reconcile with their recorded sizes and hashes; native
stderr is empty. Independent review checked the native result and all wider
qualification flags. The failed wrapper's host source/tool/mount booleans were
left at their initial values because later checks were not reached; they are
not evidence of observed instability. Its initial host `native_launched=false`
also reflects that diagnostic ordering, not absence of the independently
preserved native execution.

Forced VM poweroff can leave committed ext4 metadata in the journal. The host
replayed only the journal on a disposable converted raw copy, as an ordinary
user, before fixed-file debugfs extraction. It never mounted guest content.
Journal replay is result transport, not whole-filesystem consistency or
power-loss qualification. The original overlay was left unchanged by replay.

Full retrieved job logs are preserved compressed alongside the compact
structured receipts. Command progress output containing carriage returns can
change byte representation in GitHub's text logs; those differences are marked
in retrieval receipts. Native JSON/stderr and extracted structured files have
their own exact reconciled hashes. No masked or missing text was reconstructed.

## Development decision

1. **Advance EROFS to the next immutable-backing prototype.** The native test
   now supports its intended source-FD, one-root-FD lazy-access and same-image
   identity profile. Keep the directory control for comparison. There is no
   performance benchmark or general kernel-support claim here.
2. **Keep libarchive for archive mechanics.** EROFS supplies mounted immutable
   backing; it does not replace producer selection, archive ingestion or the
   shared installation adapter. This investigation changes none of those.
3. **Make supported capability an explicit boundary.** A production profile
   must test the exact source-FD and FID requirements on its supported kernel.
   A version string or generic file-backed EROFS flag is insufficient; a vendor
   backport may differ. [Canonical's diagnostic mainline kernel](https://canonical-kernel-docs.readthedocs-hosted.com/reference/mainline-builds/) is a test input,
   not a production support decision.
4. **Join the existing shared authority next.** Bind image identity, explicit
   guest policy, native objects and hardlink groups before the narrow guest
   open/read/exec path uses this backing. Reuse the current authority, resolver
   and open-description layers, including their retained-grant lifetime rules.
5. **Keep remaining qualifications separate.** Trusted selection and startup
   confinement, actual Darwin execution, guest-root/saved-ID behavior and
   unchanged upstream sudo need their own real joins and evidence. The existing
   OverlayFS profile does not automatically qualify EROFS lower identity,
   writable upper permissions, copy-up or replacement.

```mermaid
flowchart TB
    A["Native-readable EROFS objects"] --> C["Image-to-object binding"]
    B["Authenticated guest UID, GID and mode"] --> C
    C -. "next implementation" .-> D["Shared filesystem authority"]
    E["Authenticated guest credentials"] --> D
    D -. "later guest evidence" .-> F["Guest open, read and exec"]
    D -. "deny by guest policy" .-> G["Guest mode-zero access refused"]
```

The native fixture intentionally reads a file whose authored guest mode is
`0000`; the separate native projection is `0444`. The future guest permission
engine must refuse the corresponding unauthorized guest open. Successful native
mapping or execution is not a guest set-ID transition.

All ten wider fields remain false: runtime admission, guest execution,
guest-root authority, production backing, trusted selection, OverlayFS copy-up,
package lifecycle, migration, power-loss recovery and continuous integrity.
The fixed repeated image builds establish only within-invocation byte identity.
They do not establish distribution trust, resistance to privileged backing
writes, cross-host reproducibility or performance.
