# Composefs investigation evidence

This directory preserves evidence for the isolated Composefs comparison against
the existing Linux 7.3 plain-EROFS control. The source entry point is
[`composefs-backing/README.md`](../../composefs-backing/README.md).

## Local preparation

`local/rust/` records the actual locked release build, seven focused CLI/profile
and refusal checks, the executable and dependency identities, and runtime
dependency inspection. The pinned upstream implementation is composefs-rs
v0.10.1, commit `9e20e108876790b34500e24607a76ff2e5377fc5`. The portable Rust
1.100.1 distribution selection and verified download hashes are under
`local/toolchain/`.

`local/python/` records nine focused fixture/trace/refusal/evidence tests, the
actual helper profile through the Python wrapper, the ordinary-user root-required
refusal, and a conservative synthetic receipt-size estimate. The estimate is a
transport check, not a native observation.

`local/vm/` records 21 VM-wrapper controls, including executing the actual helper
through its separately copied loader and eight libraries. The local protected
library-owner refusal is preserved separately. This environment's libraries
are not owned by native root, so the privileged handoff correctly refuses them;
the guard was retained for the GitHub runner. Cargo's multiply linked ordinary
build output is read stably and copied to a fresh single-link handoff file.

`local/source-inventory.json` binds the 32 native input sources immediately
before publication. The focused Python tests and their source hashes are
recorded separately. Independent source review found no remaining concrete
blocker before the first native attempt.

These local checks do not qualify mounting, filesystem identity, live GC,
integrity enforcement or Darling guest execution. Native attempts and their
exact source/run identities are recorded separately when available. No result
here promotes production backing, writable semantics, Darwin exec or unchanged
upstream sudo.
