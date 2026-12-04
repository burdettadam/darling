# Libarchive installation evidence

These are compact copies of the current work's actual local results, not a
historical validation suite. Root implementation `aeedc21df26b332f12751b05c5c2c08f4dead4e6`
and published certificate provider `41a7d1cb2d296c5cff9d3ae8872f27872cb31313`
compose the normal integration. Final report/evidence edits do not change the
tested implementation.

`normal/receipt.json` records the exact normal configure, two resource archive
targets and four CTest commands, timings and original output hashes.
`normal/focused-tests.xml` contains all four passing CTest results.
`normal/selected-install.json` records the private installation of the actual
normal archives and comparison of 315 selected entries plus five shared
ancestors with their archive bytes and configured metadata.

`focused/` retains the initial eight adapter tests, four affected source-ancestor
checks, hostcert controls, and certificate producer outputs. Certificate baseline
and directory-before outputs are deliberate before-change discriminators. The
first certificate run includes the accidental inherited-test discovery failure;
the second is the final five-case producer run. Original outputs are preserved,
including failures, rather than replaced with a reconstructed success report.
The filename/hash list in `files.json` identifies the copied outputs.

The two CMake semicolon failures and explicit unsupported-name boundary are
described in the parent result report and pinned by the current integration
fixture. Isolated generator-reproduction inputs remain locally under
`/workspace/scratch/79e0bb195ad2/libarchive-proof/cmake-semicolon`.
The larger reproducible certificate fixture trees were retired after their
original command records were preserved under
`/workspace/scratch/79e0bb195ad2/certificate-archive-evidence/compact`.

This evidence covers native packaging and installation only. There was no full
CLI installation, complete image admission, native-root activation, guest
execution, hosted workflow or AWS provisioning. Upstream sudo is NOT_QUALIFIED.
