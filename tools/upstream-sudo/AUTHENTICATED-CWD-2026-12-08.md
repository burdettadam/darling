# Cwd and relative metadata integration

8 December 2026. Exact source and execution results are in
[LATEST-CHECKPOINT.md](LATEST-CHECKPOINT.md). The current runtime profile remains
opt-in; unchanged sudo is a separate acceptance milestone.

## Implementation

Two appended operations add cwd-aware pathname metadata and directory-context
updates. Capability 16384 identifies them. The managed capability mask is
32767 and the Legacy mask is 24576. All 137 older wire schemas remain unchanged;
the older pathname dispatcher retains its original absolute-path contract.

The implementation reuses existing Process and Thread directory contexts,
PathContext and the path resolver. Process chdir, Thread chdir and Thread reset
share the existing directory mutation helpers. Failed directory changes preserve
the previous context. Thread reset returns to Process cwd.

DARLING_TEST_CWD_DISPATCH defaults OFF and requires the existing pathname-stat
profile. Dyld remains excluded. The public wrappers select the appropriate
backend and keep its directory context consistent. Both stat layouts use the
new cwd-aware operation in this profile.

## Validation

Focused Server controls cover the generated transport, directory changes,
Thread reset, relative paths and existing operations. XNU controls cover the
default, dyld and managed variants plus existing native pathname behavior.

The signed caller checks ordinary libc chdir and relative stat/lstat, both
syscall layouts, symlinks, parent traversal and failure preservation. Its
observation marker includes cwd_path_stat=1. Corrected run 48213779726 at root
82d2551bf1bb1bab6f0853674f50f99340c22664 completed the full source build and signed
guest profile successfully, including that marker. The earlier manifest-handoff
failure remains recorded separately. The correction's focused suites ran 147
tests: 146 passed and one existing test was skipped. See the
[functional receipt](local-evidence/authenticated-cwd-2026-12-08/corrected-workflow.json).

## Remaining scope

Public getcwd, directory descriptors and general open/read remain separate
work. The native Legacy path also needs its own signed guest witness. The
[next file-data milestone](READ-DELIVERY-DESIGN-2026-12-08.md) and
[managed exec](MANAGED-EXEC-NEXT-2026-12-08.md) lead toward the unchanged-sudo
acceptance sequence. Current component results do not update the full sudo ledger.
