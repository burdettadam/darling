# Compression qualification

Run the actual Compression API regression tests on Linux without installing Darling:

```sh
git submodule update --init src/external/lz4 src/external/lzfse
bash tests/compression/host-check.sh
```

Requires a native C compiler, zlib, liblzma, and Brotli development packages.
On Ubuntu 24.04: `sudo apt-get install gcc zlib1g-dev liblzma-dev libbrotli-dev`.
The native test uses the pinned LZ4 and LZFSE source submodules and native
system zlib, liblzma and Brotli. Darwin header annotations are no-ops in this
test only; the production API is unchanged. For i386 install the corresponding
32-bit native development libraries and invoke with `CFLAGS="-O2 -m32"`.

To compare the old and new LZ4 backends under identical host conditions:

```sh
python3 tests/compression/benchmark.py a1d7b526fbac2305b0b2522687cc354aa699b844
```

This measures median encode/decode throughput across five trials for
repetitive, mixed and random 4 MiB inputs; compressed sizes and round-trip
validation are included. Synthetic measurements are not predictions of
Darling guest performance.

The native suite covers LZ4/LZMA buffer compatibility and Brotli, ZLIB, LZMA
and LZFSE streaming. It does not validate Mach-O linking, dylib exports,
guest architecture slices, or package installation. Build and run the same
test programs inside Darling before integration.

The remaining generic codecs already delegate to upstream libraries (zlib,
liblzma, LZFSE and Brotli). The LZFSE streaming adapter handles the public
buffer/stream API mismatch; retain it until an equivalent maintained
backend is demonstrated. Raw and streaming LZ4 API expansion is a separate
compatibility task, not part of codec replacement.
