# Normal CLI metadata census — 3 December 2026

This is the historical `a7eac2af` / `b29c2f45` census. The later combined
revision and its measured 9,691 authored paths are recorded in the
[final integration results](NORMAL-CLI-INTEGRATION-RESULTS-2026-12-03.md).

The exact composition below completed the normal CLI build and a fresh
private installation. Its authored namespace now measures **9,640 of 11,847
guest paths (81.37%)**. The remaining **2,207 paths** still prevent complete
image metadata. The unchanged-sudo replacement remains **NOT_QUALIFIED**.

## Source and execution

| Input or observation | Exact value |
| --- | --- |
| Darling root | `a7eac2af4fd151dc38c8e65808a3fdc6414c5b67` |
| darlingserver | `b29c2f45acc64e306f4753814829a24d3c818f01` |
| XNU | `59c72a5cbc6a9e666aa321ad0177ed15878c06eb` |
| Selected repositories | 147 exact and clean before and after |
| Configuration | CLI with system/core dependencies; x86_64; Release; `/usr`; Swift and Metal disabled |
| Normal configuration | Passed, 24.327 seconds |
| Full normal build | Passed at 100%, 185.510 seconds |
| Fresh private DESTDIR installation | Passed, 8.019 seconds; zero CMake installation warnings |
| Resource policy selection | Six component catalogs; 9,640 distinct declarations |

The build reused the existing configured native build incrementally. It used
Clang 19.1.7, CMake 3.31.6, two jobs and a 3 GiB free-disk reserve. This is not
a clean-from-empty build. The isolated normal source checkout was advanced
from `c91f648` to the exact composition above. The main development checkout
was not altered. The old source/tool/evidence receipts and private `c91f648`
stage were preserved; its freshly re-read namespace and file hashes exactly
matched the saved baseline before the advance. All 30 historical evidence
files remained unchanged afterward.

The newly linked native `darlingserver` was installed privately without
execution. The staged executable matches the build output, with 2,685,104
bytes and SHA-256
`6a87cd4411c166497f41904b9896be59a7dc9f4060c434eb48ad904714cf9b0d`.

## Actual installed namespace

| Observation | Count |
| --- | ---: |
| Nonroot guest paths | 11,847 |
| Directories | 993 |
| Regular files | 9,578 |
| Literal symlinks | 1,276 |
| Unique native objects, including the root | 11,848 |
| Authored paths | 9,640 |
| Undeclared paths | 2,207 |
| Missing declared paths | 0 |
| Duplicate declarations | 0 |
| Object-kind or literal-link mismatches | 0 |
| Declared regular-file payloads recorded by the installer | 7,808 |

The installed catalogs contain 1,365 `cli`, 388 `cli_gui_common`, 2,017
`cli_python_common`, 4,589 `core`, three `core_native`, and 1,278 `system`
records. These are measured installed records, replacing the earlier 9,640
projection. Native UID/GID observations do not supply guest policy.

The path set is unchanged from the historical `c91f648` stage, but **11 guest
payloads changed**. Equal counts and equal total regular-file bytes do not
mean a byte-identical image. The complete delta is retained separately.

The measured namespace fits the current count bounds: 16,384 nonroot image
entries and 16,385 authority objects. Count capacity alone does not establish
complete declarations, protected backing or runtime admission.

## Remaining producer work

The current configured producer graph attributes 2,023 undeclared paths to
one producer, leaves 182 unresolved, and identifies two with multiple
producers. Aggregating the largest families gives:

| Producer | Remaining paths |
| --- | ---: |
| System files | 353 |
| Shipped certificate resources | 307 |
| shell_cmds | 101 |
| misc_cmds | 71 |
| file_cmds | 70 |
| text_cmds | 66 |
| liblzma | 64 |
| libpcap | 59 |
| PCRE | 55 |
| zsh | 54 |
| User templates | 53 |

Producer attribution describes existing installation rules. It does not
choose ownership policy for those paths. The unresolved and ambiguous paths
remain explicit follow-up work. PCRE's 51 fixed manual files form one small
separable next unit; they are not included in this measured candidate.

## Evidence and limits

The compact [census receipt](local-evidence/normal-cli-metadata-census-2026-12-03/census-summary.json) records the source tuple, component
counts, build and install results, remaining families and SHA-256 manifests
for the full local logs and inventories. Full build-log SHA-256:
`70c4d23078f272708ed1c03c88654fe907b97d7cf5440ea4c39f6ed542bc97e4`.
The installer payload manifest SHA-256 is
`d641102331705df155ce82b54cce773b70b2393bedff7d1ad33343df72a1f0ee`.
Large logs, file-api records and per-path inventories stay in the local
evidence directory; this report does not duplicate their contents.

No system installation, installed-program execution, guest launch, generation
publication or sudo qualification occurred. The last independent guest ledger
remains 9 passed / 10 failed / 5 not run — NOT_QUALIFIED. Historical failed
tests and held components remain preserved. This work used no hosted workflow,
paid infrastructure, cache or artifact upload.

Provenance: existing public Darling producers, authored metadata contracts,
actual normal build commands and observed private installation outputs. No
restricted Apple source or binary inspection was used. This report and its
verification were AI-assisted.
