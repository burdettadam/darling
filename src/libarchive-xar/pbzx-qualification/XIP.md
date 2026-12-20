# XIP payload reader

The existing xip_extract_cpio command contains another custom PBZX/XZ decoder.
With DARLING_ARCHIVE_CONSOLIDATION=ON the proposed command uses the private
libarchive backend for both XAR and PBZX, retaining the same stdout CPIO
contract consumed by unxip. The original source still builds by default.

It requires one exact regular Content entry, verifies complete reading of the
declared member and its archive checksum through libarchive, and spools the
decoded CPIO before emitting stdout so malformed streams cannot send a valid
prefix downstream. This is not Apple signature or trust-chain verification;
it preserves the archive-integrity boundary, not a signature policy.
Temporary disk space proportional to the decoded payload is required.

Synthetic qualification includes four positive mixed and legacy-framing XIP
containers and eight negative truncated/trailing, checksum, missing exact
Content and duplicate Content cases. Guest runtime and real XIP qualification
remain required before removing the old command. No private Apple code was used.
