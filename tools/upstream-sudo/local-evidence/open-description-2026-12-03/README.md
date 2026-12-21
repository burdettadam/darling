# Internal regular-file open-description evidence

This directory preserves the frozen OFD candidate before composition with the
separate image-capacity unit. Its parent is `e71d4d8961414a502c8034f5d9ea3185465753c5`.
The final candidate contains 16 changed/new files. No native binaries are stored.

## Qualified checks

| Check | Result | Scope |
|---|---:|---|
| Focused ordinary driver | 218/218 | Actual description, Process, authority and filesystem operations |
| AddressSanitizer and UndefinedBehaviorSanitizer | 218/218 | Same focused driver; leak scanning disabled for the demonstrated runtime limitation |
| Existing authority/records/account/path-bound driver | 232/232 | Legacy behavior, record operations, mutation failure and path bounds |
| Actual CMake targets under Clang 19 | 2/2 CTests | Existing Process 146 controls and new description 218 controls, using normal parent definitions/warnings/includes |
| Production translation units | 6/6 | Actual Process/Thread headers, normal Clang 19 flags and 48 dependencies captured before compilation; no link or guest claim |

The CMake fixture adds the actual server test directory. It supplies the normal
parent generated-header include as an ordinary inherited input and creates the
normal parent target guard, exercising the target's SYSTEM include treatment.
The actual normal generated RPC headers stay unchanged. This is a focused
target build, not a complete Darling build.

## Preserved failures and qualification limits

The first focused run printed 200 PASS controls but is not a stable-input result:
the real publisher and payload helper changed during its execution. Both source
versions are preserved. The later 218-control ordinary run was stable.

Enabling LeakSanitizer printed all 218 behavioral PASS checks and then produced
a fatal runtime error at exit, including its ptrace incompatibility hint. A
minimal separate program reproduced that failure without project code. The
unchanged candidate passed with AddressSanitizer and UndefinedBehaviorSanitizer
still fatal on errors and only leak scanning disabled. This evidence does not
claim a successful leak scan or diagnose an actual project leak from that fatal
runtime message.

The first attempt to launch the existing authority runner directly failed
because that tracked shell file is not executable. No test binary ran. The
original launch error is retained; invoking the existing script through `sh`
passed. No source or file-permission change was used for that retry.

Exact pre-run snapshots exist for the nonqualifying/failing executions. Their
candidate deltas reconstruct against recorded Git parents, and needed modified
source bytes are stored by SHA256. No failing candidate is inferred from the
later live checkout. The final frozen full source overlays are under
`final-candidate/server`; their hashes are in `final-candidate-manifest.json`.

## Reading the records

`receipt.json` is the index. Each `executions/<name>/execution.json` contains
the exact argv, working directory, explicitly selected environment, toolchain
versions, and recorded outcome. `source-manifest-links.json` points to the
deduplicated before/after source manifests. The ordinary and sanitizer sources
were unchanged during their accepted executions. One authority documentation
paragraph was updated afterward; final production compilation captured all
16 final files and code/test bytes remained unchanged.

The candidate keeps startup attachment, public RPC, native FD export and actual
fork/exec activation closed. The production activation result remains
`EOPNOTSUPP`. The host lifetime adapters are explicit; these checks do not prove
guest lifecycle execution or a complete POSIX descriptor ABI. The subsequent
capacity composition must retain a separate combined source binding and gate.
