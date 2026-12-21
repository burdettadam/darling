# Normal CLI build and private installation — 3 December 2026

**The full normal CLI build and private DESTDIR installation pass at root
`c91f648f8e7427407c8f36ced06da10fe126c350`, server
`e71d4d8961414a502c8034f5d9ea3185465753c5`, and XNU
`59c72a5cbc6a9e666aa321ad0177ed15878c06eb`. The sudo replacement remains
NOT_QUALIFIED.** This closes the outstanding normal compilation and staging
work for that exact composition. It supplies neither guest execution nor a
complete authored image.

The [closed evidence](local-evidence/normal-cli-completion-2026-12-03/index.json)
retains complete text logs, source/tool/environment receipts, configured output
graphs, installed catalogs, namespace inventories and reconstruction hashes.
Large text records are split into bounded UTF-8 parts. Native executable
artifacts are identified by hashes; their binary contents are not in this
checkpoint.

## Exact observations

| Source composition | Normal build | Private installation | Authored coverage |
| --- | --- | --- | --- |
| Historical root `1d8f70d`, server `7231367` | Attempt 9 passed, 369.227 seconds | Passed, 9.014 seconds | 523 of 11,847 guest paths |
| Root `57d514c`, server `be08b11` | Failed: Process/Thread host stand-in class tags | Not attempted | No installation result from this tuple |
| Root `520b102`, server `7bdf81a` | Failed: inherited generated RPC header treated as ordinary header | Not attempted | No installation result from this tuple |
| Root `c91f648`, server `e71d4d8` | Passed at 100%, 79.283 seconds | Passed, 7.900 seconds | 678 of 11,847 guest paths |

Every completed normal build and install is tied to its own source receipt.
The final lane has **147 exact, clean selected repositories**, with all selected
pins and scoped source bytes unchanged during execution. The normal graph
compiled the real production Process/filesystem translation units and linked
`darlingserver`; the result is not inferred from a reduced host fixture.

These are incremental executions of the existing configured normal build,
using the previously recorded private prerequisites, Clang 19.1.7, CMake
3.31.6, two build jobs and the fixed 3 GiB free-space reserve. They are not
clean-from-empty toolchain/bootstrap measurements. The final full-build log
SHA-256 is
`5d41cf6eb5282f0075b430358778577eef3a12aca787c7509798c76553ff76df`.

## Build failures and corrections

The historical normal-build lane first lacked selected public IOKit headers.
IOStorageFamily `33178aef` supplied the declared IOStorage headers. The next
full attempt progressed to 81% and linked the actual server, then failed on
`IOKit/network/IONetworkData.h`. IONetworkingFamily `28afb431` supplied its
declared headers and SDK links. A preprocessor-only check covered the remaining
affected IOKit translation units before the full build resumed. Header
materialization preserved repository pins and source cleanliness. No
application-specific code or runtime workaround was added.

The exact `57d514c`/`be08b11` full build then exposed a host-test definition
mismatch that the earlier GNU host driver did not diagnose: the test stand-ins
used `struct Process` and `struct Thread`, while the real headers forward
declared classes. Server `7bdf81a` uses matching class tags and explicit public
sections. The exact predecessor fails with Clang's mismatched-tag diagnostics;
the corrected Clang driver passes all 146 controls. This correction changes no
production behavior and disables no warning.

The next full build at `520b102`/`7bdf81a` exposed a distinct include-order
problem. The standalone fixture marked its generated RPC directory as SYSTEM,
but the enclosing normal server build also provided another generated directory
as an ordinary include path. Clang selected that header first and rejected its
unused static helper under `-Werror`. Server `e71d4d8` marks the inherited
generated directory SYSTEM for this host target only, guarded by the enclosing
RPC generator target. The actual normal target compiled in 12.035 seconds and
its registered CTest passed 146 controls. The C and C++ warning flags remained
byte-identical. The subsequent complete normal build at `c91f648` passed.

