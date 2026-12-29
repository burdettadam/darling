# ASTC LDR decoding for ImageIO

Darling links Arm astcenc 5.7.1 (Apache-2.0) from the pinned
`src/external/astcenc` submodule. Initialize it with
`git submodule update --init src/external/astcenc` from the repository root.
Redistributions must include Arm's license and applicable notices.

The C API in `include/texturecodec/texturecodec.h` accepts 2D LDR data in
all 14 standard footprints. The adapter keeps one single-threaded context
per calling thread, replaced when footprint or profile changes. A cold
decode pays for context construction. The full library is required for
block metadata even though each context is decode-only.

Darling owns the file header parser, ImageIO's relaxed constant block rules
and UNORM16 rounding, and the error report. Cropped blocks and potential
magenta errors require metadata to distinguish legal magenta from malformed
blocks and HDR partitions. ImageIO uses that report to blank invalid images.

The 16-bit block API uses Arm block metadata for interpolation before byte conversion.
It distinguishes malformed blocks and HDR texels, preserving UNORM16 void extents.

Run `make test` here or `ctest -R texturecodec` in the Darling build.
The fork's ASTC workflow also checks pixel and error-count parity against
a historical checkout, benchmarks identical stripped host harnesses and
runs `tests/src/imageio_astc_source.c` in the x86_64 guest. The benchmarks
use seven batches, reporting median warm microseconds per image. Large
inputs repeat the vector's block stream. The executable sizes include the
harness and exclude shared libraries.
