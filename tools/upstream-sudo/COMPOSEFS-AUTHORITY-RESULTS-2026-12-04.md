# Composefs authority recovery and native results

4 December 2026, America/Denver. **Unchanged upstream sudo remains
NOT_QUALIFIED.** This report records the recovered authority component and its
exact Linux evidence. It does not activate a production backing or a guest
syscall route.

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

## Boundary and next implementation

The successful two-image fixture captures while native root, then changes IDs.
Its later ordinary-state observation does not qualify uninterrupted confinement
through that interval. The subsequent implementation is a private path-based
Composefs capture/drop adapter using the existing ordered native transition:
prepare IDs, confine the empty process, capture, complete the irreversible drop,
then publish the typed capsule. It must preserve the exact source/image/policy
checks and terminal failure semantics.

That factory is implemented at server
`49bbe701d0b12df9a74fff9b4d27a5035c7d55d2`, with a distinct single-generation
consumer and wrong-selected-image terminal control in the VM harness. Local
component builds, ordinary refusals, 45 transition-model checks and 17 startup
owner checks pass. A preexisting GCC warning in the direct-inclusion protected
reader test reproduces identically at the old and new source; neither flags nor
assertions were weakened. The new native transition outcome is pending at this
source checkpoint and is separate from run 47415431728 above.

A complete startup owner remains responsible for source-FD mounting, private
exposure and the attached-mount/ref/GC lifetime. A retained root descriptor alone
does not replace the previously measured attached-mount condition for upstream
GC. After that owner is qualified, the parent-only handoff before Server workers
and the authenticated guest open/read route remain separate joins.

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
