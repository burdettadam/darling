# Public Mach memory exercise: local preparation

This preserves the original preparation receipt and logs for source commit
`d735ad2555070092da1439ac9d5812e1267d1ef2`, based on
`f2b48a1d4b0671596078fe61cd7609ce27e4ca30`. All seven source-file hashes in
`preparation.json` were checked against that commit while packaging.

The ten focused execution-receipt/recovery controls passed. The portable helper
compiled with GCC, and seven existing or invalid argument cases matched the
baseline's exit status, stdout and stderr. The initial five-control baseline
and intermediate seven-control output are retained as well.

`guest-compile.log` preserves the failed Mach-O syntax attempt: local `clang`
was absent, producing exit status 127. These are local preparation results;
Mach-O compilation and guest runtime remain unqualified for this candidate.
The earlier source-bound initial-bootstrap result is separate evidence.

`evidence-manifest.json` records original byte counts and hashes. Logs and the
original JSON receipt are copied without byte changes. Disposable host helper
executables are recorded by hash, rather than included as runtime payloads.
Run `sha256sum -c SHA256SUMS` in this directory to check every packaged member.
