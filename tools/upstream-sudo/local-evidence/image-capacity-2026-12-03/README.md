# Finite image capacity and retained native pins

This checkpoint preserves the independent review and actual local controls for a development-only image capacity change: 16,384 namespace entries, 16,385 authority objects including the root, and 32 MiB of encoded records. The maximum-width record/store control encoded 19,890,962 bytes. No guest activation, system installation, native-handle success fabrication, or runtime qualification is claimed.

The descriptor-saving change shares immutable retained Objects from the typed read-only generation with its authority. Mutable components retain their existing owned descriptors. A successful confirmed close releases the shared pin map as well as the generation callback; failure and indeterminate publication paths retain their original behavior.

## Preserved observations

| Control | Actual result |
| --- | --- |
| Exact old production, 607-entry fixed FD headroom | 3 C++ controls passed, 1 failed |
| Old record bounds with maximum graph control | 75/77 passed, two capacity assertions failed |
| Corrected maximum record/store suite | 83 records, 2 account, 124 authority, 30 path controls and 1 independent-resume child passed |
| Pre-fix confirmed-close retirement | Both 607- and 12,288-entry images failed two immediate-retirement assertions, four failures total |
| Exact old production with real key substitution | 5/6 passed; captured the replacement at 13 and continued to 20 before later refusal |
| Corrected real key substitution | 6/6 passed; stopped at replacement key 13, returned ESTALE, left output/checkpoint unchanged and balanced FDs |
| Final corrected sanitizer suite | 57/57 Python cases passed under ASan/UBSan with stable recorded sources |

The new substitution hook forwards the actual native return and errno unchanged, counts successful native captures, and only then replaces a nonaliased fixture file with a different actual object containing copied bytes. No successful native key is invented. The duplicate Process shell link input was found by static review; its exact preimage is retained without inventing a failing execution.

## Exact source reconstruction

Every run retains its original log, execution receipt and source manifests. source-bindings lists the exact root/server base commits and each logical input path. A `git` input comes directly from its named repository and base commit; changed bytes are deduplicated in source-overlays. Verify byte length and SHA256 before reconstruction. This preserves every failed measured source without repeating unchanged committed files. No binaries, Git checkouts or object databases are included. The original review index refers to its scratch layout; corresponding inputs are retained here directly or through these source bindings.

The final reviewed capacity-file snapshot is separate from the later composed OFD/capacity integration. These receipts do not claim that a future or differently composed source tuple was tested.

## Evidence scope

Earlier focused receipts omitted the indirectly imported payload helper from their source manifests and omitted the filesystem sanitizer selector from their chosen environment dictionary. They are preserved with their original narrower claims. evidence-scope-note.json states that limitation. The final 57-case sanitizer receipt includes the imported payload helper and both sanitizer selectors; it is the corrected final focused gate. Later composed integration is recorded independently.

All retained artifacts are UTF-8 text and at most 160,000 bytes each. immutable-input-index.json binds this complete package.
