# Composefs authority and native capture/drop results

4 December 2026, America/Denver. **Unchanged upstream sudo remains
NOT_QUALIFIED.** This report records the recovered authority component, the
subsequent capture/drop implementation and their separate passing Linux runs.
Production backing and guest syscall routing remain inactive.

## Recovered interrupted work

The conversation ended after the reuse audit at root
`a0f156ca640bf63c7d05567a07c711b992024b37`, but the next implementation had already
been published. Recovery found root
`9c2e0c133cb0b84b9ee1dadadfa3b38e31b39d59` and server
`d74277ce65b9cc3c8006c635261476c00e4127e3` on the existing development forks.
The increment introduces a distinct Composefs generation capsule and joins it
to the existing filesystem authority, path resolver, Process credential sampling
and regular open descriptions. It retains the plain-EROFS control.

The original [run 47414213223](https://github.com/burdettadam/darling/actions/runs/47414213223)
failed in the Python consumer with `KeyError: 'profile'`. The helper's `profile`
command returns a flat object; its separate `build` response nests a profile.
All three installation publications completed, but this attempt reached no
Composefs build, mount or authority capture. Its cleanup succeeded. Preserve
that distinction when reading the failed result.

Root [0dc0008b74d218d5476725d2720e41408b5b8252](https://github.com/burdettadam/darling/commit/0dc0008b74d218d5476725d2720e41408b5b8252)
corrects the consumer and adds one focused regression using the observed flat
response. Only the literal boolean `false` permits the build boundary; missing,
true and numeric-zero activation values refuse. Ten local contract tests
passed. The separate local runtime-loader test skipped because this environment
did not satisfy its root-owned-loader precondition; that skip supplies no native
success. The complete hosted contract step subsequently passed.

## Passing authority source and execution

| Item | Exact source or result |
| --- | --- |
| Root | `0dc0008b74d218d5476725d2720e41408b5b8252` |
| Server gitlink | `d74277ce65b9cc3c8006c635261476c00e4127e3` |
| Workflow | `Composefs authority on Linux 7.3` |
| Test branch | `test/sudo-composefs-authority-linux73` |
| Run | [47415431728](https://github.com/burdettadam/darling/actions/runs/47415431728) |
| Job | `145329752568` |
| Native kernel | `7.3.7-070307-generic` |
| Normal authority assertions | 466 |
| Deliberate confinement-loss assertions | 205 |
| Declared entries | 12 in each selected image |
| Idle backing descriptors | Two total: one retained root per live generation |

The native receipt reports `status: completed` and `authority_joined: true`.
The independent supervisor observed all real/effective/saved/filesystem IDs as
`1001:1001`, supplementary groups `[1001]`, zero effective/permitted/inheritable/
ambient capabilities, `no_new_privs=1`, and nondumpability. Before release, only
the three protocol streams and the two retained roots were open. No payload
descriptor had been preopened for the later reads.

Four same-UID sibling actors made four access attempts each. All 16 attempts
returned `EACCES`: direct tree and payload access, access through the consumer's
procfs root, and access through its retained root descriptor. This is the exact
fixture's observed private-view boundary.

## Behaviors established by this component

- **Explicit guest policy:** the ordinary native process can use the readable
  projection through its retained capability, while guest mode-zero access is
  denied. Reported ownership and mode come from the selected installation
  declarations, including executable metadata; native image ownership is not
  substituted for those declarations.
- **Complete generation identity:** A and B deliberately share the publisher
  identifier and logical volume, and actually reuse native FID bytes. Their
  complete keys differ because the selected image and policy are bound into
  the key domain. Foreign grants and retained path selections refuse without
  replacing outputs or poisoning either valid authority.
- **Independent policy over the same image:** the third selection uses A's exact
  image and mounted objects with a different declared configuration owner. Its
  equal native FID receives a different complete key, and the old policy's path
  selection cannot be adopted by the new policy.
- **Shared filesystem semantics:** explicit hardlinks, independent equal-byte
  files, literal/resolved symlinks, read-only refusals and shared/independent
  open-description offsets pass through the existing components.
- **Retained description lifetime:** a Process keeps A's unique payload and its
  metadata after the external A owner retires and new path operations select B.
  B has no matching pathname. Closing the old description and detaching the
  Process releases A while B remains usable.
- **Withdrawal:** a separate actor deliberately loses confinement. Its next
  retained read refuses and the authority remains withdrawn after dumpability
  is restored for cleanup. No confidentiality claim is made during that
  deliberately invalid interval.

The fixture checks wrong selected image digest, policy digest, publisher ID and
non-OverlayFS input without replacing an existing valid capsule. The selected
native profile includes read-only/nosuid/nodev OverlayFS, no ID mapping, secure
Composefs metacopy/verity options and the expected SHA-256 fs-verity image.
The fixture continues to use the pinned upstream Composefs repository, image
and mount mechanisms; this increment adds no content store or collector.

## Cleanup and evidence

The ordinary actors retired all retained/data descriptors. The supervisor
normally unmounted both attached views, removed its private procfs view, reaped
the actors and namespace process, and removed the private fixture. Outer mounts
and the dumpability policy were unchanged. Host/guest source and tool inventories
remained stable, and the source, consumer, runtime and transported reports are
bound by their recorded digests.

The [compact evidence index](local-evidence/composefs-authority-native-2026-12-04/README.md)
preserves both the original failure and the corrected success. Source identities
refer to their frozen commits, not to a later working tree. The evidence contains
the actual receipts and verification details; documentation added afterward does
not expand their source scope.

## Native capture/drop implementation and result

The successful two-image fixture captures while native root, then changes IDs.
Its later ordinary-state observation does not qualify uninterrupted confinement
through that interval. The subsequent implementation adds a private path-based
Composefs capture/drop adapter using the existing ordered native transition:
prepare IDs, confine the empty process, capture, complete the irreversible drop,
then publish the typed capsule. It preserves the exact source/image/policy checks
and terminal failure semantics.

That factory is implemented at server
[49bbe701d0b12df9a74fff9b4d27a5035c7d55d2](https://github.com/burdettadam/darlingserver/commit/49bbe701d0b12df9a74fff9b4d27a5035c7d55d2),
with a distinct single-generation consumer and wrong-selected-image terminal
control in the VM harness. The fixed preparation adapter is private to the
implementation and shared with the existing directory-backed transition. No
callback or reusable intermediate privilege capability is exposed.

The new route completes effective/filesystem ID and supplementary-group changes,
sets no-new-privileges and nondumpability, and verifies the prepared identity
before opening protected inputs. It validates protected native ancestry
separately from the mounted OverlayFS root. Namespace and credential checks
surround capture; temporary source descriptors retire before the permanent
real/saved-ID drop. Successful return transfers the confined capsule and restores
the signal mask. Failure after mutation retires the candidate and terminates.
The existing borrowed-descriptor investigation entry remains root-only.

| Item | Exact source or result |
| --- | --- |
| Root source | `3530242a743154ca6315daa1212c19a1a55581bb` |
| Server gitlink | `49bbe701d0b12df9a74fff9b4d27a5035c7d55d2` |
| Run | [47417239407](https://github.com/burdettadam/darling/actions/runs/47417239407) |
| Job | `145336101803` |
| Native kernel | `7.3.7-070307-generic` |
| Capture/drop assertions | 273, including observation helpers |
| Declared entries | 12 |
| Idle backing descriptors | One mounted-root descriptor; no data descriptor before release |
| Original controls at the new source | 466 normal authority assertions and 205 confinement-loss assertions |
| Wrong selected image | Exit 71 before readiness; empty stdout; child reaped |

Host, guest and native reports all completed, with `authority_joined` and
`capture_drop_joined` true at every layer. The new actor passed explicit guest
policy, shared path/open-description behavior, permanent native transition,
signal-mask restoration and descriptor retirement. Its independent observer
recorded all four UID/GID slots as 1001, supplementary group 1001, zero
effective/permitted/inheritable/ambient capabilities, no-new-privileges one and
dumpability zero. Its open descriptor inventory before release was exactly
`[0, 1, 2, 26]`: three protocol streams and the retained root.

One new same-UID sibling made four access attempts and received `EACCES` for
each. Together with the four original sibling actors this run records 20
denials. Both mounted views, private procfs, all actors/helpers, the namespace,
fixture and VM retired; outer mounts and inputs remained unchanged. The fixture
continued to own the attached mounts throughout the consumer's lifetime.

Local component builds, ordinary refusals, 45 transition-model checks and 17
startup-owner checks pass. The final harness suite ran 15 tests, with 14 passes
and the existing local root-owned-loader precondition skip; the hosted contract
step passed. A preexisting `-Werror=subobject-linkage` failure in the
direct-inclusion protected-reader GCC test reproduces identically at the old
and new source. Neither flags nor assertions were weakened, and it is preserved
alongside the successful normal consumer builds.

The [capture/drop evidence index](local-evidence/composefs-capture-2026-12-04/README.md)
contains both local checks and the exact native receipts. All 35 root inputs and
77 server compilation inputs match their frozen Git objects; the root gitlink
matches the executed server. Reconstructed validators from that exact source
accepted the results. All seven guest transport outputs reconcile to their
recorded lengths and hashes. Later result documents do not change the tested
source or extend its qualification.

## Startup ownership at the capture/drop checkpoint

This section preserves the boundary at the source and run recorded above.
The later [fixed-instance startup continuation](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md)
implements the dormant owner and adds its separate lifecycle investigation.
Its evidence must be read at that later source; it does not extend the scope of
the capture/drop run retroactively.

A complete startup owner remains responsible for source-FD mounting, private
exposure and the attached-mount/ref/GC lifetime. A retained root descriptor alone
does not replace the previously measured attached-mount condition for upstream
GC. The capture/drop run supplies the bounded native transition proof; its
external privileged fixture is not the production startup owner.

The next candidate is one selected generation for the entire instance, mounted
through a fixed upstream helper in the existing instance mount namespace after
the launchd clone, while launchd still waits for parent readiness. Protected
ancestry and nondumpable descriptor custody must keep the readable projection
private. The helper must finish and be reaped before the parent performs the
new capture/drop transaction and initializes Server workers or sockets.
This is a provisional design to test against the actual startup sequence in
`src/external/darlingserver/src/darlingserver.cpp`, not an activated path.

Prefer a package-created root-owned empty mountpoint under the existing supported
ext-family ancestry, shared as a pathname but attached privately per instance.
That avoids leaving root-owned temporary directories for an ordinary server to
remove. Reuse the pinned upstream `Repo::mount_digest` operation through a fixed
host helper. The current probe explicitly reports
`source_fd_path_requires_external_observation: true`: its successful return
alone does not guarantee the absence of the upstream proc-path fallback. Keep
the native observation in the dormant proof and require an explicit supported
profile contract before production admission.

Using the existing namespace avoids introducing a second namespace transition
after startup path identities have been captured. Namespace retirement must
account for the last process and external reference, rather than equating it
with server exit. The next native proof must cover normal shutdown, startup
failure, server/launchd death and an explicitly retained namespace descriptor.
Linux documents namespace descriptors and bind mounts as lifetime pins in
[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html).
It must demonstrate upstream GC protection while the mount remains pinned and
collection after all required references retire. A delayed retirement must not
be treated as permission for early collection. If independent bounded retirement
becomes necessary, compare a maintained supervisor against that concrete need.

After the owner is qualified, the parent-only handoff before Server workers and
the authenticated guest open/read route remain separate joins. No new image
format, custom collector or general policy engine is required for this slice.
The real-startup regression must also retain the launchd readiness ordering,
native identity, inherited-descriptor hygiene and existing metadata behavior.

All ten broader qualification fields remain false: runtime admission, guest
execution, guest root authority, production backing, trusted selection,
continuous integrity, writable OverlayFS copy-up, power-loss recovery, migration
and package lifecycle. This component does not execute Darwin set-ID programs
or unchanged upstream sudo. The last full guest ledger remains candidate18's
9 passed, 10 failed and 5 not run; it was not rerun here.

## Provenance and development scope

This continuation uses the existing fork implementation, its explicit synthetic
fixture, the helper's observed JSON contract and public Linux/Composefs
interfaces already recorded in the investigation. No Apple implementation or
restricted source informed the change. Work remains on the user's forks; the
protected integration and PR branches are outside this change. Native execution
used the existing public GitHub runner and `ci-approval` environment, with no
Actions caches, artifact uploads or additional infrastructure.
