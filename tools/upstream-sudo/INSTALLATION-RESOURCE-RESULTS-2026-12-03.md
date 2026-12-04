# Certificate and command resource authoring checkpoint

3 December 2026. This batch adds **456 explicit guest metadata declarations**
to the selected installation producers. It follows the completed upstream-main
merges. **Unchanged upstream sudo remains NOT_QUALIFIED.**

## Implementation

| Producer group | Added declarations | Authored guest policy |
| --- | ---: | --- |
| Certificate files, subject-hash aliases and generated bundle | 310 | 157 files `0644`, 147 literal links `0777`, six directories `0755` |
| Shell, file, text and miscellaneous command manuals | 139 | 138 files `0644`, one literal `cal.1` alias `0777` |
| Shared section-6 manual directory | 1 | Core-owned `usr/share/man/man6`, `0755` |
| Host-certificate importer and pristine backup resources | 6 | Executable `0755`, four data files `0644`, one directory `0755` |

All new records explicitly select guest UID 0 and GID 0. Native installer IDs
and source permissions do not choose guest policy. The existing certificate
contents, trust behavior, command implementations and host-certificate importer
logic remain unchanged. Core now explicitly owns the section-6 manual directory
that its optional command producers require.

The certificate source inventory binds its selected trees and existing producer
inputs. The guard checks literal subject aliases using the same public OpenSSL
command as the unchanged producer. Before installation it checks all 160
generated paths, including exact source hashes for seven copied plist files.
The three generated data files must be bounded regular objects at their named
paths; their internal semantics remain the existing generator's responsibility.
Final payload recording binds the bytes actually installed.

The four command-manual inventories bind each explicit manual, producer CMake
file and provenance README. Each destination preserves its basename and section;
unlisted adjacent files receive no metadata. The literal `cal.1` target is
`ncal.1`. Hooks follow the actual CLI selection, including the producers'
independent manual installation when executable building is disabled.

Hostcerts retains its actual inherited **core** component, with root inclusion
still conditional on the system component and Mach-O selection. Its focused
fixture models only the executable compilation and two generated backup data
files; it uses the real producer, launch plist and committed certificate bundle.
It does not execute the importer or test trust-store behavior.

Detailed policies and provenance are in [resource families](../install/resource-family-metadata.md),
[command manuals](../install/command-manual-metadata.md), and
[hostcerts](../install/hostcerts-metadata.md).

## Focused local verification

| Scope | Observed result |
| --- | --- |
| Certificate policy, source and generated-namespace controls | Four distinct cases passed |
| Combined resource envelope and disabled/component selection | Two cases passed; 6,868-entry bounded fixture |
| Command manual installation, source and inventory controls | Five distinct cases passed; 151-entry bounded fixture |
| Existing core-directory producer tests affected by `man6` | Five cases passed |
| Hostcerts actual producer, selection and payload controls | Four distinct cases passed |
| Previous certificate and hostcerts integration | Expected failures: 310 and six missing declarations respectively |
| Actual normal configuration | Passed in 27.324 seconds; frozen source and selected provider checkouts unchanged |

The first manual run passed three cases and failed two because its adapter
flattened the literal `test/[.1` argument into a CMake list. The repaired adapter
preserves individual arguments; only the two failed cases were rerun. The
production producer and manual bytes did not change.

Three initial certificate install cases captured the previous core directory
owner while the shared `man6` addition was in progress. Their original failures
are retained. Only those three cases were rerun once the owner was complete.

Independent review also caught invalid generation identifiers in an existing
resource-link negative control and the new hostcerts object-kind control. Both
now use valid identifiers and assert the specific rejection reason. Only the
affected cases were rerun, and both passed. Earlier passing output is not used
as evidence for those repaired assertions. The final resource composition case
passed in 34.870 seconds; the final hostcerts case passed in 0.993 seconds.

The [focused evidence](local-evidence/installation-resources-2026-12-03/README.md)
retains original suite outputs, commands, source hashes, previous-hook inputs
and the repaired controls. Reproducible temporary source/build/staging copies
were retired after saving their evidence. No historical log validation,
acceptance-ledger replay, hosted job or guest execution was run.

## Source scope and next gates

The parent root is `d2bcdc2952c672c79e80bd7aca70e7c6eb4ce120`. Component pins
remain server `04fca0b245fa390097d953e4212bb5284856433d`, XNU
`70339e50e7926448f75f7591e5b5723b8c06b8e5`, and Libinfo
`0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8`. No component source or Gitlink is
changed by this metadata batch. Local implementation commit
`097779f2d829c3bd7de91643e0bcae2d5c9ef3e4`, tree
`a3543420332c50862fd1d10d89242c25985636f0`, passed actual normal configuration
with the existing Clang 19 cache. All 136 initialized selected provider checkouts
were exact and clean; Swift, WebKit, Metal and iokitd remained outside this normal
scope. Source state was identical before and after configuration. Final
publication adds only the configuration receipt and report updates to that
implementation. No full installation measurement or new binary build is asserted.

An initial preparation helper stopped before configuration because it selected
the forthcoming native-transition file list while this batch deliberately kept
the existing server. The metadata-only source check used the appropriate
unchanged-server scope and then configured successfully. The preflight stop is
recorded separately; no production check was relaxed.

Private service/account resources still need explicit ownership and mode policy,
including reconciliation with the existing root-home directory owner. Other
uncovered producers remain. The last whole-installation measurement remains the
older 9,691 authored of 11,847 paths; adding these focused counts does not create
a new whole-image total after the upstream merges.

Production image selection and filesystem activation remain inactive. Native
capture-to-drop protection, trusted image selection, authenticated filesystem
and descriptor routing, real saved-ID/fork/exec delivery, and unchanged sudo,
PAM, policy and PTY acceptance still gate replacement. The last real guest
ledger remains candidate18: nine passed, ten failed and five not run.

Protected integration and upstream-PR refs remain unchanged. Related source,
tests and evidence are published as one coherent root commit through bounded,
resumable transfers; no source payload is put into conversation.
