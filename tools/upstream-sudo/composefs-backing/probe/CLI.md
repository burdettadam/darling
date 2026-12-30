# Pinned Composefs investigation helper

This executable is an investigation adapter, not a Darling backend or an image
admission API. It calls composefs-rs v0.10.1 at commit
`9e20e108876790b34500e24607a76ff2e5377fc5`, with the bounded
[source-FD requirement patch](../patches/composefs-source-fd.patch), for image creation, repository objects,
strict digest selection, mounting and garbage collection. It never implements a
content store or GC algorithm. Guest-policy declarations remain with the Python
fixture; the imported directories are the native projection only.

The crate and upstream declare Rust 1.88 as their minimum; the recorded build
uses Rust 1.100.1 with the committed dependency lockfile. The `vm-run.py` build
stages the exact upstream Git tree, verifies the patch contract, applies the patch,
and verifies the resulting tree before passing explicit Cargo path overrides.
The two path packages are therefore recorded without a Git `source` in Cargo's
lockfile; the build receipt binds them to the upstream commit, patch and exact
prepared tree. All registry dependencies retain their committed checksums.

After that checked preparation, the equivalent Cargo invocation is:

```sh
cargo build --locked --release --bin composefs-probe \
  --config 'patch."https://github.com/composefs/composefs-rs".composefs.path="/absolute/prepared-composefs/crates/composefs"' \
  --config 'patch."https://github.com/composefs/composefs-rs".composefs-ioctls.path="/absolute/prepared-composefs/crates/composefs-ioctls"' \
  --manifest-path tools/upstream-sudo/composefs-backing/probe/Cargo.toml
```

An unpatched dependency cannot compile this helper's required API. Cargo's path
override alone is not provenance verification; use the checked build for evidence.

The crate also builds the separate [fixed mount helper](MOUNT-HELPER.md),
`darling-composefs-mount`. It shares strict repository/image/mount primitives in
`src/lib.rs`; the investigation CLI retains import, named-ref and GC commands.
Select the investigation binary explicitly as above because the fixed helper
requires static GNU linkage and accepts a different, descriptor-based protocol.

No optional Composefs features are enabled. In particular, `pre-6.15`, `rhel9`,
Varlink, FUSE, OCI and boot integrations are absent. The investigation supports
Linux x86-64 only. OpenSSL development files and pkg-config are needed to build
the upstream dependency; record and package actual runtime dependencies from
`ldd` rather than assuming static linkage.

Every invocation emits exactly one JSON object to stdout. Success has
`schema: 1`, `ok: true`, and `command`; errors have `ok: false`, `command`,
`error` and an optional native `errno`, and exit with status 2. Upstream kernel
diagnostics may appear on stderr. Success exits with status 0.

All path arguments must be absolute. The caller owns private path ancestry,
the mount namespace, target preparation, process confinement and cleanup.

| Command | Result and effects |
| --- | --- |
| `profile` (also `info` or `--version`) | Pinned revision, disabled compatibility features and required profile; performs no native probe |
| `import-projection REPO TREE` | Imports a single offline EROFS projection into a new development repository and verifies the image and external objects after reopening |
| `build REPO TREE_A TREE_B` | Requires a new or empty repository; imports both trees using tracked source hardlinks, secure SHA-256/4096 fs-verity and V1 EROFS; creates refs `a` and `b` |
| `verify REPO DIGEST` | Opens only the expected image digest under explicit secure policy; measures fs-verity parameters and checks the actual image format |
| `mount REPO DIGEST TARGET` | Requires upstream `mount_digest` to accept the original EROFS image FD without loop-device or proc-path fallback, hardens its detached view to readonly/nosuid/nodev, verifies attributes, attaches it and closes all userspace repository/image/mount descriptors before reporting success |
| `remove-ref REPO a` or `remove-ref REPO b` | Removes only that named image-ref symlink under the held repository lock, then calls upstream sync; registered `images/DIGEST` accounting stays intact |
| `gc REPO` | Calls upstream GC with no additional roots and returns its counters |
| `object-lock REPO DIGEST` | Makes a nonblocking exclusive-lock attempt on the selected image; reports whether another flock prevented it, then closes its own descriptors |
| `inspect-object PATH` | Measures a regular file's actual fs-verity digest and descriptor; does not read its payload |
| `policy-downgrade REPO DIGEST` | Requires upstream to refuse changing an explicitly secure handle to insecure, then re-verifies the selected image; does not modify files |

## Offline CLI projection

Run `composefs-probe import-projection REPO TREE` as an ordinary user with
matching real and effective IDs. Use a fresh destination beneath a private
directory on an fs-verity capable filesystem. The source must be the root
of the checked EROFS projection mounted read-only with `nosuid,nodev` in
an isolated namespace with no nested mounts. The caller supplies and keeps
the mount and directory ancestry stable.

Build the projection using the [complete CLI stage](../../../install/complete-image-envelope.md).
Compare the extracted tree against that stage with `verify-image-projection.py`
and verify the same EROFS bytes before importing. Keep the stage envelope,
generation manifest and their digests with the image receipt. The importer
does not validate the installer's declarations or select a guest owner.

