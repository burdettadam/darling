# PCRE manual metadata — 3 December 2026

This small metadata component authors the existing PCRE producer's **51 manual
files**: three section-1 files and 48 section-3 files. Each receives explicit
guest UID/GID `0:0` and mode `0644` in the inherited `cli` component. Existing
core-owned manual directories are reused. **Replacement remains NOT_QUALIFIED.**

The implementation is seven files, reviewed and tested first as local candidate
`5fd7e5a78b0275412a970da11766a60e089c4ec1` against root `a7eac2af`. All seven
changed files are byte-identical after composition on root `98a741a9`. The
PCRE provider stays pinned at `6f67e33869a2b08da9465034c41e64e16fc7faf9`.
Its unchanged CMake producer, license and 51 selected manuals form the 53
bound inputs. The inventory stores paths, lengths and hashes; it copies no
manual text into the root repository.

## Selection and refusal behavior

The existing resource-family verifier and declaration helper are reused. The
new hook appears immediately before the selected PCRE producer. Ordinary and
no-executable configurations retain that producer's manual installation
behavior. Core-only installation excludes the manuals. PCRE libraries and
aliases remain separate from this policy.

The producer names the files explicitly. An adjacent unlisted document remains
uninstalled and undeclared. Changed, missing or symlink-replaced selected
manuals refuse before their native copy; damage in an unselected PCRE component
does not prevent the selected core installation. Guest modes are explicit
policy and do not follow a source file's native mode or installer UID/GID.

## Evidence

| Observation | Result |
| --- | --- |
| Full resource driver | 11/11 methods in 32.559 seconds; actual 6,250-entry fixture |
| Final affected PCRE methods | 2/2 in 1.589 seconds after test cleanup correction |
| Exact predecessor integration hooks | Five expected behavioral failures, zero errors |
| Independent review | Seven files, 53 bound inputs and all 51 outputs verified; no required correction |

The full 11-method run predates a small fixture cleanup correction. A failed
missing-file subtest previously left the next subtest calling unlink on an
already missing path. The final fixture checks existence before unlinking and
preserves all original assertions. The two affected methods were rerun against
the corrected final fixture. The earlier four behavioral failures plus one
fixture error, the corrected five failures, their complete logs and a small
reverse patch are preserved independently.

The [compact receipt](local-evidence/pcre-manual-metadata-2026-12-03/final-results.json)
records exact fixture hashes, source identity, complete failed controls and
scope. The [family policy](../install/resource-family-metadata.md) documents
producer provenance and selection in detail.

## Whole-image status

The preceding actual normal stage measured 9,640 authored paths of 11,847 at
root `a7eac2af` and server `b29c2f45`. The later exact root `e65a6e6` / server
`784117e3` completed the normal native build, fresh private installation and all
nine affected registered suites, including the complete resource and metadata
declaration drivers. That stage measures **9,691 authored paths**, leaving
**2,156**, with zero absent, duplicate or type/link-mismatched declarations.
The 51-file increase is now measured rather than projected. See the
[final integration results](NORMAL-CLI-INTEGRATION-RESULTS-2026-12-03.md) for the
exact source tuple, native linkage, installed payload identities and evidence.

No installed program, guest runtime or unchanged sudo was executed by these
metadata controls. No new hosted workflow, paid resource or upstream action
was used. Provenance is the pinned public PCRE producer and its BSD-licensed
documentation objects. No restricted Apple implementation or binary inspection
was used. Implementation, review and validation were AI-assisted.
