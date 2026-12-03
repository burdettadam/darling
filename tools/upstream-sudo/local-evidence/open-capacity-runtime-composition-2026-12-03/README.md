# Ordinary OFD, capacity and runtime metadata composition

The exact composed source passed all 56 requested ordinary host drivers and all 76 acceptance controls. The driver report preserves every command, selected environment, duration, output hash, tool path/version/hash and source-manifest hash. All four source manifests agree semantically before and after the two runs. This is host-control and acceptance evidence; no full normal build, guest activation or runtime qualification is claimed by this checkpoint.

The composition archive records 15 conflict-free exact-base three-way merges. Every before/capacity/merged hash and every original base byte was independently verified. One documentation file, tests/image-generation-authority.md, was amended after the merge and before the combined run; both exact versions and their hashes are preserved. The other measured merge outputs match the combined execution manifest. The actual original merge plan/application receipts are retained.

## Source reconstruction

source-bindings/combined-and-acceptance.json binds every measured path to its repository base commit and original mode. Unchanged bytes come from that Git commit. Changed text bytes live once in source-overlays; source-overlay-index.json binds their hashes. Symlinks retain their literal targets and are never dereferenced. The separate composition binding preserves the exact base/ours/theirs/merged versions, using Git blobs where possible and the same deduplicated overlay pool otherwise. No compiled binary payload or redundant committed source copy is included.

Large JSON inputs and overlays are split into plain UTF-8 segments of at most 160,000 bytes. large-file-reassembly.json records original logical names, byte sizes, hashes and ordered parts. Reassemble by concatenating listed part bytes without separators, then verify the original SHA256 before parsing or reconstructing. The original argv/report/log hashes remain unchanged. immutable-input-index.json covers every stored payload.

## Scope and interpretation

The root and four nested repositories are pinned independently in the recorded manifests. The combined set includes all scoped CMake files and imported metadata helper code, the relevant cctools and ncurses source inputs, actual server source, and the scoped XNU client bridge. Immutable committed inputs are referenced, not copied. Exact changed-text overlays reconstruct the tested working trees atop those bases.

The acceptance log includes expected negative-control diagnostic text; its complete runner exited zero with 76 tests passing. Earlier narrower focused evidence and the corrected 57-case ASan/UBSan capacity gate are preserved in image-capacity-2026-12-03. The subsequent published tuple and normal build/private stage must be bound and measured separately.
