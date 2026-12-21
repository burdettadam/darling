# PBZX qualification (experimental)

Do not replace the installer PBZX reader or change the production dependency
until this standalone gate passes. The current pinned libarchive fork handles
XAR/CPIO/GZIP but does not contain a PBZX filter.

The public proposal [libarchive #2857](https://github.com/libarchive/libarchive/pull/2857)
was examined at contributor commit `690b9e92a07f2934f7f8abf37340f054002c0648`.
Credit for the proposed framing filter belongs to its contributor. The fixtures
here are independently generated using the Python standard library and
Darling's existing synthetic XIP layout; no private Apple code was used.

## Observations

An isolated execution of the proposed framing filter with a memory-input shim,
followed by a Python standard-library XZ decode where applicable, reproduced
single raw, single XZ, concatenated XZ and legacy single-chunk XIP cases.
Mixed raw/XZ in either order did not produce the expected decoded bytes.
The framing layer rejected truncation and a trailing partial header but
accepted mismatched decoded lengths and the unqualified pbzz spelling.
The filter bidder also claimed a tar whose first filename begins with pbzx.
These are isolated observations, not a full build or qualification of that PR.

Darling's legacy XIP synthetic fixture sets the first chunk field to zero
(flags-style final chunk); the explicit-size fixtures instead describe the
expected decoded chunk length. A future reader needs to distinguish these
layouts without silently accepting corruption. Neither the synthetic legacy
fixture nor the modern fixtures establish comprehensive real XIP compatibility.

## Running the gate

Use an actual libarchive build with experimental PBZX support, including XZ,
not an external command or a substitute decoder:

    CXXFLAGS="-I/absolute/path/to/libarchive/include" \
      LDLIBS="/absolute/path/to/libarchive/lib/libarchive.so" \
      sh tests/pbzx-probe.sh

Set the runtime library search path if necessary. The probe uses libarchive's
public reader API and verifies the selected filter, exact decoded bytes,
terminal status, malformed-input rejection and tar disambiguation. Eight positive cases, eleven rejection cases, one unsupported-magic
nonclaim case, and one tar collision constitute the expanded gate.
On ordinary libarchive without PBZX, the tar and unsupported-magic nonclaim
cases pass; the PBZX cases intentionally fail. This gate is not part of the current
pinned host qualification.

## Proposed upstream work

* Qualify only the known pbzx framing; do not claim pbzz without evidence.
* Use stronger header bidding to avoid treating ordinary tar as PBZX.
* Decode XZ chunks independently using libarchive's existing XZ/LZMA machinery
  (or liblzma), and pass through actual raw chunks in stream order.
* Enforce decoded length and complete chunk consumption for explicit-size
  framing; retain documented legacy flags behavior where supported.
* Expand real-world XIP, boundary-size, malformed and streaming fixtures.
* Keep the changes isolated in a fork and offer upstream collaboration after
  the gate passes; do not pin or ship the proposal yet.

## Experimental implementation

The patch in this directory is based on the public proposal's BSD-licensed
filter and preserves its contributor copyright. It applies to the exact
GZIP-fixed fork pin e41fe436f23551ac79c6702f91dc00f161e93b1f. It decodes each
compressed chunk independently using liblzma, with bounded 16 MiB decoded
blocks and a 128 MiB decoder memory limit. It checks consumed and generated
lengths, rejects unsupported magic at bidding, and handles the known legacy
final-zero flag. The declared-size case treats equal lengths as raw. Other
legacy layouts and real-world XIP files still need qualification.

Run `sh qualify-pinned.sh` from an initialized Darling checkout to build the
patched source in temporary storage, run the upstream GZIP regression,
21 PBZX filter checks and the full CPIO suite, including eight PBZX/CPIO
integration checks. The candidate detects PBZX only when the experimental
header defines its filter code; it spools the full decoded stream before
exposing CPIO entries. The production dependency and installer are not
changed. Do not treat this as an upstream-ready or production-ready patch.

The isolated filter shim with real liblzma passed all 21 cases locally;
full-library qualification is performed by the experimental host workflow.
The separate fork branch could not be created via the GitHub connector (403),
so development is staged here pending successful qualification and fork access.
