# Composefs capture/drop component evidence

This directory records the subsequent path-based native capture/drop increment.
The earlier two-image authority result is preserved separately in
[the recovered authority evidence](../composefs-authority-native-2026-12-04/README.md).

The implemented server is `49bbe701d0b12df9a74fff9b4d27a5035c7d55d2`, tree
`a56358023108c14b952d0b9cf3ca3b2537fdfb96`, based on
`d74277ce65b9cc3c8006c635261476c00e4127e3`. Local candidate
`33c9c631b4f206b8b924025798ecbfa25621f36b` has the identical published tree.

## Focused local checks

- `local/server-checks.json`: exact commands, output, baseline commit, changed
  file hashes and diff hash. The Composefs and directory native consumers build
  through their ordinary compiler recipes and their ordinary refusal modes
  pass. The existing transition model passes 45 checks and the startup ownership
  model/ordinary controls pass 17. Source hashes remain unchanged during the run.
- The direct-inclusion protected-reader GCC driver fails on
  `-Werror=subobject-linkage` at both the baseline and changed source, with the
  same affected declarations. Both complete diagnostics are preserved. No
  compiler flags or assertions were changed to suppress the result.
- `local/harness-checks.json`: the final local VM/receipt/harness contracts and
  before/after source hashes. The runtime-union test's loader-ownership skip is
  recorded explicitly. Local checks do not provide a native-root success.

The native proof is pending at this source checkpoint. It must exercise the
actual factory under the source-bound Linux 7.3 VM, independently observe the
final ordinary identity and single root descriptor, deny sibling access, use
the shared guest authority, retire descriptors, and observe terminal exit 71
before readiness for a wrong selected image digest. The fixture continues to
own the attached mounts. Complete production startup, authenticated guest
syscalls, Darwin exec and unchanged sudo remain unqualified.
