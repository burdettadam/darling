# Explicit final-symlink policy: focused evidence

The adjacent verification manifest binds the original focused logs and syntax
receipt for Server `9c15691198741caf00cbc71effa090d8e668f9b2` and XNU
`6e9166f393ecc50cb5a8957bc740ff90e9055b86`, integrated after root
`c821a3eafb2951322096f9d6fedee3bcbda4f176`.

The implementation and exact boundaries are described in the
[continuation report](../../FINAL-SYMLINK-POLICY-2026-12-04.md).

The generator's 13 tests, generated client's 374 checks, provider's 7,
handler's 170, queue's 24, registration's 24 and Process's 394 checks pass.
The Process baseline passes 392. The adapter candidate reports 114 checks
with 8 failures; its baseline reports 102 checks with the same 8 failures.
Those original EPERM memory-copy failures remain visible in both logs.

Root controls pass 14 Server, 9 fixture, 48 startup, 11 EROFS VM and 27
recovery tests. The initial sparse-checkout import failure is retained as
`test-server-contract.missing-install.log`; the existing tracked install
helper was then materialized and the tests passed.

The syntax receipt uses g++ with the prior real production translation-unit
include/define recipe, freshly generated RPC and the actual isolated XNU
adapter header. It records unchanged before/after source hashes and an empty
diagnostic log. This checks syntax only; it is not a Clang build, a link or
native Server execution.

The actual native policy gate and public Darwin open remain unqualified in
this host evidence. Later runtime receipts must identify their own executed
root and submodule commits.
