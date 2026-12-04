# EROFS authority investigation evidence

4 December 2026, America/Denver. This directory preserves the local regressions,
the first failed native attempt and the passing Linux 7.3 rerun. Read the
[architecture and results report](../../EROFS-AUTHORITY-RESULTS-2026-12-04.md)
for implementation decisions and the remaining startup/guest boundaries.

## Native attempts

| Attempt | Exact root / server | Hosted result |
| --- | --- | --- |
| [1](attempt-1/verification.json) | root `bc0f53477f05ae79cf00ce71e9774e6233f6e685`; server `79281ec764d7b2f3218be2e3e8659e28a1da4364` | [Run 47344704253](https://github.com/burdettadam/darling/actions/runs/47344704253), job `145081250750`: failed before the C++ ready handshake; native cleanup passed |
| [2](attempt-2/verification.json) | root `c7e93bc14734533b999d3bd2baec26f1147a1db1`; server `133749c3c826f4f7bf3ecfb66e77ad9553aa4e34` | [Run 47347721013](https://github.com/burdettadam/darling/actions/runs/47347721013), job `145091691180`: host, guest and native receipts all passed |

The first C++ capture returned `-95`. That output did not identify the refusing
check. Review found two independent defects: an inherited ancestor procfs view
that disagreed with the private PID namespace, and a nonexistent EROFS UAPI
constant guarding an unconditional refusal. The rerun uses fresh private procfs
and the actual `EROFS_SUPER_MAGIC_V1` name. Product confinement checks were not
relaxed. The original failed output remains intact.

The second run observed kernel `7.3.7-070307-generic` in the fixed KVM VM; the
public runner host remained `7.0.0-1020-azure`. It performed 307 positive-path
assertions and 202 confinement-loss assertions. These counts include credential,
descriptor and other observation helpers. Both ordinary actors were independently
observed with UID/GID/filesystem IDs `1001`, supplementary group `1001`, zero
active/ambient capabilities and no-new-privileges one. Each retained one root FD
at readiness. Four sibling accesses per actor returned `EACCES`; both siblings
were reaped before releasing their actor.

The positive case covered fresh FID/policy binding, hardlinks versus independent
equal bytes, literal and resolved symlinks, guest denial despite native readability,
shared and independent open cursors, readonly refusals and descriptor retirement.
The second actor deliberately lost confinement for one read, observed `EPERM`
without altered output, and remained withdrawn with `EUCLEAN` after restoration.
It makes no confidentiality claim during the deliberately unconfined interval.

## Source and output bindings

Each attempt binds 94 inputs to its exact source: 75 server translation units,
generators, headers and fixture inputs; 11 shared native files; eight VM recipe
files. The root server gitlink, server HEAD, full source membership, individual
SHA-256 values and compiled consumer digest are checked. Attempt 2's executed
consumer SHA-256 is:

```text
737acee8f07d806ebfe3a8d114fe2de68d9dfb710696512b2e5b86ca04ea61b8
```

Each attempt directory contains the host `report.json`, `guest-input.json`,
preparation/command receipts, before/after source and tool inventories, and the
seven exact files recovered from the offline guest disk. Every guest file was
reconciled to the host transport's recorded byte count and SHA-256, including
empty stderr in the passing attempt. Native stdout/stderr are also bound by the
guest and host reports. Workflow-added display newlines were removed only when
that exact length/hash reconciliation selected the result.

`job.log.gz.b64` preserves the complete GitHub connector's decoded job log as
UTF-8, compressed with gzip timestamp zero. It is not a claim about an unavailable
original binary HTTP payload. To recover it:

```python
import base64, gzip
from pathlib import Path
p = Path("attempt-2/job.log.gz.b64")
raw = gzip.decompress(base64.b64decode(p.read_bytes()))
Path("attempt-2-job.log").write_bytes(raw)
```

The verification receipts record each decoded log's size and hash. The passing
log has 422,798 bytes and SHA-256
`00f7d1b0f99fe3ba15ffad893f3d74d2d185925329394e8fcf60c21da5485e79`.

Private procfs verification/removal fields occur in the namespace, native and
guest receipts. The host validator requires them but does not duplicate them
as top-level host report fields. All actor, sibling, namespace, EROFS/procfs,
fixture and VM cleanup observations passed; outer mounts and inputs were stable.

## Local results and publication

[local/validation.json](local/validation.json) inventories preserved local logs,
command/source receipts and scope. It records 240 authority/record controls and
157 path controls before/after, 218 open-description controls, 57 generation
cases, 28 protected-generation controls with private Clang 19, the strict new
consumer build and actual ordinary refusal, eleven VM controls, and twelve
publication-helper cases. The original compiler and publication regression
failures are preserved alongside their focused corrections or scoped reruns.
The magic-guard directory preserves the actual compiled helper's before/after
invalid-FD and wrong-filesystem observations.

The publication receipts preserve the four completed implementation/correction
uploads. They bind local candidate trees, canonical remote commits, parents and
leased ref readbacks. Completed uploads must not be replayed. The final results
checkpoint leaves all 94 passing native inputs unchanged and adds the separately
tested partial-checkout publication fix plus reports and evidence.

## Scope

This is actual Linux component evidence using production filesystem translation
units and the existing bounded Process/Thread fixture. It does not run Darling
or attach an authenticated guest syscall caller. The capture-before-ID-change
fixture does not qualify uninterrupted production startup confinement. Native
image protection, source-FD mounting and private exposure are trusted harness
responsibilities. No production selector, public guest FD ABI, writable-overlay
qualification, Darwin exec or upstream sudo qualification is supplied. All ten
wider fields remain false in all three result layers.
