# Native EROFS backing investigation

This fixed experiment compares three native access strategies over the same
explicitly authored guest fixture:

1. The real production publisher's private root-owned directories and files.
2. A separate native projection behind a root-owned private ancestor:
   directories 0555, data 0444, and only the declared inert native executable
   files 0555. Native ownership stays 0:0.
3. An uncompressed EROFS image of that second projection, mounted using a
   previously opened and verified image descriptor.

The second control separates the effects of native permissions from those of
the image filesystem. Guest UID/GID/mode values never select native ownership
or privileges. The production publisher and protected reader remain unchanged.
They retain their existing ext4 and private-permission requirements.

## Scope

The fixture uses the actual complete-image envelope and production publisher.
It includes an explicit regular-file alias pair, an equal-content independent
file, a literal symlink, a guest mode-zero file and a bounded partial-read file.
The extra native executable is an inert Linux fixture compiled from payload.c.
It is not a guest executable and cannot qualify Darwin exec or upstream sudo.

The mounted comparison observes post-drop lazy reads, native identity-only
file handles, alias topology, memory mapping, read-only write refusal,
descriptor lifetime, and direct-path/proc-fd denial to a sibling with the same
ordinary native identity. The sibling has no retained backing capability.
Executable use occurs in a separate child that closes private directory
capabilities before exec. The payload itself refuses inherited descriptors.
The full object-identity partition is checked after lazy close/reopen and after
one normal unmount/remount of the same held image. This is not a machine-reboot
or writable-upper result.

The experiment's ordinary actors explicitly use no_new_privileges=1, zero
active capabilities and non-dumpability. The earlier C++ protected-reader
capture used no_new_privileges=0. This comparison does not change that
production policy or inherit the earlier factory proof.

EROFS creates new native objects. The original published generation's native
identity bindings do not become bindings to the image merely because its bytes
were used as the input. A new image's digest and policy binding are recorded
for the investigation, not admitted as a production generation.

No live startup selector, guest authority attachment, OverlayFS copy-up,
package lifecycle, migration or crash-recovery behavior is activated.
The existing indexed-FID OverlayFS result and its exact options remain
unchanged. The readable immutable projection is not claimed to qualify a
writable upper: native write permissions and copy-up need a separate join.

The image is protected against the ordinary fixture actors, checked before
mounting, and rechecked after use. There is no fs-verity/dm-verity or signed
update integration here, so this is not a continuous integrity or
authenticated-delivery result.

## Execution

The only native job is on the public burdettadam/darling fork, branch
test/sudo-erofs-backing, through the existing ci-approval environment.
It uses the existing public Ubuntu 26.04 runner and a fixed source commit.
No paid infrastructure, guest build, extra service or upstream PR is needed.

    python3 -I -B tools/upstream-sudo/erofs-backing/run.py \
        --work "$RUNNER_TEMP/erofs-backing-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"

The ordinary controller verifies the exact committed source, inventories tools,
builds the inert executable, and invokes one bounded native-root child. The
native child uses a private mount namespace and explicit child lifetimes.
Source, tools, image identity, mount observations, native credentials and
cleanup are preserved in compact JSON. An unavailable fixed mount feature
is an observed limitation; no loopback or alternate profile is substituted.
Mount failures include the named API stage and bounded filesystem-context
diagnostics. The running kernel's EROFS configuration is inventoried when its
boot configuration is readable. Formatter help receipts retain its hash and
only the worker-option lines used by this fixture.

Local compilation and ordinary launch refusal are preparation controls only.
Only an actual mounted native run can establish the backing observations.
All wider qualification fields remain false even when this experiment passes.

## Public sources and reuse

- Linux EROFS documentation, including file-backed sources:
  https://docs.kernel.org/filesystems/erofs.html
- Linux mount API:
  https://docs.kernel.org/filesystems/mount_api.html
- Linux OverlayFS identity, native permissions and lower-generation limits:
  https://docs.kernel.org/filesystems/overlayfs.html
- erofs-utils formatter and license:
  https://github.com/erofs/erofs-utils/tree/v1.9.1
- Existing project mechanisms: image-generation-native/native.py and spec.py,
  complete-image-envelope.py, publish-image-generation.py, and
  guest-metadata-payloads.py.

The distro erofs-utils package is an investigation tool, not a newly linked
Darling runtime dependency. Its ordinary tool sources use GPL-2.0-or-later;
the upstream license also offers most library/header files under Apache-2.0.
This experiment invokes the tools and does not copy their implementations.
No Apple implementation or restricted source informs this work.
