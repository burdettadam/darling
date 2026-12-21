# Focused normal integration for the main merge

The final implementation build is **784cccc30a49f49cb583a809a46abecd651bcb96**,
tree **14869ff9e975da5e83e3d042e5a1f98908b73c2a**. All five selected production
targets (`darlingserver`, `mldr`, `system_kernel`, `system_info`, and `system_dnssd`)
built successfully under its generated Git header (`784cccc30`). The build uses
the existing normal Clang x86_64 CLI configuration, two jobs, and a continuously
observed 3 GiB free-space reserve.

The exact final provider tuple is server `04fca0b245fa390097d953e4212bb5284856433d`,
XNU `70339e50e7926448f75f7591e5b5723b8c06b8e5`, and Libinfo
`0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8`. Libinfo uses its published true merge;
the temporary root link adjustment is absent.

## Results and source boundaries

All 11 selected CTests have passing results. The first invocation executed nine
and stopped after the XNU exec fixture could not compile its new signal constant:
eight passed. A fixture-only root amendment added the corresponding stand-in
signal, checked all three temporary mask bits, and covered a pre-existing third
bit. Only that failed test and the two not-yet-started paired XNU tests were then
run; all three passed. No passing CTest was repeated. `attempt-3/receipt.json`
records the exact 8-plus-3 coverage and its source comparison.

The last published Libinfo change affected two CMake dependency lines and no
behavioral source. The final root removed the equivalent temporary link glue and
selected the published provider. Configuration and those two library targets were
verified again. Because configuration embeds the root Git revision, the remaining
three production targets were incrementally built afterward under the same final
configuration. Test bodies were unchanged, so the 11 CTests were not repeated.

`SUMMARY.json` provides command counts, exact source-scope proof, preserved stops,
and limits. `build-outputs.json` hashes the five final artifacts without copying
binaries. The manifest hashes every packaged file except the manifest itself.

## Evidence layout

- `attempt-1/`: initial exact-source configure, five production target builds,
  required test executables, selected registration, actual failed CTest stdout,
  and XML. Its compile failure remains intact.
- `attempt-2/`: no-test checkpoint preflight stop. The original and normal root
  worktrees shared an already-correct checkpoint ref; no ref was overwritten.
- `attempt-3/`: clean fixture-only root synchronization and exactly the three
  remaining CTests, with actual stdout/XML and CTest-generated detailed output.
- `final-libinfo-link/`: source-delta preflight stop before configuration, retained
  because three expected evidence/doc paths accompanied the implementation delta.
- `final-libinfo-link-2/`: exact final root synchronization, separate configure,
  and `system_info`/`system_dnssd` build under the published Libinfo tuple.
- `final-generated-config/`: final incremental `darlingserver`/`mldr`/
  `system_kernel` build bound to the regenerated `784cccc30` header.
- Top-level runners and synchronization/amendment receipts retain their actual
  commands. The final passing scopes supersede the narrowly described failed
  attempts; none of their stdout or receipts has been rewritten as success.

## Bounded storage of the complete build output

The 505,499-byte `attempt-1/03-guest-library-targets.log` is stored losslessly
as ordered UTF-8 parts below the same path with a `.parts/` suffix. The original
full stdout remains in the recorded scratch location. `stdout-parts.json` binds
its full size/hash and each ordered part; concatenate those part bytes to recover
the exact log named by the original invocation receipt. No output was removed,
rewritten or summarized. This keeps the existing 256 KiB JSON transfer cap without
splitting a Git blob at the transport layer. The package manifest covers the parts
and index actually committed here.

## Limits

This is a focused host build and host-control result. It includes no installed
CLI run, guest boot, privilege activation proof, full CLI install, hosted test,
held libkqueue receipt validation, native StackPool failure work, broad log audit,
or repeat of unchanged protected/startup controls. A later docs/evidence-only
publication amendment has a different Git revision; these binaries are explicitly
bound to the implementation revision above.
