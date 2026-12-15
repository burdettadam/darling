# Normal package metadata development — 3 December 2026

Normal Debian component installation now has a production finalization path
for explicit guest metadata. Core configuration and file triggers compose the
actual installed catalog set, validate declarations and record transformed
payload bytes. This closes the previously missing implementation path; actual
Darling package lifecycle qualification remains **NOT_QUALIFIED**.

The [implementation contract](../debian/guest-metadata.md) describes publication,
failure cleanup, selected-prefix shutdown and removal. It retains explicit
installation-supplied UID/GID/mode authority and introduces no native-owner
substitution, guest admission or automatic ownership defaults.

## Observed trigger-ordering correction

A bounded ordinary-user native dpkg fixture installs only small test-authored
archives into its explicit temporary root/database. The core fixture depends
on its native fixture and uses the production maintainer scripts and metadata
programs, with an argument-checking shutdown stand-in.

| Native-only same-version reinstall | dpkg exit | Core state | Native dependency state | Metadata |
| --- | --- | --- | --- | --- |
| Diagnostic `interest-await` variant | 0 | `triggers-pending` | `triggers-awaited` | Previous completion records remain |
| Production `interest-noawait` | 0 | `install ok installed` | `install ok installed` | Triggered finalization refreshes records |

Both catalog and lower-payload interests use `noawait`; a payload-only package
update may leave declaration bytes unchanged. The native controls also cover
component installation/removal and core remove/purge using actual production
hooks. Later qualification must require settled package states and matching
metadata, in addition to command status.

## Final source controls

The [evidence index](local-evidence/package-metadata-2026-12-03/index.json) binds
the retained logs, source inventory, native command/state observations and
report. The final cohort completed in **14.657 seconds**:

| Control | Result |
| --- | --- |
| Finalizer, CMake component install and actual maintainer scripts | 25 tests passed |
| Native dpkg trigger and removal controls | 5 tests passed |
| Existing ordinary payload recorder regressions | 31 tests passed |
| Real debhelper staging, including the added helper/trigger case | **Not executed:** debhelper unavailable, driver exit 77 |

The 15 explicitly listed source files were identical before and after the
cohort. That scoped inventory does not claim every transitive CMake module or
compiler/system input; the composed focused runner records its broader selected
source cohort separately. No full Darling build or guest execution ran here.

Review corrected two additional failures before this final run: maintainer
shutdown now receives the selected prefix explicitly, and generation rollback
uses the publishing writer's inode identity without allocating another
descriptor after publication. The controls exercise the resulting descriptor
exhaustion and selected-prefix behavior.

The trigger driver exits nonzero if native prerequisites cause any skipped or
zero-test run. The earlier attempt to build root-owned archives in this ordinary
executor could not unpack those ownership values; its failure is preserved in
the evidence. The completed controls retain ordinary archive ownership and do
not claim to have established protected native ownership.

## Remaining qualification

The [package lifecycle preparation](PACKAGE-LIFECYCLE.md) still reports
`NOT_EXECUTED` and leaves all qualification fields false. Its 20 existing
preparation controls continue to pass after the blocker wording was updated.
The metadata blocker now asks for target installation evidence: real native
dependencies, the actual candidate/baseline package sets, settled states,
protected metadata, ordinary guest witnesses, native removal and authentic
rollback. The new ordinary-host fixtures supply none of those missing results.

The latest complete guest ledger remains [candidate 18](EIGHTEENTH-CANDIDATE-RESULTS.md):
**9 passed, 10 failed and 5 not run**. No historical failure or protected
integration reference is changed by this component.
