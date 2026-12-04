# Pinned Composefs investigation helper

This executable is an investigation adapter, not a Darling backend or an image
admission API. It calls composefs-rs v0.10.1 at commit
`9e20e108876790b34500e24607a76ff2e5377fc5` for image creation, repository objects,
strict digest selection, mounting and garbage collection. It never implements a
content store or GC algorithm. Guest-policy declarations remain with the Python
fixture; the imported directories are the native projection only.

The crate and upstream declare Rust 1.88 as their minimum; the recorded build
uses Rust 1.100.1 with the committed dependency lockfile:

```sh
cargo build --locked --release --manifest-path tools/upstream-sudo/composefs-backing/probe/Cargo.toml
```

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
| `build REPO TREE_A TREE_B` | Requires a new or empty repository; imports both trees using tracked source hardlinks, secure SHA-256/4096 fs-verity and V1 EROFS; creates refs `a` and `b` |
| `verify REPO DIGEST` | Opens only the expected image digest under explicit secure policy; measures fs-verity parameters and checks the actual image format |
| `mount REPO DIGEST TARGET` | Uses upstream `mount_digest`, hardens its detached view to readonly/nosuid/nodev, verifies attributes, attaches it and closes all userspace repository/image/mount descriptors before reporting success |
| `remove-ref REPO a` or `remove-ref REPO b` | Removes only that named image-ref symlink under the held repository lock, then calls upstream sync; registered `images/DIGEST` accounting stays intact |
| `gc REPO` | Calls upstream GC with no additional roots and returns its counters |
| `object-lock REPO DIGEST` | Makes a nonblocking exclusive-lock attempt on the selected image; reports whether another flock prevented it, then closes its own descriptors |
| `inspect-object PATH` | Measures a regular file's actual fs-verity digest and descriptor; does not read its payload |
| `policy-downgrade REPO DIGEST` | Requires upstream to refuse changing an explicitly secure handle to insecure, then re-verifies the selected image; does not modify files |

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

The source-FD mount path must be observed externally (the harness uses strace).
Upstream has a runtime proc-path compatibility fallback even with compatibility
features disabled. A successful helper exit does not attest which path ran.
The subsequent image-lock and live-GC controls test the actual retained mount
lifetime after this helper's handles have closed.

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
Repository/import/mount APIs are used through their pinned upstream crate;
no upstream implementation is copied into this helper. composefs-rs is
MIT OR Apache-2.0. Direct support dependencies are anyhow (MIT OR Apache-2.0),
libc (MIT OR Apache-2.0), rustix (Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR
MIT), serde_json (MIT OR Apache-2.0), and Tokio (MIT). The lockfile fixes the
transitive dependency graph for the recorded build.
