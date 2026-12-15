# Selected exec admission metadata — December 13, 2026

Server source: [166ddd6](https://github.com/burdettadam/darlingserver/commit/166ddd6fc84e18695e9f8e2aa28d2a1429a260c9) on `work/sudo-exec-admission-metadata-20261213`. Based on the previous selected Server `c5d9d6a`, not an upstream PR.

The admission helper now rejects any reserved all-ones real, effective or saved UID/GID in its prior credential tuple. High unsigned but nonreserved IDs remain accepted. The reserved trusted set-ID policy requires actual set-ID mode metadata; a plain 0755 file cannot request the restricted disposition. Accepted ordinary identities remain unchanged, and the trusted disposition still explicitly refuses with `-EOPNOTSUPP` until independent observer retirement and native standard-descriptor authority are established.

The focused [run 49186239364](https://github.com/burdettadam/darlingserver/actions/runs/49186239364) successfully compiled the production admission header and ran 41 source-bound controls on the free GitHub runner, including three set-ID combinations, reserved-ID refusals, stale-plan rejection and continued restricted refusal. It did not build the entire Darling Server or run a guest/VM. The comprehensive existing Server host fixture retains its additional checks, but it was not executed in this run.

The previously launched [guest diagnostic run 49185866843](https://github.com/burdettadam/darling/actions/runs/49185866843) is pinned to root `6e2b628`, selecting the earlier Server. Its result is independent of this metadata work; do not promote any existing guest evidence to the new pin.

No production activation, privileged execution, packaging change, paid infrastructure, cache, artifact upload, or upstream PR was made.
