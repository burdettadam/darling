# Native capture compiler-driver correction — 3 December 2026

The first hosted attempt failed before native launch. This is a build harness
failure, not a successful or failed observation of the native transition.

- Root: `96697e54bc9630babe12770b4e761d2d2eae98a6`.
- Server: `6cf95cf0b66e6ffee2af93402a830cd52e6af8b0`.
- [Run 47282784141](https://github.com/burdettadam/darling/actions/runs/47282784141),
  job `144872172900`, attempt 1, `capture_transition`: failed.
- Dependency setup and two actual ordinary launch refusals passed.
- The compiler resolved to Ubuntu Clang 21.1.8's `clang` binary. Invoking that
  resolved name instead of `clang++` omitted C++ runtime linking.
- `report.json` has `native_launched=false`, `native_capture_observed=false` and
  every broader qualification field false.

The correction retains `/usr/bin/clang++` as the invocation while recording the
resolved executable separately for the tool hash. It changes no production
server behavior and weakens no native requirement. The new regression uses
the controller's actual compiler-selection helper through a `clang++` symlink,
links an executable that uses `std::cout`, runs it, and checks its output.
With local Clang 19, the preceding resolved-driver invocation fails this real
link; the corrected regression and both ordinary launch controls pass (three
tests in 1.143 seconds). The original local outputs are retained here.

`job.log.gz.b64` is base64-wrapped deterministic gzip of the complete original
job log returned by GitHub. Decoding and decompression restore 603,603 bytes with
SHA-256 `891c16dc7a5581a43f6e20bb606b8dc28186bb0a304f04581da7c582924a234d`.
It retains the full linker output without enlarging a text publication blob.
`report.json` is extracted from the named job-log group with timestamp prefixes
removed; it is not a reconstructed result.

No native-root success, guest behavior or sudo acceptance is claimed by this
correction. The focused hosted rerun is required for the native component.

The subsequent focused run passed; its distinct result is preserved in the
[native qualification receipt](../native-capture-qualified-2026-12-03/README.md).
This original failed receipt remains unchanged.