The unsuccessful executions remain separate evidence. Earlier full attempts
5–8, the two recent exact-tuple failures, and the independently tested small
corrections are preserved. Attempts 1–4 remain in the preceding published
typed-resume checkpoint. A historical log classifier's false match on an
Objective-C `error:` parameter is retained alongside its corrected diagnostic
assessment; it is not presented as the build's actual failure.

## Actual installed namespace

Both completed stages contain the same number and kinds of guest paths:

| Observation | Count |
| --- | ---: |
| Nonroot guest paths | 11,847 |
| Directories | 993 |
| Regular files | 9,578 |
| Literal symlinks | 1,276 |
| Unique native objects, including the root | 11,848 |
| Native hard-link groups | 0 |
| Regular payload bytes | 269,552,627 |

The final stage has **678 authored paths**: 137 `cli`, 377
`cli_gui_common`, 143 `core`, three `core_native`, and 18 `system`. All authored
paths are present with the declared object kind and literal link text. There
are no duplicate declarations or shape mismatches. The normal payload producer
recorded 296 declared regular-file payloads.

The earlier 523 declaration records are unchanged. The intervening root work
adds 155 records: 149 files, four directories and two literal links. No guest
path was added or removed between these stages. Payload hashes for `usr/lib/dyld`
and `usr/lib/system/libsystem_kernel.dylib` changed; the exact byte-level delta
is recorded. Equal namespace counts are not a byte-identical-image claim.

All observed stage owners are the ordinary native user, 1000:1000. These are
native observations, **not guest UID/GID policy**. Guest owners and modes remain
explicit authored declarations. The final install has zero CMake warnings,
including zero instances of the historical CMP0012 component guard warning.

## Remaining image work revealed by the census

At this tested composition, **11,169 paths lack authored metadata**. Producer
mapping assigns 10,958 to a single producer, leaves 208 unresolved, and finds
three with ambiguous multiple producers. Major remaining families include
terminfo, Vim runtime, libc locales, zsh functions, curl documentation, groff
resources and file magic. The complete per-path evidence retains these
distinctions; a source-family estimate is not a declaration.

The tested tuple's publisher limit is 4,096 entries and its authority limit is
1,024 objects. The actual image exceeds both. There are no hard links that could
reduce the observed 11,848 unique objects. Raising a parser count alone would
also expose descriptor pressure: the original typed reader and authority retain
separate native references to the same objects. The subsequent bounded-capacity
development unit addresses that issue separately and must carry its own source,
resource and lifecycle controls. It does not retroactively change this tuple's
limits or make the partial catalogs complete.

The staged image is held in a fresh private DESTDIR. Existing staging guards
skip host shutdown and native capability assignment under that nonempty prefix.
Their bytes match the previously reviewed installation guards. No system
installation, installed-program execution, guest launch, full-image publication
or generation selection was performed.

## Qualification and authorization

The user authorized continued implementation, testing and publication to their
forks. The completed work stays on the existing development branches. The
protected integration and upstream-fix refs remain unchanged. No upstream PR,
issue, comment or message was created, and this lane used no hosted CI,
artifact upload, paid runner or cache.

The last independent guest result remains candidate18 at root
`092e31bc8e46d751a4eddfbeb335c1da5c266bf7`, run `47006150795:1`, job
`143911697024`: **9 passed / 10 failed / 5 not run — NOT_QUALIFIED**. The
normal-build and private-install results do not replace that result.

The held libkqueue process-event repair and separate native StackPool failure
handling draft were not reopened or modified. Their prior automatic approval
review rejections remain separate constraints. Current host component checks
may exercise already-published code; they do not authorize or qualify the held
drafts.

Provenance: public Darling repository producers, declared public headers,
actual normal build commands and ordinary private installation observations.
No restricted Apple implementation, binary disassembly or crypto source was
used. Implementation, validation and this record were AI-assisted.