The importer commits one V1 image under the `projection` reference, closes
the writer and reopens the repository with verification required. It checks
the image and opens each distinct external object by its recorded digest.
The receipt gives the verified count, bounded by the publisher's 16,384
installation entries. The two-image comparison retains its separate
4,096-entry repository inventory limit. Failure can leave an incomplete
repository. Preserve it for inspection and retry with a new destination.

The output is untrusted development data. It carries no permission to
mount, select or activate the image in Darling.

## Comparison receipts

`build` returns `images.a` and `images.b`. Each includes the image `digest`,
`ref`, absolute `object_path`, `size`, measured `verity`, actual `format`, and
`objects: [{digest, path, size}]` for external payload objects. Object paths use
the upstream hash-value pathname API. The payload listing uses metadata only;
it does not preopen or read payloads for later native actors. Image validation
reads the EROFS metadata image, not external payloads.

`storage_after_a` and `storage_after_b` contain `logical_bytes` and `files`
counted across regular-file names, and `allocated_bytes`/`unique_files` counted
once per native inode. They include repository metadata and images; symlinks and
directory allocation are excluded. These are observed filesystem counters,
not a claim of device-level deduplication. Timings are helper wall time.

The required fs-verity parameters are measured from the kernel descriptor:
version 1, SHA-256, 4096-byte blocks and no salt. Expected fs-verity digests are
distinct from raw whole-file SHA-256. The repository policy is set explicitly
on every opening; mutable `meta.json` cannot select an insecure policy.

Every mount requests `MountOptions::set_require_erofs_source_fd(true)`. If the
kernel rejects the EROFS `FSCONFIG_SET_FD` source, its original error is returned
before filesystem creation, attachment or a proc-path retry. The option is
strictly about EROFS; this helper separately excludes the upstream compatibility
features which permit pathname handling for OverlayFS. The profile and successful
mount receipts declare `erofs_source_fd_required: true` and
`proc_source_fallback: false`. There is no command to opt out.

The bounded patch adds an opt-in upstream mount policy, preserving the public
`erofs_mount` compatibility default and other callers' default `MountOptions`.
Strict mode uses the original image FD instead of converting it to a loop device,
preserves source-FD failure diagnostics and errno, and leaves source lifetime and
GC implementation in Composefs. The harness still observes the native syscall
path independently and injects rejected source-FD calls. Image-lock and live-GC
controls test the actual retained mount lifetime after helper handles close.
These are component checks. The investigation executable remains separate from
the fixed mount helper and from trusted image selection. The dedicated helper's
native error controls call its descriptor ABI and validate its exact bounded
record; successful coordinator lifecycle cases call the same dedicated binary.

Negative controls operate on separate disposable repositories. They may replace
an image with a different verified image, remove a payload, replace a payload
with an unverified same-byte file or a different verified object, or replace
metadata/image files with unverified same-byte copies. They use the same strict
commands; there is no insecure build or mount mode. Copying `meta.json` to a new
unverified inode exercises auto-detected policy downgrade, while explicit policy
still requires image and content verity.

The small native adapter only wraps Linux `mount_setattr` and reads the public
fs-verity descriptor for observations. Source: Linux UAPI `linux/mount.h` and
`linux/fsverity.h`, and https://docs.kernel.org/filesystems/fsverity.html.
Repository/import/mount APIs are used through their pinned upstream crate and
the attributed mount-policy patch; no repository or mount implementation is
duplicated in this helper. composefs-rs is MIT OR Apache-2.0. Its MIT licence
is retained at [LICENSE-MIT.composefs](../patches/LICENSE-MIT.composefs), with
provenance in the repository's [third-party notices](../../../../THIRD-PARTY-NOTICES.md).
Direct support dependencies are anyhow (MIT OR Apache-2.0),
libc (MIT OR Apache-2.0), rustix (Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR
MIT), serde_json (MIT OR Apache-2.0), and Tokio (MIT). The lockfile fixes the
transitive dependency graph for the recorded build.

## Supervisor installation preflight

The optional Linux supervisor build can verify the selected backing objects
before opening its listeners. In the same isolated checkout prepared by
`dependency.stage`, use the config from `dependency.cargo_config` and the
committed lockfile. From the probe directory run

```sh
cargo rustc --locked --release --lib --features installation-preflight \
    --config "$COMPOSEFS_PATCH_CONFIG" --crate-type staticlib
```

Pass the absolute path to the resulting `release/libcomposefs_probe.a` as
`-DDSERVER_COMPOSEFS_PREFLIGHT_LIBRARY=...` when configuring the supervisor.
The default build omits this step. The archive reads the measured image by
descriptor and returns only its referenced object digests. The service checks
ownership, fs-verity and readability before readiness. Its 60-second budget is
checked between operations. The systemd startup timeout still applies.
Enrollment repeats the full generation checks under the existing request
deadline. No authorization or writable state is cached.
