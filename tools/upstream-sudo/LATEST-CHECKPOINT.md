# Latest sudo development checkpoint

## 2026-12-21 · Qualification decision and maintainer referral

**NOT_QUALIFIED. Keep production sudo and privilege activation disabled.**
The upstream source remains at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

| Evidence | Verified scope |
|---|---|
| [Full acceptance 50570625126](https://github.com/burdettadam/darling/actions/runs/50570625126) at `11a588695ab6f8ef71ce84c859eea7bf09fd47fd` | 9 passed, 11 failed, 4 unrun. CLI, sudo build and ordinary account checks passed. Guest stat reported `0:0:104755`. Direct sudo stopped before policy evaluation with nonzero effective UID. |
| [Returning exec 50578162952](https://github.com/burdettadam/darling/actions/runs/50578162952) at `0acebad7e8a29ab6701656efbc89863da23e8ab7` | Native E2BIG observed. The separate ordinary cancellation and retry checks passed. Credential transition qualification remains open. |
| [Ordinary guest 50762499547](https://github.com/burdettadam/darling/actions/runs/50762499547) at `5c6660f78dcfdfab863c9e70addfbc008b16c5b2` | All 32 waits completed after [interrupted reporting](https://github.com/burdettadam/darling/actions/runs/50758392137). Unmodified sudo refused ordinary execution with launcher and guest exit 1. Both visudo input checks passed. |

**Separate maintainer review required.** Decide which guest ownership records
and completed image replacement events may establish execution identity.
The ordinary observer saw `issetugid()` change from 0 to 1 during launcher ID
setup and remain 1 through direct and shell entry. That observation alone
does not explain the full run's effective UID. The [saved-ID decision](credential-saved-ids/APPROVED-DEVELOPMENT.md)
does not authorize privileged execution.

Require one matching source and runtime cohort for [acceptance](acceptance.py),
including persistent ownership, [fork and exec boundaries](credential-completion/TRANSITION-BOUNDARIES.md),
direct policy, PAM authentication, authorized commands, normal delivery and rollback.
Keep host identity and guest isolation unchanged. No approval is recorded here.

## 2026-12-15 · Managed file ownership verified in the returning guest

**NOT_QUALIFIED**. Production selection and privilege activation remain off.
[Run 49565608540](https://github.com/burdettadam/darling/actions/runs/49565608540)
tested Darling `f376ee0afa569c317dc502f4804181f2bc500183`, XNU
`116d3d667f810090211b96f64c4d87e5c8819f67` and Server
`011323f6ec1201d9a581910064e3c8dce5aab329` on Linux 7.3.7 KVM.
Before its first marker, the returning caller required stat, fstat, getattrlist
and fgetattrlist to agree on the fixture's device, inode, UID 999, GID 888 and
permissions. All five cases passed, including E2BIG, one cancellation, owner
retirement, same-PID retry and cleanup. The recovered 44,301-byte format-15
result matched its SHA-256. The full native report was excerpted.

The selected read-only fixture has an explicit reporting policy. Normal
installation ownership, copy-up, privilege transitions, PAM and unmodified
sudo execution still require independent qualification.

## 2026-12-14 · Returning exec passed in the Linux 7.3 VM

**NOT_QUALIFIED**. Production selection and privilege activation remain off.

[Run 49437217575](https://github.com/burdettadam/darling/actions/runs/49437217575)
tested Darling `f787c0176f29b756e6b650990d4efe5d7819857c`, XNU
`30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. The subsequent CI merge
`19f3973e46b4ed01254d0e26250710dad94e9ded` was outside this run.

- **Guest validated** on Linux 7.3.7 with KVM. All five cases completed.
  Attempt 1 returned E2BIG, cancelled once and kept the predecessor usable.
  Attempt 2 replaced the image in the same process. Both owners retired,
  children were reaped and the namespace and fixtures were cleaned up.
- **Transport verified** after the overflow in run 49185866843. The namespace
  used 231182 of 256000 bytes. The full format-15 export used 44303 of 49152.
  The offline reader matched the export hash, sizes and five returning stages
  after accounting for paired masked markers in Actions logs. The complete
  native report was unavailable for independent comparison.
- **Remaining**. Linux actor UID 1001 used the fixture's guest UID 0 throughout.
  Non-root guest behavior, general retirement and signals, clean CLI installation,
  unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` in the installed
  guest, ownership and authorization review and full acceptance remain open.

## 2026-12-14 · Check launchd and shellspawn before the guest shell

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `1b4d3d179969bee1ded8e07c95fc76d2b17e072e`](https://github.com/burdettadam/darling/commit/1b4d3d179969bee1ded8e07c95fc76d2b17e072e)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Unmodified sudo stays at
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

- The old startup check passed without `/sbin/launchd`, `/usr/libexec/shellspawn`
  or `/usr/lib/libbsm.0.dylib`. DarlingServer starts launchd and the launcher
  waits for shellspawn. The [manifest](manifest.py) now includes both programs
  and the extra library in receipts, startup inspection, package checks and
  the `--guest-startup` link diagnostic.
- Focused CLI builds resolved 317 launchd imports and 61 shellspawn imports
  in both system and isolated layouts. Each layout passed link checks for
  eight images and the sudoedit link. A temporary archive covered 54 guest
  images and 356 library loads. All 58 runtime file hashes were recorded.
- 158 focused host tests passed from Git. No guest or installed package
  ran. Service configuration, actual startup, the live report size, returning
  exec, cancellation and retry, child retirement, guest signals, complete CLI
  and package testing, ownership and provider review remain open.

## 2026-12-14 · Verify the loader for both returning-exec images

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `0bdbb834ac8508e3dd66d266ce1b25a6d2219477`](https://github.com/burdettadam/darling/commit/0bdbb834ac8508e3dd66d266ce1b25a6d2219477)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Unmodified sudo stays at
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

- The [returning builder](initial-macho/build.py) now checks both requests
  for `/usr/lib/dyld`, the packaged loader's hash, Mach-O type, identity
  and required libraries. The earlier check accepted both misdirected
  requests, a different loader ID, an executable in place of dyld and
  a loader changed after the manifest was recorded.
- A temporary package using refreshed kernel, dyld and mldr outputs
  passed with freshly built and ad hoc signed caller and replacement.
  All five incorrect variants failed. This used focused build caches.
- All 36 tests in the returning workflow's focused step passed locally,
  along with 112 initial Mach-O, 12 managed workflow and 10 diagnostic
  tests. The 90 VM inputs hash to
  `90187308076521376c3bc4cf214c7b2252b5a52614c14157387945a499b4443b`.

No hosted workflow or guest ran. The actual report size, returning exec,
cancellation and retry, child retirement, guest signals, complete CLI and
package testing, ownership and provider review remain open.

## 2026-12-14 · Check sudo option diagnostics through Darling libc

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `03ae410c59a9ef37cf16c66b52332cff268d3082`](https://github.com/burdettadam/darling/commit/03ae410c59a9ef37cf16c66b52332cff268d3082)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Unmodified sudo stays at
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

- The [loader parser test](../../tests/mldr/exec-transition.md#actual-source-controls)
  now uses `warnx` from Darling libc `17773d855960ebfc35169fadb7060c89c46037fa`.
  The old host reporter printed a carriage return and byte 0x01 literally.
  Darling renders them as visible escapes. The checks also require the
  normalized program name, usage line, empty stdout and exit 1 for missing
  arguments and disallowed values.
- A private Linux replay retargeted Darwin-compiled sudo parser, hook and
  name routines and Darling libc objects. It passed 86 checks, including
  five diagnostic cases across eight invocation names. Host stdio and
  native utility support remained in use.
- The clean host test passed all 86 with GCC, Clang and GCC with ASan
  and UBSan. GCC warns about the unused vasprintf result in pinned err.c.
  The host getopt control passed 46. The workflow's loader command passed
  264 checks locally, and 27 workflow and returning-exec controls passed.
  The loader test script was the only changed input among the 90 VM files.

No guest ran. Live report size, returning exec, cancellation and retry,
child retirement, signals, full CLI build, installed package validation,
ownership and provider review remain open.

## 2026-12-14 · Verify guest libraries before sudo delivery

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `0a3bce778695773b6d415f4eace7f1991c861dac`](https://github.com/burdettadam/darling/commit/0a3bce778695773b6d415f4eace7f1991c861dac)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Unmodified sudo stays at
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

- [Startup and delivery inspection](DELIVERY.md) now use the package
  check for image type and install name. The previous startup check
  counted all 46 dependencies with libSystem substituted for ncurses
  or cat substituted for libsystem_kernel. Both substitutions now fail.
  A symlink to a matching library still passes.
- Both Darwin layouts passed link checks for eight images and sudoedit.
  The temporary archive covered 51 images and 352 loads. All 153 focused
  host tests passed from Git.
- The older full CLI inventory at `c91f648f8e7427407c8f36ced06da10fe126c350`
  contained 52 of today's 53 guest-tree paths. It predates
  libsystem_eligibility. Both focused builds staged that library under
  the core component in temporary directories and matched its install name.

No guest or package manager transaction ran. A current full CLI build,
live report size, returning exec, cancellation and retry, retirement,
signal delivery, installed package tests, ownership and provider review
remain open.

## 2026-12-14 · Report namespace overflow when the returning result is absent

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `ba0e01a01177cd73950e9cc54eb411f5ad764b1c`](https://github.com/burdettadam/darling/commit/ba0e01a01177cd73950e9cc54eb411f5ad764b1c)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Unmodified sudo stays at
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

- When a namespace refusal prevents export, the [returning reader](composefs-backing/recover-server.md)
  with `--check-sizes` now reports the original size, the smallest attempt
  if recorded and the excess. It requires a complete failed native report.
  The command still fails and writes no result.
- In three local replays through the workflow logger, 256000 bytes fit
  and 256001 failed after regrouping. All six reads of these refusals
  reported one byte over, with and without a supplied native report.
  Timestamped controls without regrouping reported only the original
  size and excess. All 108 focused tests passed from Git.
- In 64 additional shutdown models, reports of 250383 to 255898 bytes
  crossed the Linux pipe, restored the exact evidence and stayed failed.
  Both limits and all 90 VM and 122 Server inputs stayed unchanged.

Run 49185866843 recorded no exact namespace size. No new guest ran.
Live returning exec, cancellation and retry, retirement, signal delivery,
installed CLI and package tests, ownership and provider review remain open.

## 2026-12-14 · Verify sudo closefrom bindings and sparse descriptor cleanup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `650a9493dba729c020017959163fa94e8a0ca847`](https://github.com/burdettadam/darling/commit/650a9493dba729c020017959163fa94e8a0ca847)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [link checker](../../tests/mldr/check-sudo-parser-link.py) now verifies
  the upstream closefrom test's own Mach-O bind records against libSystem
  and libsudo_util. It rejected simulated wrong providers for pipe and
  sudo_closefrom and a missing fcntl binding. Both utility layouts passed
  with 40 parser imports and 47 combined probe imports.
- All five upstream closefrom checks passed in seven host builds, first
  with a pipe and again with 192 additional descriptors in two ranges.
  The first call marked all 192 close-on-exec and left both pipe ends
  unmarked. The second marked both ends and the pipe remained usable.
  Each replay required four proc_info calls and excluded fallback paths.
- Both layouts passed the full link check for eight images and sudoedit.
  The uninstalled inventory covered 51 images and 352 loads. All 152
  focused host tests passed from Git.

The replay used unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
and libproc code compiled for Darwin, then retargeted to a Linux host
adapter. No guest or installed CLI ran. Live report size, returning exec,
descriptor inheritance, cancellation and retry, child retirement, signals,
package validation, ownership and runtime provider review remain open.

## 2026-12-14 · Check sudo relay cleanup when a pipeline reader exits

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `3b79a187dbad86697e54bebae5e22d9dd459e338`](https://github.com/burdettadam/darling/commit/3b79a187dbad86697e54bebae5e22d9dd459e338)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [relay test](../../tests/mldr/xnu-exec-transition.md#native-sudo-relay-with-darling-reads-and-writes)
  now checks Darling reads and writes with unchanged sudo callbacks from
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. A full stdout pipe returned
  Darwin EAGAIN. A 4096-byte write succeeded before the reader closed.
  The next write returned EPIPE with a page still queued.
- Sudo retired both events, closed the input descriptor, preserved stdout
  and restored both default and ignored SIGPIPE dispositions. The native
  Linux control and three XNU adapter builds passed from Git, including
  GCC with ASan and UBSan. All 14 terminal checks passed in each adapter
  build. Three temporary controls detected absent write interception,
  an incorrect byte count and an incorrect error.

Linux supplied signal delivery. No CLI or guest ran. Live namespace size,
returning exec, cancellation and retry, child retirement, guest signals,
installed CLI and packages, ownership and provider review remain open.

## 2026-12-14 · Measure the remaining namespace report excess

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `fefab04a111f43190f9817e50901ca1524708ab2`](https://github.com/burdettadam/darling/commit/fefab04a111f43190f9817e50901ca1524708ab2)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- When every startup layout exceeds the remaining space, the previous
  [namespace diagnostic](composefs-backing/recover-server.md) reported only
  the original size. The failure frame now also reports the smallest
  verified attempt. The producer checks that expanding it restores the
  exact evidence. Both transport limits and all failure outcomes remain.
- In three local boundary models, reports of 256000 bytes passed and
  256001 bytes failed. The original layouts measured 328010 to 331992
  bytes at refusal. All 64 mixed retirement models retained their wire
  sizes, restored their evidence through a Linux pipe and stayed failed.
- A clean checkout passed 107 focused tests. The 90 VM inputs hash to
  `dbca023df0d6722809194b0d7cc1b21dfeab4a49a9eb18aa18c67a8522f154d3`.

Unmodified sudo stays at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
No live guest ran. Run 49185866843 supplied no exact size. Returning exec,
cancellation and retry, child retirement, signal delivery, installed CLI
and packages, guest ownership and provider review remain open.

## 2026-12-14 · Distinguish stat formatting from ownership differences

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `d2212fafbab712af59da6b19dad0ebed8bc03a57`](https://github.com/burdettadam/darling/commit/d2212fafbab712af59da6b19dad0ebed8bc03a57)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [Normal delivery results](delivery-runtime/results.py) still require an
  exact byte match. Reports distinguish row count, final newline, malformed
  rows and differing UID, GID or mode fields without repeating guest values.
  A clean checkout passed 152 focused host tests, including failure
  assertions in both JSON and JUnit.
- A Linux x86-64 host replay used the pinned `file_cmds` stat formatter
  (`faa0d0e8b55a34a5d0ef262e68470ac4053995c3`) and XNU's wide stat
  converter. The numeric output matched the file, directory and prefix
  state checks. This used host adapters and controlled inputs. No Mach-O
  guest ran.
- **Ownership review required.** The ordinary XNU converter assigns the
  caller's UID and GID. The replay preserved mode but reported the test
  caller for a differently owned file. Verify the selected guest ownership
  provider independently before qualification. No ownership or authorization
  behavior changed.

Unmodified sudo stays at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
Live report size, returning exec, cancellation and retry, child retirement,
signal delivery, installed CLI and packages, provider review and
qualification remain open.

## 2026-12-14 · Verify cat and stat before reading guest prefix state

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `2e31b9478c463f00326df8614adc5c1061da7aad`](https://github.com/burdettadam/darling/commit/2e31b9478c463f00326df8614adc5c1061da7aad)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [Normal delivery](run-delivery-runtime.py) reads prefix state before
  applying the system stage. The previous inspection passed without
  `/bin/cat` or `/usr/bin/stat`. Runtime receipts, package inspection and
  `--guest-startup` now cover both commands. Runtime and package checks
  share the library requirements for all four startup commands.
- Focused builds used unchanged sources from `text_cmds`
  `3edd740c82b8b87c17ec9cfaae7606f6176626df` and `file_cmds`
  `faa0d0e8b55a34a5d0ef262e68470ac4053995c3`. Both staged layouts
  resolved all 39 imports per utility. A temporary package resolved the
  `stat` alias to `/bin/stat` and passed inspection of 51 guest images
  and 352 library loads. The clean checkout passed 151 focused host tests.
- No guest commands ran. Confirm the complete CLI build, installed packages
  and actual prefix state output in a qualified guest.

Unmodified sudo stays at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
Live report size, returning exec, cancellation and retry, child retirement,
signal delivery, provider review and qualification remain open.

## 2026-12-14 · Verify the guest id command before sudo startup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `9ffd672e6532ef84b8d2fb4e2dc1e7fc65798f5b`](https://github.com/burdettadam/darling/commit/9ffd672e6532ef84b8d2fb4e2dc1e7fc65798f5b)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Runtime receipts and package inspection now check both startup commands,
  `/bin/sh` and `/usr/bin/id`. The link diagnostic checks both with
  `--guest-startup` and still supports shell-only checks.
- A focused build used unchanged `id/id.c` (blob
  `30031a00e55a6b4e47c0de70300612ca212aa06d`) from the existing
  `shell_cmds` pin `0898ceef526c0275cba3a893c21547f5979af88d`.
  Both staged layouts resolved 29 id imports and 201 shell imports.
  Static inspection verified 53 runtime hashes, 44 startup dependencies
  and 49 guest images in a temporary package. No guest program ran.
- The clean checkout passed 148 focused host tests. A complete CLI build
  and installed package still need verification.

Unmodified sudo stays at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
Live report size, returning exec, cancellation and retry, child retirement,
signal delivery, provider review and qualification remain open.

## 2026-12-14 · Check startup commands before applying the sudo stage

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `b9d9ba1e9c3037e480875143d6e929a0c1e511dc`](https://github.com/burdettadam/darling/commit/b9d9ba1e9c3037e480875143d6e929a0c1e511dc)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [Normal delivery](run-delivery-runtime.py) uses [the contract runner](contracts/run-contract.sh)
  to start the existing prefix with `/bin/sh` and `/usr/bin/id` before
  applying the stage. A synthetic inspection previously passed without
  either program. [The inspector](DELIVERY.md) now records the runtime-only
  startup dependencies and provides a standalone `inspect-startup` check.
- The clean checkout passed 146 host tests. Missing or changed startup
  inputs, a non-executable command and an incorrect image type were
  detected. A temporary copy of focused CLI outputs resolved 43 paths
  from the shell. The check reported the missing `/usr/bin/id` as expected.
- The focused cache omitted `shell_cmds`. Check a complete CLI containing
  the current pin `0898ceef526c0275cba3a893c21547f5979af88d` before
  drawing conclusions about the installed package. No guest program ran.

Unmodified sudo stays at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
Live report size, returning exec, cancellation and retry, child retirement,
signal delivery, CLI and package execution, provider review and
qualification remain open.

## 2026-12-14 · Check the dynamic loader requested by sudo and its shell

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `7182e7dc54949bee24346c5072cf83855f902928`](https://github.com/burdettadam/darling/commit/7182e7dc54949bee24346c5072cf83855f902928)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [loader](../../src/startup/mldr/loader.c) reads `LC_LOAD_DYLINKER`.
  The [delivery inspector](delivery.py) now follows that command separately
  from library imports, records the loader digest and verifies the
  `LC_ID_DYLINKER` identity. The [package inspector](package_artifacts.py)
  reuses the check for the guest shell and dyld.
- Both staged layouts of unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` passed link checks.
  Each had six executables requesting `/usr/lib/dyld`. The temporary
  48-image guest archive had the same shell request and loader identity.
  All 14 in-memory alternate paths were rejected.
- The clean checkout passed 141 host tests across delivery, manifests,
  runtime inputs, package artifacts, transactions and runtime reporting.
  Static checks used cached build products with refreshed loader objects.
  No installation or guest execution took place.

Live report size, guest returning exec, cancellation and retry, retirement,
signal delivery, installed CLI and package behavior, provider review and
qualification remain open.

## 2026-12-14 · Exercise sudo's event loop through Darling pselect

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `50f028d5c3199163e6eb20cd09a7ea40f90a23f2`](https://github.com/burdettadam/darling/commit/50f028d5c3199163e6eb20cd09a7ea40f90a23f2)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Both cached Darwin builds of unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` import
  `_pselect$DARWIN_EXTSN` in the event backend and utility library.
- The [monitor test](../../tests/mldr/xnu-exec-transition.md) now
  exercises the pinned XNU pselect and wait4 paths together under
  `--xnu-wait`. The error and retry sockets cross the 32-bit and 64-bit
  descriptor boundaries. The adapter verifies read and write readiness,
  event counts and the memory immediately after each Darwin set.
- Seven Linux host runs passed from Git. Two used libc and five used
  the XNU adapters, including both selected retirement orders under
  ASan and UBSan. Removing pselect interception or altering either
  guard in temporary controls caused the expected failure.

The host test has no live guest or production privilege path. Guest report
size, returning exec, cancellation and retry, retirement, signal delivery,
installed CLI and package behavior, provider review and qualification
remain open.

## 2026-12-14 · Observe child status through Darling wait4

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `642a8d00a4c7d411d626efd7f4976c4e1401d500`](https://github.com/burdettadam/darling/commit/642a8d00a4c7d411d626efd7f4976c4e1401d500)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [monitor test](../../tests/mldr/xnu-exec-transition.md) previously
  used Linux libc for all waits. The optional `--xnu-wait` path compiles
  Darling's wait4, option, signal and errno conversions and routes the
  unmodified sudo monitor's waitpid calls through them. Linux waitid
  independently observes the stop and the failed child's exit.
- Host tests at sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  passed with libc and with XNU. Both selected retirement orders passed
  with XNU under ASan and UBSan. The error case retained E2BIG after exit
  1. The retry observed a live child, a SIGTTIN stop, successful resume
  and exit 0. Both children ended with ECHILD. Dropping the stop record
  or flipping the recorded exit code caused the expected test failure.
- The fixture models parts of the Server interaction. It exercises direct
  children without guest signal delivery, tracing or thread cancellation.

Live report size, guest returning exec, cancellation and retry, retirement,
signal routing, installed CLI and package behavior, runtime provider review
and qualification remain open.

## 2026-12-14 · Inspect guest images in Debian archives

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `e9a6f58feebf0626297e634408fb334537d42642`](https://github.com/burdettadam/darling/commit/e9a6f58feebf0626297e634408fb334537d42642)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [archive inspector](package_artifacts.py) now follows the existing
  runtime projection to check the x86_64 shell, dyld and guest libraries.
  It reuses the [delivery parser](delivery.py) and binds the second read
  to each projected terminal member, including the shell alias.
- A temporary Debian archive of non-executable guest files from cached
  builds with refreshed loader objects passed static inspection for 48
  images and 349 distinct per-image dylib loads. Both staged layouts of
  unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  passed link checks. No package was installed or selected for use.
- The clean checkout passed 19 delivery, 12 manifest, seven runtime
  control and 58 package tests. New cases cover missing shell dependencies,
  incorrect image types and library names, unknown loads, the per-image
  limit and a changed member digest.

The last guest run hit the 256000-byte report limit. Live report size,
returning exec, cancellation and retry, child retirement, signal routing,
installed CLI and package behavior, runtime provider review and
qualification remain open.

## 2026-12-14 · Track the terminal library loaded by the guest shell

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `089cc44b94a1ecf210bda2752cbc4cd6275afe51`](https://github.com/burdettadam/darling/commit/089cc44b94a1ecf210bda2752cbc4cd6275afe51)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [runtime receipt](manifest.py) already covered the shell but omitted
  `/usr/lib/libncurses.5.4.dylib`. Bash at
  `24947de540107da49a8e764c30ea53df361f0734` binds six symbols there.
  The ncurses pin is `8aab5f656c0f7a655180a4a4090d560d4e4f1b5d`.
  New receipts require that library. Retain older evidence separately.
- Both layouts of unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  passed [the link check](../../tests/mldr/exec-transition.md#actual-source-controls)
  with `--stage DESTDIR --all-programs --guest-shell`. Each covered 201
  shell imports and 4074 undefined symbols across 46 guest libraries.
  The 45-library check still passed separately. The new mode rejected
  missing or mismatched images, an escaping shell link, a missing load
  command and an absent terminal export.
- The clean checkout passed 12 manifest, seven runtime control and
  55 package tests. All 52 runtime paths hashed in a temporary tree of
  non-executable copies from cached builds and refreshed loader objects.
  No installed receipt or native package qualification was produced.

Guest report size, returning exec, cancellation and retry, child
retirement, signal delivery, installed CLI behavior, runtime provider
review and qualification remain open.

## 2026-12-14 · Cross-check returning report sizes offline

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `a2cc811328dc4423456ea36d02149855c39278d7`](https://github.com/burdettadam/darling/commit/a2cc811328dc4423456ea36d02149855c39278d7)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [The offline reader](composefs-backing/recover-server.md#read-the-managed-exec-returning-diagnostic)
  accepts `--check-sizes` alongside `--check-stages`. It matches both
  log groups to one native report reference and checks all five case
  sizes. It reports remaining bytes separately for the initial result
  and namespace. Only the original file can confirm namespace sizes.
- The pinned checkout passed 103 focused tests. Local workflow logger
  output and the processed log model agreed with the native fixture
  at 256000 namespace bytes. A simulated 256001-byte report and a changed
  case size were rejected before writing output. All six stage prefixes
  still classified correctly. The 90 VM and 122 Server inputs are unchanged.
- The latest guest failure lacks a complete export. Its actual size,
  returning exec, cancellation and retry, child retirement, guest signals,
  installed CLI behavior and runtime provider review remain open.
  No workflow or transport limit changed.

## 2026-12-14 · Distinguish PTY EOF from a relay error

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `06d58e83e24a90f12399bd8874310603fc5bc909`](https://github.com/burdettadam/darling/commit/06d58e83e24a90f12399bd8874310603fc5bc909)
retains XNU `30033bed669996b9aa287847ddac3f8bb0390702` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The previous Linux replay used host read directly. Darling already
  converts a closed PTY master's EIO to EOF. The new
  [relay test](../../tests/mldr/xnu-exec-transition.md#native-sudo-relay-with-darling-reads)
  links the existing XNU read, ioctl and errno paths into both fixtures.
- Sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` retires a reader
  on either EOF or a fatal error. The probe now requires an actual EOF
  after native EIO on the same master, then verifies the queued bytes.
  Removing EOF conversion failed both fixtures. Broadening it to all
  EIO broke five background reads. Losing the EAGAIN observation also
  failed the relay check.
- All 14 terminal cases and the relay passed with GCC, GCC ASan/UBSan
  and Clang. The Clang sanitizer runtime was unavailable locally.
  The standalone relay and both host monitor variants also passed.

The adapter uses Linux signals and self-exec. Guest report size, signal
delivery, returning exec, cancellation and retry, child retirement,
installed CLI execution, provider review and qualification remain open.

## 2026-12-14 · Preserve inherited terminal ignores during startup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `8b2e6a75afc74bfd0ee573bb87bfc3deb55ee6f9`](https://github.com/burdettadam/darling/commit/8b2e6a75afc74bfd0ee573bb87bfc3deb55ee6f9)
pins [XNU `30033bed669996b9aa287847ddac3f8bb0390702`](https://github.com/burdettadam/darling-xnu/commit/30033bed669996b9aa287847ddac3f8bb0390702).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- During dyld startup Darling replaced inherited SIGTTIN and SIGTTOU
  ignores. For these two signals it now leaves a kernel ignore in place
  as required by [POSIX exec](https://man7.org/linux/man-pages/man3/exec.3p.html).
  Default dispositions and query failures retain the existing handler.
- The private PTY test now checks an unblocked ignore after self-exec
  and exercises [background reads](https://man7.org/linux/man-pages/man3/read.3p.html)
  and [foreground handoff](https://man7.org/linux/man-pages/man3/tcsetpgrp.3p.html).
  A Linux replay of the terminal startup loop and Darling sigaction
  reproduced both failures and the standalone monitor failure before
  the fix. All three passed in 12 ordinary and 10 sanitized runs after
  the fix. All 48 inheritance, reset and query failure combinations passed.
- The replay used real PTYs, a stub exception handler and unmodified
  sudo callbacks from `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
  The full Linux fixture still fails its separate closed-slave test
  because a master read returns EIO where the guest expects EOF.
- The expanded test linked for Darwin. Both build profiles relinked
  libsystem_kernel and dyld. Both layouts passed staged link checks
  for all six programs, the sudoedit link, libsudo_util and sudoers.so.
- The pinned checkout passed 174 Python tests, 751 descriptor checks,
  six BindSent cases, host monitor and PTY relay checks. Replaying from
  Git confirmed the before and after results three more times.

Actual guest startup, signal delivery, live report size, returning exec,
cancellation and retry, child retirement, installed CLI behavior and
provider review remain open.

## 2026-12-14 · Check terminal signal inheritance across direct exec

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `8edd94a5f539ec42e8c57812c120169fe8baebe7`](https://github.com/burdettadam/darling/commit/8edd94a5f539ec42e8c57812c120169fe8baebe7)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The standalone [monitor probe](event-monitor.c) sets opposite default
  and ignored actions for SIGTTIN and SIGTTOU in two children. Each
  replacement checks both before changing either. The unmodified sudo
  monitor and parent callbacks must carry both exit statuses.
- With sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`, 13 Linux
  runs and 13 ASan/UBSan probe runs passed. Deliberately resetting
  each ignored action in the replacement failed at the expected check.
  A clean replay from Git passed the standalone monitor and both
  XNU retry variants, including both cancellation orderings.
  Both staged Darwin layouts resolved the monitor's 69 imports.
- Guest execution remains open. Check whether startup in
  `darling_sigexc_self` replaces either inherited ignore before the
  first query. No signal routing, authorization or runtime code changed.
  Guest report size, returning exec, cancellation and retry, child
  retirement, installed CLI and runtime providers still need review.

## 2026-12-14 · Inspect all six staged sudo executables

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `f0b2799c89cc641e2bde37ba805c5c30151afa6c`](https://github.com/burdettadam/darling/commit/f0b2799c89cc641e2bde37ba805c5c30151afa6c)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [link diagnostic](../../tests/mldr/exec-transition.md#actual-source-controls)
  now accepts `--stage DESTDIR --all-programs`. It also checks the upstream
  `sudoedit -> sudo` link and 821 additional imports across cvtsudoers,
  sudoreplay, sudo_logsrvd and sudo_sendlog per layout.
- System and isolated layouts of unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` passed with eight staged
  Mach-O images and 45 guest dylibs each. Each layout rejected 21 invalid
  trees, two swapped programs and four programs from the other layout.
  The original four-image mode passed on partial stages.
- These checks used temporary non-executable copies and a cached Darwin
  build. They leave package preparation, installed guest execution, runtime
  providers and qualification open. Live report size, returning exec,
  cancellation and retry, child retirement and guest signals remain unverified.

## 2026-12-14 · Pass loader arguments to the full Linux sudo programs

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `e1452a6a57ab856045522e32ce86b27ff5db4389`](https://github.com/burdettadam/darling/commit/e1452a6a57ab856045522e32ce86b27ff5db4389)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [loader test](../../tests/mldr/exec-transition.md#actual-source-controls)
  accepts `--sudo-host-cli HOST_BUILD`. It passes the loader's argument and
  environment vectors to uninstalled Linux builds from unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` using Linux execve.
- In an offline container with no capabilities and no new privileges,
  sudo refused version mode with exit 1 and empty stdout. Visudo reported
  1.9.17p2 and grammar 50. Both help forms matched. Each of the ordinary
  and sanitized loader fixtures passed 15 invocations. Four negative
  controls rejected a version mismatch, wrong binary, non-ELF file and symlink.
- Linux rebuilt the process stack and supplied libc. The guest CLI,
  runtime providers, returning exec, cancellation and retry, retirement,
  signal routing and live report size still require guest evidence.
  No command, editor, installation or privileged operation was requested.

## 2026-12-14 · Reduce time spent packing startup evidence

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `e9cbdd425e92f8053e5f8dd24a4ec490cc38d41e`](https://github.com/burdettadam/darling/commit/e9cbdd425e92f8053e5f8dd24a4ec490cc38d41e)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [Startup](composefs-backing/startup.py) now measures flat table choices
  from canonical subtree lengths and reference indices. It constructs the
  chosen report once and checks the predicted size against the actual bytes.
  The regression with 101 repeated leaves went from 203 full encodings to two.
- All 93 startup and six selection recovery tests passed. The previous
  and current encoders agreed byte for byte on 200 nested examples and 44
  modeled failed reports sent through a Linux pipe. Median local startup
  packing time fell from 503 ms to 131 ms across those 44 comparisons.
  The largest report used 255978 of 256000 bytes. Limits are unchanged.
- Only the startup module and its tests changed among the 90 VM inputs.
  The 90-file inventory digest is `c2816bf122a68d141010b5319ddb70c66d9524b4565d23e1b2bd0e6e758f7519`.
  Live report size, returning exec, cancellation and retry, child retirement,
  guest signals, runtime provider review and installed sudo remain open.

## 2026-12-14 · Route an alarm through sudo after exec retry

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `6490aa0277221dc4af78289fc2e52bbc6bad6a2f`](https://github.com/burdettadam/darling/commit/6490aa0277221dc4af78289fc2e52bbc6bad6a2f)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [monitor test](../../tests/mldr/xnu-exec-transition.md#native-sudo-monitor)
  uses unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
  A real alarm reaches the PTY parent callback after the fixture retries.
  The monitor must request one timeout for the live replacement group.
  A recorder replaces termination so the same child can complete job control.
- Both modeled retirement orders passed three times each in ordinary and
  ASan/UBSan builds. The standalone probe rejected a wrong target, a missing
  record and a duplicate. Both staged Darwin layouts linked with 68 monitor
  imports checked, including `alarm`.
- Linux supplies signals and the two callbacks share one process. The Darwin
  checks are static. Live report size, guest signal routing, returning exec,
  cancellation and retry, retirement, runtime provider review and installed
  sudo qualification remain open.

## 2026-12-14 · Separate returning exec evidence from reported cleanup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `42d39b45fcb249a77b0617f297c7628dbd49071d`](https://github.com/burdettadam/darling/commit/42d39b45fcb249a77b0617f297c7628dbd49071d)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [offline reader](composefs-backing/recover-server.md) now accepts
  `--check-stages` on Linux. It checks Bind, BindSent, cancellation,
  native E2BIG return and retry records in order using the existing
  format-15 validators. Later stages stay unchecked after a gap.
  Reported status, last marker and retirement remain separate.
- Seven reader tests passed. The CLI distinguished all six modeled
  prefixes, preserved the exact result in a private file and refused
  overwrite, a mismatched native report and an incomplete group.
  All 36 tests in the returning workflow's five host checks passed locally.

The last guest run did not export a complete result. This reader cannot
restore missing evidence. Live report size, returning exec, cancellation
and retry, retirement, signal routing, runtime provider selection, installed
sudo behavior and qualification remain open.

## 2026-12-14 · Distinguish sudo's executable namespace from its imports

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `852eab772e2b10b3facf872a688c6838dd85c78b`](https://github.com/burdettadam/darling/commit/852eab772e2b10b3facf872a688c6838dd85c78b)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Both layouts of sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  selected `-force_flat_namespace`. Relinking the same objects with the
  plain flat option left all 222 CLI imports unchanged. The previous
  [checker](../../tests/mldr/check-sudo-parser-link.py) accepted both
  alternate images. It now detects the missing `MH_FORCE_FLAT` flag.
- The diagnostic checks each image's role, namespace, the four CLI
  environment hook exports and their local dispatchers. Both original
  signed stages passed with the refreshed CLI kernel library. All 64
  header and hook controls were rejected as expected.
- A separate local comparison matched the compatibility versions of all
  362 library references per layout. As in the earlier builds, 25 libdyld
  references recorded current version 0.0.0 while the final library
  reported 421.1.0.

These are static checks for the pinned builds. Actual provider selection,
installed CLI behavior, guest report size, returning exec, cancellation and
retry, retirement, signal routing and qualification remain open.

## 2026-12-14 · Check the staged sudo images in both layouts

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `6b13406daea66a82258e97de300f1e01ba27ac24`](https://github.com/burdettadam/darling/commit/6b13406daea66a82258e97de300f1e01ba27ac24)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [Darwin link diagnostic](../../tests/mldr/exec-transition.md)
  accepts `--stage DESTDIR` with explicit `SUDO_LAYOUT`. It reads sudo,
  libsudo_util, sudoers and visudo from their staged paths. The build
  still supplies the toolchain, objects, headers and libtool metadata.
- Upstream sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` supplied
  both layouts. Temporary, non-executable libtool copies passed before
  and after ad hoc signing. The signed checks also passed with all four
  build binaries absent from the diagnostic build directory.
- Both signed layouts passed with the refreshed CLI kernel library.
  The checker covered 222 CLI, 131 utility, 325 plugin and 162 visudo
  imports per layout and 3971 undefined symbols across 45 guest libraries.
  It rejected missing files, symlinks and cross-layout substitutions.

These were static checks on four files per layout. No installation or
guest execution occurred. Full package and runtime provider checks, live
report size, returning exec, cancellation and retry, retirement, signal
routing, installed CLI behavior and qualification remain open.

## 2026-12-14 · Restore the user terminal while the sudo relay is stopped

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `e6ef99df5d1c4a83292aabdebabdd74c8d699892`](https://github.com/burdettadam/darling/commit/e6ef99df5d1c4a83292aabdebabdd74c8d699892)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [relay test](event-relay.c) calls unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` in a private process group.
  A supervisor observes two SIGTSTP stops, checks flushed output and
  restored terminal flags, and changes the erase character before each
  SIGCONT. The command PTY must receive each update. The output reader
  runs in both modes and user input resumes only in the foreground.
- 128 native trials and 64 more through a local Darling libc and XNU
  adapter passed. Half of each series used ASan/UBSan. Twelve controls
  detected a missing foreground handoff, setting change or reader restart.

The fixture supplies the stop reason directly to sudo's PTY suspension
routine. Linux provides the terminal and signal delivery. No guest or
installed CLI ran. Live report size, returning exec, cancellation and retry,
retirement, guest signal routing, provider review and qualification remain open.

## 2026-12-14 · Keep build evidence in tight returning reports

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `ad787383fe293e51b62c96e7cb912be87bc8549e`](https://github.com/burdettadam/darling/commit/ad787383fe293e51b62c96e7cb912be87bc8549e)
retains XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Two of eight local models with mixed retirement delays and five-digit
  process IDs needed 256009 and 256016 bytes after the previous packing
  attempts. The new [startup fallback](composefs-backing/startup.py)
  reserves table space for whole build records ahead of probe lists.
  It reuses the existing command envelope and leaves decoding unchanged.
- The two reports now fit in 247277 and 247021 bytes. The other six
  encodings were byte-identical to their previous versions. All eight
  crossed a Linux pipe and recovered the exact records and failed status.
  Two boundary checks accepted 256000 bytes and refused 256001 bytes.
- The startup and selection recovery suites passed 60 focused tests.
  The 90 VM inputs now hash to
  `2dd8b6ec3f4a1a4f632111af680879d6d8668dfeb001170db113ee1671fe9707`.

The last guest run did not return a complete report. Live size, returning
exec, cancellation and retry, retirement, signal routing, installed CLI
behavior, provider review and qualification remain open.

## 2026-12-14 · Test terminal job control after exec retry

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `3597f1d7df5ce6c9d18f2257405296a3adf1e7cb`](https://github.com/burdettadam/darling/commit/3597f1d7df5ce6c9d18f2257405296a3adf1e7cb)
keeps the same sudo parent event base from the PID announcement to exit.
[Darling `b3878c93337224056bb0dce9266e6a789de17bbc`](https://github.com/burdettadam/darling/commit/b3878c93337224056bb0dce9266e6a789de17bbc)
adds a [private PTY test](../../tests/mldr/xnu-exec-transition.md) for the Linux
caller. XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9` are unchanged.

- A background read stops the replacement with SIGTTIN. Unmodified sudo
  callbacks from `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` report the
  stop and resume the reader in the foreground. The fixture requests the
  return to background and checks both group changes and the final exit.
- Both retirement orders passed 128 host retries. Another 52 passed through
  a local Darwin libc and XNU adapter for terminal, wait and group calls.
  Half of each series ran under ASan/UBSan. All 12 incorrect acknowledgment
  controls failed as expected after the monitor reaped the child.
- The standalone monitor passed 24 trials and rejected three bad cases.
  Both Darwin layouts passed link checks.

The fixture models a raw foreground user terminal. The command PTY and child
are native Linux resources. Live guest report size, returning exec, cancellation
and retry, retirement, signal routing, installed CLI behavior, provider review
and qualification remain open.

## 2026-12-14 · Preserve queued sudo relay output across PTY flow control

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `05ec31b3c97eee2dbd53ba60a647a14682fbd1a2`](https://github.com/burdettadam/darling/commit/05ec31b3c97eee2dbd53ba60a647a14682fbd1a2)
pins [XNU `3780d5dc828ff5981409d0b9e8cfa3e43c877c46`](https://github.com/burdettadam/darling-xnu/commit/3780d5dc828ff5981409d0b9e8cfa3e43c877c46)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- On a private Linux PTY, Darwin stop and start requests returned ENOTTY.
  The input flow operations returned a byte count. XNU now maps all four
  requests to Linux TCXONC. Host controls cover nonblocking output, custom
  and disabled characters, a pipe and a closed descriptor.
- The [relay test](event-relay.c) pauses the user terminal while input
  reaches the command side. A stale writable notification must leave the
  byte queued until resume. The unchanged sudo callbacks passed 64 local
  trials through a Darwin libc and XNU adapter, half under ASan/UBSan.
- Both cached builds relinked the affected kernel and loader objects.
  Both sudo layouts passed the CLI, visudo, plugin, PTY and event link checks
  with the refreshed CLI kernel library.

The fixture initiates the pause. No guest or installed CLI ran. Live
report size, returning exec, cancellation and retry, child retirement,
signal routing, provider selection and qualification remain open.

## 2026-12-14 · Check the Darwin visudo executable in both layouts

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `1db69972609c8e1d1e46250bda40f26a33e4e709`](https://github.com/burdettadam/darling/commit/1db69972609c8e1d1e46250bda40f26a33e4e709)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [link diagnostic](../../tests/mldr/exec-transition.md) now accepts
  `--visudo`. With `--sudoers` it covers the three system delivery images
  and libsudo_util. Both layouts of unchanged sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` passed with 162 visudo
  imports, 45 reachable guest libraries and 36 rejected changes per layout.
- A separate host test exercised visudo's signal handlers with an empty
  file list. Each of the native and XNU writev paths passed 80 checks of
  the message and exit status plus four closed-stderr checks. No editor,
  policy file, plugin or installed CLI was used.

Both layouts used the cached CLI prefix based on
`f810128d7feec690f38f55ed6decb31e05319217`. Live guest report size,
returning exec, cancellation and retry, child retirement, signal routing,
runtime provider selection, installed CLI tests and qualification remain open.

## 2026-12-14 · Fit delayed retirement records in a failed namespace report

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `d8c271c97e1e7dfddd68184079751d20e0157d08`](https://github.com/burdettadam/darling/commit/d8c271c97e1e7dfddd68184079751d20e0157d08)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Eight local models with mixed retirement delays, varying probe timings,
  incomplete cleanup and full peer budgets exceeded 256000 bytes even after
  regrouping. The smallest previous layouts required 256154–256254 bytes.
- [Startup packing](composefs-backing/startup.py) now retries compression
  of the remaining command lists only when the final layout is too large.
  Fitting encodings, all decoder checks and both size limits are unchanged.
- All eight models crossed a Linux pipe in 255810–255918 bytes. The restored
  records matched the input and retained failed status. The focused startup
  and selection recovery suites passed 59 tests. The 90 VM inputs now hash
  to `615b224a0e88ab66d5f08ded698123271030d03245539218e3861d95af7c6173`.

No live guest ran. The latest failed workflow did not return a complete
namespace report. Actual report size, returning exec, cancellation and retry,
child retirement, signal routing, installed CLI testing, runtime provider
review and qualification remain open.

## 2026-12-14 · Verify the Linux signal mask across exec failure and retry

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `88efe7a2e8ff6321e84c20a0f568e207bf63f9dc`](https://github.com/burdettadam/darling/commit/88efe7a2e8ff6321e84c20a0f568e207bf63f9dc)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [XNU caller test](../../tests/mldr/xnu-exec-transition.md) now uses
  Linux mask operations for the kernel retry. It checks the full mask at
  exec, cancellation and return from E2BIG, then checks the inherited
  signal blocks on entry to the replacement.
- Both retirement orders passed across 128 terminal failures and 128 short
  retries under the sudo monitor, half under ASan/UBSan. All 24 controls
  omitting block or restore or dropping a pre-existing bit were rejected.
- A separate local adapter ran 48 monitor trials with Darling sigprocmask,
  sigpending and sigwait. Each forwarded signal was pending before its wait
  and consumed afterward with the mask intact. The pinned sudo source
  remained at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

The internal signal numbers are fixture values. No guest or sudo CLI ran.
Guest report size, signal routing, returning exec, cancellation and retry,
child retirement, installed CLI testing, runtime provider review and
qualification remain open.

## 2026-12-14 · Forward queued signals to the replacement process group

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `c8962dfe793ba39c32bdd8cadf2db58644848070`](https://github.com/burdettadam/darling/commit/c8962dfe793ba39c32bdd8cadf2db58644848070)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [monitor probe](event-monitor.c) now exercises the parent write and
  monitor read callbacks from sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
  After exec the replacement creates a private process group. It reports
  SIGUSR2 and SIGUSR1 in queue order before release and reaping.
- 128 selected host retries passed across both retirement orders, half
  under ASan/UBSan. All 18 reversed, repeated and premature release cases
  failed with the child reaped. A separate 48 standalone adapter trials
  used Darling socket, process group, signal, wait and pselect routines.
- Both Darwin layouts linked the monitor with 65 imports and rejected 32
  simulated mismatches each. The checker now follows the pthread sigwait
  and libc killpg dependencies into the staged kernel library.

The host uses Linux signal delivery. No guest or sudo CLI ran. Guest
signal routing, returning exec, report size, cancellation and retry,
child retirement, installed CLI testing, runtime provider review and
qualification remain open.

## 2026-12-14 · Preserve the exec error when child exit is already queued

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `b6b01b501cadbb99721463928964f9ee63d5771e`](https://github.com/burdettadam/darling/commit/b6b01b501cadbb99721463928964f9ee63d5771e)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [host monitor test](../../tests/mldr/xnu-exec-transition.md) now
  runs a separate child that reports Linux E2BIG after XNU rollback and
  exits without retrying. The fixture observes exit without reaping.
  With both events ready, upstream sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`'s monitor callbacks reaped
  the child and the parent callback received the original errno.
- Both selected retirement orders passed across 128 no-retry cases and
  128 separate retries. Half used ASan/UBSan. All 24 error-reporting and
  24 retry faults were rejected with the child reaped. Both Darwin layouts
  linked the standalone monitor.

The host fixture supplies the child protocol, scheduling and RPC peer.
No sudo CLI or guest was run. Guest report size, returning exec, live
cancellation and retry, child retirement, installed CLI tests, runtime
provider review and qualification remain open.

## 2026-12-14 · Observe both exec retirement orders under sudo's monitor

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `d38bb965d77ffa6311a767a60065948ca1b29b7b`](https://github.com/burdettadam/darling/commit/d38bb965d77ffa6311a767a60065948ca1b29b7b)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [host driver](../../tests/mldr/xnu-exec-transition.md) now combines
  `--selected-retry` with `--sudo-monitor`. Both orders of listener failure
  and explicit cancellation ran with the Server's retirement methods and
  upstream sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` callbacks.
  After Linux returned E2BIG the monitor checked the socket was open and
  empty. The same child retried, restored its environment and checked its
  stack. The monitor observed EOF before child exit and reaped the child.
- 38 ordinary and 38 ASan/UBSan executions passed. All 24 injected failures
  were rejected and reaped across both orders. Controls closed the socket
  early, sent unexpected errno data, sent the wrong stage or kept a writer
  open past replacement. Both Darwin layouts linked the standalone monitor.

The fixture drives the retry and models the peer, RPC and scheduling.
Live returning exec, cancellation and retry, child retirement, guest report
size, installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Check bindings in sudo's guest libraries

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `e89d85e99695edb84a90f18f2d0514bea539e581`](https://github.com/burdettadam/darling/commit/e89d85e99695edb84a90f18f2d0514bea539e581)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [Darwin link diagnostic](../../tests/mldr/exec-transition.md) now
  compares 3,971 undefined symbol entries across 45 staged libraries with
  bind tables and reexports. It checks named providers and distinguishes
  weak C++ definitions from missing exports. For libunwind and
  libsystem_blocks it checks only for reachable flat namespace candidates.
- Both layouts of upstream sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  passed with `--sudoers` alone and with the PTY, event and closefrom
  probes. The checker rejected 138 new simulated mismatches and all 174
  previous graph controls. Each layout rejected 46 existing link changes
  and six missing-provider cases.

Both layouts used one cached CLI prefix based on
`f810128d7feec690f38f55ed6decb31e05319217`. No package or guest ran.
Runtime provider selection, installed CLI testing, guest report size,
returning exec, cancellation and retry, child retirement and qualification
remain open.

## 2026-12-14 · Verify the guest libraries referenced by sudo

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `01f97987464d880ab2587d77781187fb777ea96b`](https://github.com/burdettadam/darling/commit/01f97987464d880ab2587d77781187fb777ea96b)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Both layouts of unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  referenced six direct guest libraries. Following Mach-O load commands
  through the cached CLI build reached 45. The [receipt](manifest.py)
  now requires all 45 among 51 paths. Earlier receipts missing any of
  them fail current verification.
- Individually changing and deleting each of the 45 libraries in a
  temporary prefix exposed 37 omissions before the fix and none after it.
  The [link diagnostic](../../tests/mldr/exec-transition.md) checked
  both layouts with `--sudoers` alone and with the other probes. It
  rejected 174 simulated file, install name and dependency mismatches.
- All 11 manifest, seven live runtime fixture and 55 package tests passed.
  A separate control rejected libsystem_info present only in a GUI package.

The staged CLI profile was based on `f810128d7feec690f38f55ed6decb31e05319217`.
This checks static dependencies. Dynamically opened libraries, runtime
provider selection, actual package contents and installed CLI execution
remain unverified. Guest report size, returning exec, cancellation and
retry, child retirement and qualification remain open.

## 2026-12-14 · Check both directions of sudo's terminal relay

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `69892949da82ce5a307bae30821ec4b5c3d4e288`](https://github.com/burdettadam/darling/commit/69892949da82ce5a307bae30821ec4b5c3d4e288)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [relay probe](event-relay.c) now uses both directions of unmodified
  sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`'s PTY callbacks.
  Input waits for raw mode. Each terminal in turn becomes readable and
  writable in one wait. Cleanup flushes 512 bytes while leaving the next
  line at the user terminal.
- 120 native, 24 ordinary and 24 ASan/UBSan adapter trials passed. The
  adapter observed two ready bits on each shared descriptor through
  Darling pselect. Four controls dropped one readiness bit at a time.
  Three more enabled input early, corrupted input or consumed the next
  byte. The probe rejected all seven.

These trials used synthetic data and Linux line disciplines. No command,
plugin or guest was run by the relay. Live guest report size, returning
exec, cancellation and retry, child retirement, installed CLI testing,
provider review and qualification remain open.

## 2026-12-14 · Distinguish returning exec progress from cleanup errors

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `a28b46f277290f6e5c17ee48c5ae67a402845d50`](https://github.com/burdettadam/darling/commit/a28b46f277290f6e5c17ee48c5ae67a402845d50)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [offline reader](composefs-backing/read-returning-result.py) now
  reports case errors and cleanup errors separately. If the actor marker
  is absent, an exact ordered prefix of the fixture output can identify
  the last marker. A modeled late cleanup failure now shows `DONE` while
  preserving the failed status. The summary omits private error text.
- All 309 focused local tests and all 38 recovery tests passed, with five
  tests in both runs. Four synthetic reports round-tripped byte for byte
  through the workflow logger in eight local replays. Only the shared
  contract and fixture changed among 90 VM inputs, yielding SHA-256
  `2b01d9f7892976cf453445b1d87fdf609354c86425416b0e981b21b3b41fb318`.

Live guest report size, returning exec, cancellation and retry, child
retirement, installed CLI tests, provider review and qualification remain
open. Diagnostic markers cannot establish guest success.

## 2026-12-14 · Flush queued PTY output through sudo cleanup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `6e9313a90643791235841d6e5f30c62f83240782`](https://github.com/burdettadam/darling/commit/6e9313a90643791235841d6e5f30c62f83240782)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [The relay probe](event-relay.c) now calls unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`'s `pty_finish` with output
  queued. In a private foreground session it checks all 512 bytes, the
  saved terminal settings, blocking mode on both copies of the terminal
  descriptor and the duplicate's independent close-on-exec flag.
- 48 native and 24 ordinary plus 24 ASan/UBSan host adapter trials passed.
  The adapter exercised XNU descriptor flags, terminal requests, read,
  write and pselect. Signals and the controlling terminal used Linux.
  Six cleanup controls caught stale flags, missing close-on-exec, failed
  terminal restoration, failed foreground lookup, corrupted output and
  missing output. All four resize controls also caught the injected faults.

No command, plugin or guest was run by the relay. Live guest report size,
returning exec, cancellation and retry, child retirement, installed CLI
testing, provider review and qualification remain open.

## 2026-12-14 · Check live window changes on the sudo PTY relay

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `1e8f0d7b45d2170f0255a07b55afd17ed6bebf9a`](https://github.com/burdettadam/darling/commit/1e8f0d7b45d2170f0255a07b55afd17ed6bebf9a)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [The relay probe](event-relay.c) invokes unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` functions
  `sync_ttysize` and `log_winchange` in a child with a private session.
  It checks row, column and pixel dimensions, callback signal masking,
  explicit SIGWINCH delivery and suppression of duplicate updates. The
  callback uses a local observer. No plugin or command is loaded.
- The documented build passed, as did 24 native trials and 24 ordinary
  and 24 ASan/UBSan trials with the host XNU adapter for PTY window
  requests, read, write and pselect. Skipped resize, changed pixel count,
  missing signal and duplicate signal controls all failed as expected.
- Both Darwin builds reference ioctl, killpg and log_winchange in the PTY
  object. Signal delivery here used Linux, and the probe calls the resize
  handler directly. Guest signal routing and installed CLI behavior are open.

Guest report size, returning exec, cancellation and retry, child retirement,
runtime provider review and qualification remain open.

## 2026-12-14 · Record the guest zlib loaded by sudoers

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `ca431dc48cfb55ceb25510f688da3d907f0017c3`](https://github.com/burdettadam/darling/commit/ca431dc48cfb55ceb25510f688da3d907f0017c3)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Both builds of unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  reference `/usr/lib/libz.1.dylib` from `sudoers.so`. The previous runtime
  receipt missed changes to that file. [The manifest](manifest.py) now
  requires its hash. Receipts omitting the file fail current verification.
- A temporary prefix assembled from cached build outputs contained all
  14 required paths. The CLI, utility and sudoers bundle directly referenced
  six distinct guest libraries outside sudo. Each change affected only its
  own hash. Removing any of the six failed the read, and restoring the
  original bytes restored the complete hash set.
- All 10 manifest, seven live-runtime fixture and 55 package artifact tests
  passed. Additional controls rejected a changed zlib, an incomplete input
  receipt and a copy present only in an excluded GUI package.

This local staging exercise does not establish an installed runtime or a
complete transitive dependency set. Guest report size, returning exec,
cancellation and retry, child retirement, installed CLI testing, provider
review and qualification remain open.

## 2026-12-14 · Inspect the uninstalled sudoers bundle

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `570434eb14a43e600e909a7cc433c26a35165da7`](https://github.com/burdettadam/darling/commit/570434eb14a43e600e909a7cc433c26a35165da7)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [Darwin link diagnostic](../../tests/mldr/exec-transition.md) accepts
  `--sudoers` for the unmodified sudo build at
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. It reads the bundle and
  libtool metadata without loading the plugin. Both layouts matched the
  three named plugin exports, seven direct library paths and 325 imports
  across six named providers. libutil is a load-only dependency here.
- Each layout rejected 46 simulated metadata, event and binding mismatches
  plus six missing-provider cases where the symbol list also lost imports.
  The cached profiles based on `f810128d7feec690f38f55ed6decb31e05319217`
  rebuilt 51 XNU and 68 loader objects each. Kernel and dyld import and
  export sets were unchanged. Both layouts passed with the refreshed kernel.

This does not verify runtime provider selection or plugin behavior.
Authorization requires separate review. Guest report size, returning exec,
cancellation and retry, child retirement, installed CLI testing and
qualification remain open.

## 2026-12-14 · Fit mixed retirement histories into the guest report

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `9a08287af8fdfab49d88d8a9c76956ea0835a3af`](https://github.com/burdettadam/darling/commit/9a08287af8fdfab49d88d8a9c76956ea0835a3af)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- When retirement takes different numbers of observations across cases,
  long probe lists can leave too little room for launch arguments in the
  shared table. [Startup](composefs-backing/startup.py) now tries launch
  arguments first after the earlier layouts fail. Probe lists can use
  the existing separate envelope. Decoder limits and checks are unchanged.
- The [regression](composefs-backing/test-startup-contract.py) reserves
  full peer budgets and a failed returning result. The modeled report
  shrank from 312,649 to 251,235 bytes under the 256,000-byte limit.
  All 307 focused checks passed.
- Of 72 modeled reports, 21 previously oversized reports fit and the other
  51 stayed byte-identical. Each expanded back to the original evidence.
  Only the encoder and regression changed among 90 VM inputs. The digest
  is `e1d960468b948ede304dff7ef3798b84f5e6d03070c6fa2baf76d22e40c49e88`.

No guest ran. The failed run lacked a complete report, so its actual size
and the cause of its overflow remain unconfirmed. Guest returning exec,
cancellation and retry, child retirement, installed CLI testing, runtime
provider review and qualification remain open.

## 2026-12-14 · Check the reader deadline after a sudo alarm

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `ded683c2243e6b3e3ee9cc9b6c16fa5fbda6ef8b`](https://github.com/burdettadam/darling/commit/ded683c2243e6b3e3ee9cc9b6c16fa5fbda6ef8b)
retains XNU `b3606a9073c684183a7b0406013ff164da3db60b`
and Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- With unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`,
  the timer probe now checks that the reader still has its original
  deadline after SIGALRM. It brackets event registration and the
  remaining-time query with sudo's clock before consuming the pipe byte.
- Native Linux and six host bridge cases passed both normally and with
  ASan/UBSan on the harness. The bridge used cached Darwin objects,
  syscall and vDSO clocks, and descriptor settings 0, 1024 and 1056.
  Four private controls detected a dropped reader, a reset deadline,
  an early deadline and invalid nanoseconds.
- Both Darwin layouts linked with all 26 timer imports covered, including
  the loop and pending-event calls. No upstream sudo source changed.

Guest execution, receipt size, returning exec, cancellation and retry,
child retirement, runtime provider review, installed CLI testing and
qualification remain open.

## 2026-12-14 · Preserve socketpair output at the guest descriptor limit

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `2014236615ea39e406893ef6f792310ab7e77510`](https://github.com/burdettadam/darling/commit/2014236615ea39e406893ef6f792310ab7e77510)
pins [XNU `b3606a9073c684183a7b0406013ff164da3db60b`](https://github.com/burdettadam/darling-xnu/commit/b3606a9073c684183a7b0406013ff164da3db60b)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` uses
  local stream pairs for PTY status and exec errors. With fewer than two
  guest slots available, the old wrapper reported EMFILE but changed
  both output integers. The new wrapper checks both ends first and
  reuses the counted copy used by pipe. A failed copy closes both ends.
  A partial transfer can already have written a prefix.
- All 751 descriptor checks in seven Linux host profiles and 39 counted
  memory checks passed. In 24 ordinary and 24 ASan/UBSan trials, Linux
  and modeled guest limits preserved the output array on EMFILE. Invalid
  output and exact-limit retries left both slots reusable. The sudo
  monitor status and retry checks passed in the same runs.
- The cached core and CLI profiles based on
  `f810128d7feec690f38f55ed6decb31e05319217` rebuilt 51 XNU and
  68 loader objects each. Both Darwin layouts linked against the refreshed
  CLI kernel. The kernel and dyld import and export sets stayed unchanged.

No guest or installed CLI ran. Live receipt size, returning exec,
cancellation and retry, child retirement, runtime provider review,
installed CLI testing and qualification remain open.

## 2026-12-14 · Observe monitor EOF while the replacement is live

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `18ee5d0c6df0c7ca081f5708e3a8243538805d9d`](https://github.com/burdettadam/darling/commit/18ee5d0c6df0c7ca081f5708e3a8243538805d9d)
retains XNU `8618562e2a8b296193929a5787ab440d71c94150` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A local XNU retry control deliberately held an extra error socket
  until process exit. The previous monitor test passed. The revised
  [fixture](event-monitor.c) detected it. Both retry modes now hold the
  replacement while unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  processes EOF. The test checks descriptor closure and child liveness
  before release, then checks reaping and the PTY parent's final status.
- On Linux, 16 [XNU retries](../../tests/mldr/xnu-exec-transition.md#native-sudo-monitor)
  and 48 translated status trials passed across ordinary and sanitizer
  builds. Byte-at-a-time observations passed. In 36 standalone fault trials
  the monitor reaped the child and the test rejected a retained socket,
  a wrong result or a truncated record.
- Both cached Darwin layouts linked all 55 monitor imports. No guest ran.
  The Linux XNU retries used a modeled peer.

Live receipt size, returning exec, cancellation and retry, child retirement
in the guest, installed CLI testing, runtime provider review and qualification
remain open.

## 2026-12-14 · Link the sudo monitor callbacks for Darwin

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `f8d95d3fafbacf5f43b35f9ad21625110b700ed2`](https://github.com/burdettadam/darling/commit/f8d95d3fafbacf5f43b35f9ad21625110b700ed2)
retains XNU `8618562e2a8b296193929a5787ab440d71c94150` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [Darwin event diagnostic](../../tests/mldr/exec-transition.md)
  now links [the monitor fixture](event-monitor.c) from unchanged sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. Both layouts retained
  the three monitor and parent callbacks, omitted the command entry
  points and resolved 54 monitor imports. Each rejected 19 simulated
  monitor mismatches and 12 existing event mismatches.
- The cached core and CLI builds based on
  `f810128d7feec690f38f55ed6decb31e05319217` rebuilt 51 XNU and
  68 loader objects per profile. The kernel and dyld import and export
  sets were unchanged. Both layouts passed with the refreshed CLI kernel.
- Normal and sanitized Linux tests passed 48 status exchanges and
  16 XNU same-child retries with a modeled peer. The fixture detected
  a changed PID or exit status. No Darwin program ran.

Live guest receipt size, returning exec, cancellation and retry, child
retirement, installed CLI testing, runtime provider review and qualification
remain open.

## 2026-12-14 · Preserve startup diagnostics during delayed retirement

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `627d692c5f1abd656bbb49c2daa6278c60d868ac`](https://github.com/burdettadam/darling/commit/627d692c5f1abd656bbb49c2daa6278c60d868ac)
retains XNU `8618562e2a8b296193929a5787ab440d71c94150` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- With seven retirement observations in each modeled startup case,
  grouping publication and instance records left six command lists inline.
  [Startup packing](composefs-backing/startup.py) now tries the existing
  command-list envelope on that layout if earlier choices fail. Decoder
  limits, lifecycle outcomes and qualification checks are unchanged.
- The [regression](composefs-backing/test-startup-contract.py) reserves full
  peer budgets and retains a failed returning result. The modeled namespace
  shrank from 307,041 to 242,516 bytes under the 256,000-byte bound. The
  expanded receipt matched the original exactly.
- Across 62 modeled combinations, eight overflows recovered and the other
  54 encodings remained byte-identical. All 306 focused checks passed.
  Only startup.py and test-startup-contract.py changed among 90 VM inputs.
  The digest is `aaafe3df8cff14373c17540dbde6ac4a0348031b6b896efbbe8e7cb0ccdc06e8`.

No guest ran. The last failed run lacked a complete receipt, so its actual
size and cause remain unknown. Returning exec, cancellation and retry,
child retirement, installed CLI testing, provider review and qualification
remain open.

## 2026-12-14 · Retain terminal case settings through raw mode

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `deb3f4414edcebfd66275f19ea3a5e4a564d1ae3`](https://github.com/burdettadam/darling/commit/deb3f4414edcebfd66275f19ea3a5e4a564d1ae3)
pins [XNU `8618562e2a8b296193929a5787ab440d71c94150`](https://github.com/burdettadam/darling-xnu/commit/8618562e2a8b296193929a5787ab440d71c94150)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- On two Linux PTYs, unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  used Darling libc and XNU terminal handling via a host adapter. Before
  the fix, 56 of 64 case flag combinations lost destination settings on
  copy and 56 lost source settings after raw mode and restore. Input case
  changed in 32 trials and output case changed in 32.
- Soft updates now retain IUCLC, OLCUC and XCASE from the destination.
  All 64 combinations passed normally and under ASan/UBSan, including
  actual input and output checks. The full replacement path is unchanged.
- XNU's `darling/tests/tty-settings/run-host.sh` passed 48 case flag,
  28 width and 2,885 speed checks plus device tests with GCC and Clang,
  both normally and under sanitizers. Four Darwin handler builds passed.
  Existing PTY rate, tab delay and output flag regressions passed.

No installed CLI or guest ran. Live receipt size, returning exec,
cancellation and retry, child retirement, runtime provider review,
installed CLI testing and qualification remain open.

## 2026-12-14 · Check sudo's parent and monitor status exchange

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `8d11e41b8c16ba566db58010bd0bec53c47ad679`](https://github.com/burdettadam/darling/commit/8d11e41b8c16ba566db58010bd0bec53c47ad679)
retains XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [monitor probe](event-monitor.c) now feeds the PID and terminal
  status from unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  into its PTY parent callback. Separate event loops in one host process
  run both sides. The standalone build covered E2BIG, direct exit 37,
  same-child retry exit 37 and ECONNRESET after a PID without final status.
- In 24 normal and 24 ASan/UBSan trials, a local adapter exercised XNU
  socketpair, send, receive, wait and pselect. The callbacks handled
  injected EINTR and EAGAIN. The probe rejected a changed PID or exit code.
- The [ordinary XNU retry](../../tests/mldr/xnu-exec-transition.md#native-sudo-monitor)
  ran eight times normally and eight under sanitizers. The original error
  socket survived E2BIG and closed on replacement. The parent received
  the expected PID and exit zero. Three conflicting mode selections failed.

Linux supplied the kernel and the XNU retry used a modeled peer. No guest,
installed sudo CLI or policy ran. Live receipt size, returning exec,
cancellation and retry, child retirement, installed CLI testing, provider
review and qualification remain open.

## 2026-12-14 · Preserve native phase deadlines across signal interruptions

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `fadca263bd14031c7ba5e2631e6382f24e35e0b5`](https://github.com/burdettadam/darling/commit/fadca263bd14031c7ba5e2631e6382f24e35e0b5)
retains XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A real signal interrupted the native phase wait and left the expected B
  byte unread. [The fixture](initial-macho/initial_macho_test.cpp) now
  retries interrupted poll and read calls against one monotonic deadline.
  The original byte checks, release order and time limits remain in place.
- [Host controls](initial-macho/test-native-returning-send.sh) exercised
  interrupted B and R releases, wrong input, EOF, deadline exhaustion and
  six BindSent scenarios with GCC, Clang and ASan/UBSan. A silent pipe
  timed out after 120 ms despite 12 signal interruptions.
- Five local controller trials used the native wait helper and Linux pipes
  with a real E2BIG and same-child retry. Five wrong errors and five missing
  cancellations each prevented retry. The Server stages were modeled.
- All 305 focused checks passed. The changed translation unit compiled and
  linked with cached native objects. Only initial_macho_test.cpp changed
  among 90 VM inputs. The digest is
  `49fac94a414be2d9438ab47e786c6e24ea61515a271f416a909181822d839f09`.

No guest or installed sudo ran. The earlier hosted failure cannot be attributed
to an interrupted wait. Live receipt size, returning exec, cancellation and
retry, child retirement, installed CLI testing, provider review and
qualification remain open.

## 2026-12-14 · Retain queued diagnostic output on a failed actor record

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `c696f29d0ad92e7a8ca391506b5a7505cda5773d`](https://github.com/burdettadam/darling/commit/c696f29d0ad92e7a8ca391506b5a7505cda5773d)
retains XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A local returning-exec replay rejected RETURN before Bind and captured
  only 4,096 of 4,138 stderr bytes. The [actor](composefs-backing/startup.py)
  now takes one nonblocking stderr read on request before failure cleanup.
  Startup, Server and initial Mach-O failures opt in. The same replay kept
  all 4,138 bytes, the PRE marker and the original refusal.
- Only already queued bytes within the shared 128 KiB limit are eligible.
  No observer dispatch, retry release or additional wait occurs. The 8 KiB
  preview and 48 KiB returning result limits are unchanged.
- All 288 focused checks passed. In 64 repeated pipe tests no children or
  additional descriptors remained. Direct and simulated Actions logger
  replays recovered a 38,159-byte modeled failure exactly.
- Five of 90 VM inputs changed. The digest is
  `ec1cdc9fe63042869550cd1dc1cdf5976c68f63f6cff2baf62e2a624bae36846`. The 122
  Server inputs were unchanged.

Linux supplied the pipes. This did not run a guest. Receipt size, returning
exec, cancellation and retry, child retirement in the VM, installed CLI
testing, provider review and qualification remain open.

## 2026-12-14 · Fit short startup traces alongside full component budgets

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `9d31671a29c26c3d096e0dd52dc166c3b92edcc4`](https://github.com/burdettadam/darling/commit/9d31671a29c26c3d096e0dd52dc166c3b92edcc4)
retains XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- When short command lists fit the detail table but the full namespace
  overflowed, the metadata pass repeated the first layout. [Startup
  packing](composefs-backing/startup.py) now groups instance and publication
  records on that pass. The wire format, decoder and bounds are unchanged.
- A six-object model with one retirement observation per case reserved
  48 KiB for source-FD, 28 KiB for Server and 48 KiB for initial Mach-O.
  Its namespace shrank from 286,407 to 235,181 bytes under the 256,000-byte
  limit. Recovery restored the complete modeled failure byte for byte.
- Six of 36 modeled combinations previously overflowed. All six recovered
  and the other 30 remained byte-identical. All 186 focused checks passed.
- Of 90 VM inputs, only startup.py and test-startup-contract.py changed.
  The digest is `9bf9b8ba8c4586e0091b466a0ffbd9c1ce763af3d4a202523468cdaef97b7d6f`.

The failed hosted run did not preserve its full receipt. These local results
cannot establish the cause or size of that failure. Live guest receipt size,
returning exec, cancellation and retry, child retirement, installed CLI
testing, provider review and qualification remain open.

## 2026-12-14 · Exercise sudo's PTY output relay through hangup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `54f4f1372d58772de985bb7c994ea3e811d354c1`](https://github.com/burdettadam/darling/commit/54f4f1372d58772de985bb7c994ea3e811d354c1)
retains XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [event-relay.c](event-relay.c) uses unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` exec_pty.c and exec_iolog.c
  callbacks. It checks synthetic bytes in place of a plugin. The documented
  standalone build passed, as did 24 native Linux trials.
- With a 4 KiB pipe, the reader paused at 64 KiB, resumed after draining
  and preserved the last 8 KiB across hangup. With two private PTYs, the
  user terminal stayed open and its flags and control characters restored.
- A local Linux adapter ran XNU read, write and pselect with the Darwin
  descriptor layout. All 24 ordinary and 24 ASan/UBSan trials passed.
  Each observed 16 partial writes, three EAGAIN returns and two PTY
  hangups translated to EOF. Early EOF, an incorrect short write count
  and a corrupted byte each failed the expected assertion.

Linux provided PTYs, terminal settings and pipes. No guest, installed CLI,
policy or authorization path ran. Live guest receipt size, returning exec,
cancellation and retry, child retirement, installed CLI testing, provider
review and qualification remain open.

## 2026-12-14 · Check sudo terminal identification across PTY changes

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `12cd67b2c2a1bded3e116050b71ae5c9480573f2`](https://github.com/burdettadam/darling/commit/12cd67b2c2a1bded3e116050b71ae5c9480573f2)
retains XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [PTY check](../../tests/mldr/exec-transition.md) links the unmodified
  sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` CLI's ttyname object.
  Both Darwin layouts resolved 32 probe imports with the refreshed CLI
  kernel and rejected 22 simulated dependency mismatches each.
- Both sudo builds and four kernel variants agreed on a 648-byte
  kinfo_proc with a four-byte terminal device at offset 572.
- A Linux fixture modeled that layout using XNU process parsing,
  pinned libc `17773d855960ebfc35169fadb7060c89c46037fa` devname and
  sudo's lookup routines. Each of the normal and ASan/UBSan runs passed
  24 sessions, 48 device and path comparisons and 72 detached ENOENT
  checks. An offset of 568 failed as expected.

Linux provided PTYs and session operations. Darwin validation was link
and layout only. The live guest receipt size, returning exec, cancellation
and retry, child retirement, installed CLI testing, provider review and
qualification remain open.

## 2026-12-14 · Verify Darwin PTY dependencies and terminal copying

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `f7ae3a8c8cc6d144ccce429e2df5ec2dac661925`](https://github.com/burdettadam/darling/commit/f7ae3a8c8cc6d144ccce429e2df5ec2dac661925)
retains XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [optional Darwin check](../../tests/mldr/exec-transition.md) now
  accepts `--pty`. Eight simulated PTY dependency mismatches passed the
  previous check in each layout. Both layouts now reject all 12 PTY and 12
  event mismatches and resolve all 18 PTY probe imports.
- The cached builds based on `f810128d7feec690f38f55ed6decb31e05319217`
  rebuilt 51 affected XNU and 68 loader objects per profile. Kernel and
  dyld import and export sets stayed unchanged. Both layouts linked the
  new probe with the refreshed CLI kernel.
- Ten ordinary and ten sanitized Linux runs used pinned Darling libc
  `17773d855960ebfc35169fadb7060c89c46037fa` openpty, terminal handlers
  and unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` terminal
  routines. With one slot free, opening the slave failed with EMFILE and
  released the master. A two-slot retry succeeded. Copying between private
  PTYs transferred echo, erase and window size and preserved target speeds.

Linux supplied device paths, descriptor limits and file operations. No guest
or ownership change was exercised. Live guest receipt size, returning exec,
exec cancellation and retry, child retirement, installed CLI testing, provider
review and qualification remain open.

## 2026-12-14 · Preserve higher terminal rates in the PTY copy path

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `be23fe9474cca43d5ca7a2e036fcd8d117f22718`](https://github.com/burdettadam/darling/commit/be23fe9474cca43d5ca7a2e036fcd8d117f22718)
pins [XNU `a717f0808e7ed39bff787b5f5e5be2ab1bce37e4`](https://github.com/burdettadam/darling-xnu/commit/a717f0808e7ed39bff787b5f5e5be2ab1bce37e4)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Linux PTYs exposed twelve fixed rates above 230,400 baud as zero through
  the old converter. Unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` consequently requested its
  38,400 fallback. Soft updates preserved the destination speed throughout.
- A shared mapping now covers all 31 fixed codes, including B0. All 16 PTY
  rates from 38,400 through 4,000,000 passed reads, sudo copy requests,
  soft destination preservation, raw mode restoration and direct writes
  normally and with ASan and UBSan. The 256 output flag combinations passed.
- The host handler passed 2,885 speed and 28 width checks per build with
  GCC and Clang, with and without sanitizers. Clang used GCC's sanitizer
  runtimes. Four Darwin handler objects rebuilt across cached core and CLI
  profiles based on `f810128d7feec690f38f55ed6decb31e05319217`.

These are numeric termios checks on Linux. Physical serial timing and
arbitrary device-specific rates were outside the test. Live guest receipt
size, returning exec, cancellation and retry, child retirement, installed
CLI testing, provider review and qualification remain open.

## 2026-12-14 · Read the separate returning result offline

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `c3870eb337cbf1e2d2ff7100ef7e0b39a1a4c0ac`](https://github.com/burdettadam/darling/commit/c3870eb337cbf1e2d2ff7100ef7e0b39a1a4c0ac)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [offline reader](composefs-backing/recover-server.md#read-the-managed-exec-returning-diagnostic)
  checks one complete format-15 diagnostic against its size, hash and case
  order. It can compare the complete native report when available. Only
  the log's reported statuses, recognized marker and result reference are
  summarized. Existing workflow and qualification checks are unchanged.
- All 72 focused checks passed. The workflow logger ran locally on modeled
  native reports exceeding its excerpt limit. Direct and simulated Actions
  logs restored the 44,289-byte success and 49,149-byte failure results
  exactly. The reader refused duplicate groups and existing output files.
- Offline startup recovery restored 16 modeled cases and 238 detail entries
  from the previous 92,300-byte sample. Both digest mutations were rejected.

The earlier failed hosted run has no full result to recover. Live guest
size, returning exec, cancellation and retry, child retirement, installed CLI
testing, provider review and qualification remain open.

## 2026-12-14 · Fit modeled process records alongside delayed retirement

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `42436c80e8bfe1d6cdfac100b9b19a069bc2ec79`](https://github.com/burdettadam/darling/commit/42436c80e8bfe1d6cdfac100b9b19a069bc2ec79)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The previous model omitted startup instance records and some terminal
  and fixture data. Adding those modeled fields reproduced a startup
  overflow at 24–26 retirement observations per case with seven objects.
  The hosted run did not retain its full receipt. Its exact cause is unknown.
- [Startup packing](composefs-backing/startup.py) now uses fixed-order
  `probe_rows_v1` in the compressed command envelope only if earlier layouts
  fail. Only exact nine-field records qualify, up to 33 per case. Decoding
  restores field names before reference, depth and expanded-size checks.
  Use the corresponding source revision for recovery. All caps are unchanged.
- Five previously refused models fit and restored byte for byte. With seven
  objects and 26 observations per case, startup used 92,300 of 163,840 bytes.
  The namespace including a modeled 48 KiB returning failure used 212,736
  of 256,000 bytes. Four fitting models remained byte-identical to the prior
  commit at both stages. All 185 focused local checks passed.
- Only startup.py and test-startup-contract.py changed in the 90 VM inputs.
  The new digest is `d65b7c121b16ee418c528ee066f056397ce7d308f4eb6240c00afd0c746fa392`.

Live guest size, returning exec, cancellation and retry, child retirement,
installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Run the ordinary XNU retry under sudo monitor callbacks

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `c12000028ac73af99d6f803fc3a560c871422930`](https://github.com/burdettadam/darling/commit/c12000028ac73af99d6f803fc3a560c871422930)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [optional host test](../../tests/mldr/xnu-exec-transition.md#native-sudo-monitor)
  links the XNU caller fixture and unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` monitor callbacks.
  The original error socket retained its identity and FD_CLOEXEC across
  E2BIG. The same child retried, verified its new arguments and image,
  and was reaped with exit zero.
- All 16 repeated runs passed, eight with ASan and UBSan. The test rejected
  a closed socket, cleared flag, swapped socket, skipped retry and wrong
  exit status. The default caller, selected error socket, standalone monitor
  and 24 standalone monitor runs with Darling wait and socket handlers passed.

Linux supplied the kernel and the peer was modeled. Live guest return,
cancellation and retry, receipt size, child retirement, installed CLI testing,
provider review and qualification remain open.

## 2026-12-14 · Observe a same-child retry through sudo monitor callbacks

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `9e5ffdfd588dfdb096cebb86652b15cb6f3e6126`](https://github.com/burdettadam/darling/commit/9e5ffdfd588dfdb096cebb86652b15cb6f3e6126)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [event-monitor.c](event-monitor.c) retains its two controls and adds a
  self-exec retry by the same test child. After E2BIG the error socket
  still had FD_CLOEXEC. A separate pipe reported the original child PID
  before and after replacement, followed by EOF. Unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` monitor callbacks reported
  exit 37 and reaped the child once.
- All 80 native runs and 48 runs with Darling wait, pselect and socket
  handlers passed, including 24 with ASan and UBSan. Both modes rejected
  a skipped retry, a direct exit with the expected status, wrong PID,
  wrong or reversed error records, extra output and a lost error socket.
  The adapters also rejected changed monitor status and errno.

Linux supplied execve and the test child initiated the retry. Live guest
return, cancellation and retry, receipt size, child retirement, installed
CLI testing, provider review and qualification remain open.

## 2026-12-14 · Preserve the exec error through sudo monitor callbacks

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `fa67dcd834866184f806e29f0f8d8b0651e587c1`](https://github.com/burdettadam/darling/commit/fa67dcd834866184f806e29f0f8d8b0651e587c1)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [event-monitor.c](event-monitor.c) exercises the unchanged error socket,
  SIGCHLD and status callbacks from sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` with its utility event loop.
  A Linux child attempted an oversized self-exec. The monitor preserved
  E2BIG after child exit. A separate child executed the probe and reported
  exit status 37. Both cases required ECHILD on a second wait.
- 80 native runs passed. Another 24 passed with Darling pselect, wait4
  and stream socket handlers, plus 24 under ASan and UBSan. Each adapted
  run retried interrupted waits. Both modes rejected a substituted error
  number and an incorrect exit status.

Linux supplied fork, execve and signal delivery. The second case used
a fresh monitor. Same-process guest return, cancellation and retry,
guest receipt size and retirement, installed CLI testing, runtime provider
review and qualification remain open.

## 2026-12-14 · Check sudo event dependencies against the refreshed kernel

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `98e54e2c8a43e4b24cf85f231275bfd645071e0f`](https://github.com/burdettadam/darling/commit/98e54e2c8a43e4b24cf85f231275bfd645071e0f)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [Darwin link check](../../tests/mldr/exec-transition.md) now accepts
  `--events`. The earlier check accepted a simulated missing `___wait4`
  kernel export. The new mode checks libc's wait and timer bindings, the
  utility's pselect import and all 26 timer and 16 child probe imports.
- Using cached build inputs from `f810128d7feec690f38f55ed6decb31e05319217`,
  each core and CLI profile rebuilt 51 affected XNU objects and 68 mldr
  objects. Both kernels and dyld binaries relinked with unchanged import
  and export sets.
- Both cached layouts of unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` passed the default, event and
  combined event and closefrom checks using the refreshed CLI kernel.
  All 24 simulated event mismatches and 36 prior negative controls were
  rejected.

This incremental link check did not install or execute a guest image.
Guest receipt size, returning exec, cancellation and retry, child retirement,
installed CLI testing, runtime provider review and qualification remain open.

## 2026-12-14 · Continue child cleanup after a failed wait

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `41bdfa711d8f3c549059e7348c158002be8955a3`](https://github.com/burdettadam/darling/commit/41bdfa711d8f3c549059e7348c158002be8955a3)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A failed launchd wait skipped helper retirement and the final group wait.
  After reaping the session leader, the controller now attempts each pinned
  child independently and drains the group. The first failure still prevents
  a successful cleanup report and fixture removal.
- A regression with two ordinary Linux children reproduced the skipped
  helper wait and passed after the change. Separate local runs covered
  no failure, each wait failing alone, and both failing. All 48 groups
  with 144 descendants ended with no remaining children or descriptor
  growth. Each injected failure retained its original error.
- 183 focused checks passed across startup, server, returning exec,
  selection recovery, execution receipts and VM contracts.

Linux supplied the processes and the wait failures were injected. Guest
retirement, live receipt size, returning exec, cancellation and retry,
installed CLI testing, runtime provider review and qualification remain open.

## 2026-12-14 · Report incomplete records when actor stdout closes

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `6bbc97c6251af25acdf38f92a88fe060c6cf5745`](https://github.com/burdettadam/darling/commit/6bbc97c6251af25acdf38f92a88fe060c6cf5745)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A child that closed stdout while keeping stderr open previously caused
  the controller to report a deadline on both empty and partial records.
  Startup and initial Mach-O now share the line wait. It reports early
  stdout closure while retaining partial bytes and the last guest marker.
  Terminal draining still collects late stderr after a complete record.
- All 30 local pipe cases across Bind, BindSent and Cancel rejected the
  incomplete stage and reaped the child. The longest observed wait was
  9.48 ms on this host. All 182 focused checks passed, including normal
  framing, cleanup, observer retries and receipt validation.
- The 90-file VM inventory changed only for the two controllers and their
  regression tests. The 122-file server inventory was unchanged.

These were Linux child processes and modeled records. Live guest receipt
size, returning exec, cancellation and retry, child retirement, installed
CLI testing, runtime provider review and qualification remain open.

## 2026-12-14 · Reduce startup receipt packing time

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `05d15f00cb5f2f6826784b646632abd09bbd44bd`](https://github.com/burdettadam/darling/commit/05d15f00cb5f2f6826784b646632abd09bbd44bd)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Startup packing now reuses canonical source encodings within each call.
  The regression test checks two independently allocated, equal commands.
  The old encoder serialized each three times. The new one does so once.
  Candidate measurements, restoration checks and receipt limits are unchanged.
- Three local models covered 5, 6 and 7 objects per generation with 1, 10
  and 26 retirement observations respectively. Both receipt stages were
  byte-identical to the previous encoder in three paired runs per model.
  Median CPU time for the largest model fell from 3.143 to 0.742 seconds.
  The startup component occupied 162,152 bytes before namespace packing
  and 87,112 bytes after it. These are modeled sizes.
- 176 focused tests passed across startup, server, returning exec, recovery,
  execution receipts and VM contracts. The VM inventory changed only for
  startup.py and test-startup-contract.py.

The failed hosted run did not retain its full receipt. Live guest receipt
size, returning exec, cancellation and retry, child retirement, installed
CLI testing, runtime provider review and qualification remain open.

## 2026-12-14 · Exercise child status through the sudo event loop

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `9e9bc3647504102cca7b6264ce8de3ea3606e7b6`](https://github.com/burdettadam/darling/commit/9e9bc3647504102cca7b6264ce8de3ea3606e7b6)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- `event-children.c` uses unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` utility events and the monitor's
  SIGCHLD registration and wait options. It requires a SIGSTOP, resume,
  exit status 37 and ECHILD on a second wait. No command is executed.
- 20 native runs passed. With the upstream select backend and Darling
  pselect and wait4 handlers, 24 runs passed normally and 24 with ASan
  and UBSan. Each replay retried interrupted waits. Both modes rejected
  wrong exit status and missed stop notifications. An independent host
  wait confirmed no remaining child after each replay.
- Both cached Darwin layouts linked and all 16 probe imports had staged
  providers on base `f810128d7feec690f38f55ed6decb31e05319217`.

Linux supplied fork and signal delivery. The adapter modeled an ordinary
child without a debugger or a suspended launch. Guest child retirement,
returning exec, cancellation and retry, installed CLI testing, runtime
provider review and qualification remain open.

## 2026-12-14 · Check direct Darwin sudo library dependencies

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `a3d3e739093c73b292121d14b485bea68618ed05`](https://github.com/burdettadam/darling/commit/a3d3e739093c73b292121d14b485bea68618ed05)
retains XNU `fa664bdae3589e9de0e979cca8181db1e9803adf` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The parser link diagnostic now checks the set of direct library names
  for the CLI and utility independently. Simulating an extra library with
  no symbol bindings in llvm-objdump output passed all four cases before
  the change. The diagnostic now rejects all four.
- Cached Darwin builds of unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` passed both isolated and system
  layout checks with and without the closefrom probe. The checker covered
  222 CLI and 131 utility imports. All 36 existing negative controls passed.
  The cached staging base was `f810128d7feec690f38f55ed6decb31e05319217`.

These are static checks. Live guest returning exec, cancellation and retry,
child retirement, installed CLI testing, runtime provider review and
qualification remain open.

## 2026-12-14 · Report terminal dimensions for console device names

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `e72ca40b6cfe96ae8d3346a641eb3640deff0c6b`](https://github.com/burdettadam/darling/commit/e72ca40b6cfe96ae8d3346a641eb3640deff0c6b)
pins [XNU `fa664bdae3589e9de0e979cca8181db1e9803adf`](https://github.com/burdettadam/darling-xnu/commit/fa664bdae3589e9de0e979cca8181db1e9803adf)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- With modeled console and PTY multiplexer names, four of six Linux PTY
  cases returned the environment fallback of 51 rows and 124 columns.
  FIODTYPE now checks the open descriptor with TCGETS for otherwise
  unclassified device paths. It does not reopen paths or change access.
- All six cases read the measured 33 rows and 99 columns after the fix,
  normally and with ASan and UBSan. The replay used unchanged sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` terminal and size routines,
  pinned libc isatty and Darling ioctl handlers. Nonterminal and invalid
  descriptors kept their expected behavior.
- The device type and 28 width checks passed with GCC and Clang, normally
  and under sanitizers. All four kernel and loader objects rebuilt across
  the two Darwin profiles with unchanged import and export sets.

Actual guest console naming and installed sudo remain unverified. Live
guest returning exec, cancellation and retry, child retirement, runtime
provider review and qualification remain open.

## 2026-12-14 · Preserve the first returning exec failure

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `39f0046036f09af718595db52b3c0cb2c0dda1b7`](https://github.com/burdettadam/darling/commit/39f0046036f09af718595db52b3c0cb2c0dda1b7)
retains XNU `ea4c1315b4e23bf02557b6c0843da0d0d655289e` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A repeated dispatch replaced the first error with a generic refusal on
  both a wrong native errno and a deadline expiry. The returning observer
  now retains its first bounded error through cleanup. A mismatch names
  the expected and observed errno without adding syscall arguments.
- Both regressions failed before the fix and passed afterward. The complete
  native observer suite passed 20 tests. Ten repeated runs each passed the
  controller, wrong-errno and deadline checks. All 35 checks in the five
  returning-only host groups passed locally.
- An ordinary Linux child actually returned E2BIG. With the modeled Server
  cancellation acknowledgement missing, the controller withheld retry and
  emitted no joined return observation. The valid path allowed a fresh exec.
  Guest markers and Server stages were modeled.

The hosted result remains unavailable. Live guest returning exec, cancellation
and retry, child retirement, installed sudo testing, runtime provider review
and qualification remain open.

## 2026-12-14 · Check alarm cancellation and reuse in the sudo event loop

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. This cycle changed only the diagnostic.

[Darling `64a70b49ffa8957b9ea3ebd32a3ddf1865e4ffb0`](https://github.com/burdettadam/darling/commit/64a70b49ffa8957b9ea3ebd32a3ddf1865e4ffb0)
retains XNU `ea4c1315b4e23bf02557b6c0843da0d0d655289e` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The event timer probe now cancels a pending alarm, verifies the remaining
  time and disarmed state, and schedules a one-second alarm through the same
  signal registration. Both exec_pty and exec_nopty in unchanged sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` import alarm.
- The Mach-O link matched one staged provider for each of 26 imports.
  Twelve Linux replays passed with the target-configured event loop,
  pinned libc alarm, Darling timers and pselect, including six runs with
  ASan and UBSan on the host adapter and emulation code. The native Linux
  probe passed. Six negative controls caught lost remaining time, skipped
  cancellation, early or absent alarms, a wrong byte and stale state.

Linux delivered signals through a test adapter. The guest signal trampoline
and installed sudo remain unverified. This exercises timer cancellation only.
Live guest returning exec, exec cancellation and retry, child retirement,
runtime provider review and qualification remain open.

## 2026-12-14 · Retain all 26 simulated retirement observations

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `9c7ce41b8013ffae30722bafd84a1191e9e4f0da`](https://github.com/burdettadam/darling/commit/9c7ce41b8013ffae30722bafd84a1191e9e4f0da)
retains XNU `ea4c1315b4e23bf02557b6c0843da0d0d655289e` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- If existing layouts fail, the startup encoder reclaims single-use string
  entries, assigns shorter indices to frequently used details and groups
  similarly sized entries for compression. Decoder, wire format, digests,
  size limits and lifecycle checks are unchanged.
- The new seven-object regression with precise timings failed on the
  previous commit. All 175 focused test executions passed with the fix.
- The historical input with 26 simulated retirement observations per case
  now fits in 163,471 bytes, down from 166,210. With a modeled 48 KiB
  returning failure the full namespace took 208,912 bytes and restored
  exactly. The 22-, 24- and 25-observation layouts stayed byte-identical.
- Across 24 additional timing and case-order variants, every startup result
  restored exactly. The largest used 163,692 of 163,840 bytes. Other inputs
  may still exceed the limit and must fail closed.

The lost hosted result remains unavailable. Live guest returning exec,
cancellation and retry, child retirement, installed sudo testing, runtime
provider review and qualification remain open.

## 2026-12-14 · Preserve terminal settings through sudo PTY operations

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `57b7da5a46617acf8b99d3668a0e83a5d3e42a3c`](https://github.com/burdettadam/darling/commit/57b7da5a46617acf8b99d3668a0e83a5d3e42a3c)
pins [XNU `ea4c1315b4e23bf02557b6c0843da0d0d655289e`](https://github.com/burdettadam/darling-xnu/commit/ea4c1315b4e23bf02557b6c0843da0d0d655289e)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- On Linux PTYs, the previous converter lost output delay and fill flags in
  255 of 256 combinations on each of read, destination copy and restoration.
  The offline replay used the unchanged terminal routines from sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`, Darling libc and the
  XNU ioctl handler. All 256 combinations passed after the fix, including
  under ASan and UBSan. Direct writes also matched all 256 native values.
- Linux lacks Darwin NL2 and NL3. Neither aliases NL1. This checks flag
  preservation only. Physical output timing was not measured.
- The extended PTY test failed ten checks with the previous handler and
  passed ten runs each with and without sanitizers after the fix. Both
  28-check width runs passed. Four Darwin handler objects rebuilt across
  core and CLI profiles. The PTY test cross-linked in two modes, with one
  staged provider per import for all 32 imports.

No installed guest sudo ran. Live returning exec, cancellation and retry,
child retirement, runtime provider review and qualification remain open.
The 26-observation historical stress case still exceeds the startup limit.

## 2026-12-14 · Fit more late retirement diagnostics

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `7791b8e87a39fd386a6a49faea974691a6b68e3b`](https://github.com/burdettadam/darling/commit/7791b8e87a39fd386a6a49faea974691a6b68e3b)
retains XNU `4f3ba31ef4f63056a6a449cbe1cc84fc55204f20` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- When the existing layouts cannot fit, the encoder tries grouping instance
  and selector publication records before long command lists. It uses the
  same flat references, decoder, size limits and exact restoration check.
- All 174 focused test executions passed, including the extended seven-object
  model with 26 retirement checks and a 48 KiB returning failure.
- A separate local replay used historical data with a simulated clock and
  probe responses in the retirement loop. With 24 and 25 observations per
  case, startup fell from 164,897 and 168,567 bytes to 159,332 and 162,440.
  Both namespaces restored exactly with a modeled 48 KiB failure. The
  22-observation encoding stayed unchanged. At 26 observations the fallback
  still needs 166,210 bytes and the 163,840-byte limit rejects the result.
  These simulations do not recover the missing hosted receipt.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Reclaim unused startup detail space

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. The decoder, size limits and retirement
checks are unchanged.

[Darling `ef87f89f13c3a71e8952079d76dd5a4d760d5cee`](https://github.com/burdettadam/darling/commit/ef87f89f13c3a71e8952079d76dd5a4d760d5cee)
retains XNU `4f3ba31ef4f63056a6a449cbe1cc84fc55204f20` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Grouping command lists can remove the last references to shared details.
  The encoder now remeasures the resulting table before adding individual
  launch commands. In a six-object model with 26 retirement observations,
  the grouped receipt fell from 164,250 to 162,931 bytes, below 163,840.
  It passed exact restoration with a full 48 KiB returning failure.
- Across 78 models, 52 grouped receipts shrank and 26 stayed the same
  size. All expanded exactly. A separate pipe replay preserved 255,999
  and 256,000 bytes unchanged. A 256,001-byte input fit in 212,024 bytes
  and restored exactly. The focused suites passed 174 test executions.
- A stress test added modeled retirement delays to historical data.
  The 22-observation variant fit. The 24- and 26-observation variants
  still failed closed at the startup limit. This is a remaining transport
  limitation. The missing hosted receipt has not been reconstructed.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Namespace child retirement diagnostics

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. The existing final wait and all retirement
requirements are unchanged.

[Darling `undefined`](https://github.com/burdettadam/darling/commit/undefined)
retains XNU `4f3ba31ef4f63056a6a449cbe1cc84fc55204f20` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A later cleanup error could obscure the final child check. Failed
  receipts now distinguish `no-status-ready` from `status-collected`.
  Both outcomes fail retirement. Only these labels can enter the bounded
  overflow diagnostic. Neither process IDs nor raw wait statuses are added.
- The new test reproduced both lost observations on the previous commit.
  It passed after the change. In 75 isolated Linux checks the final wait
  distinguished a pending child, a child with a collectable exit status and
  no remaining children. These checks used no guest or mounts.
- All 162 modeled failure receipts crossed a real pipe and expanded
  exactly. Of those, 106 initially exceeded 256,000 bytes. The largest
  final receipt was 255,132 bytes. This combines historical components
  with modeled observations. It cannot establish the size or cause of
  the missing receipt from [run 49185866843](https://github.com/burdettadam/darling/actions/runs/49185866843).

Live guest returning exec, cancellation and retry, child retirement,
installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Read-only line streams

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Test changes only. No system configuration
or policy was loaded.

[Darling `0888d384f9e4302001c1b999f758501959f82717`](https://github.com/burdettadam/darling/commit/0888d384f9e4302001c1b999f758501959f82717)
retains XNU `4f3ba31ef4f63056a6a449cbe1cc84fc55204f20` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The unmodified line test from sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` matched all six upstream
  outputs on Linux. The new stream probe matched them on files and
  pipes, joined a long continued line and distinguished a nonblocking
  read error from EOF. All 14 cases passed in four host parser runs,
  including ASan/UBSan. Both cached Darwin layouts linked the 13 probe
  imports and rejected 15 missing stream dependencies each.
- A separate Linux fixture compiled the pinned sudo line reader with
  Darling libc's flags, fdopen, getdelim, refill and stdio units.
  Three regular-file wrapper profiles passed 180 cases in total and
  repeated them under ASan/UBSan. The fixture supplied a stream layout,
  buffer allocation, locking stubs and controlled read-only transport.
  This does not verify the installed libc ABI or guest I/O.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Startup with missing standard descriptors

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Test and documentation changes only.

[Darling `77c03fd366241f86f250ed21fac4c1be6236a87c`](https://github.com/burdettadam/darling/commit/77c03fd366241f86f250ed21fac4c1be6236a87c)
pins [XNU `4f3ba31ef4f63056a6a449cbe1cc84fc55204f20`](https://github.com/burdettadam/darling-xnu/commit/4f3ba31ef4f63056a6a449cbe1cc84fc55204f20)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- An offline replay used the unchanged `fix_fds` body from sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. All eight combinations
  of open and closed standard streams passed twice per child in seven
  Darling wrapper configurations, normally and under ASan/UBSan.
  Missing streams became read/write null descriptors. Preserved pipes
  retained their data paths and close-on-exec flags. A second call
  needed no additional opens or duplications.
- The [dup2 regression](https://github.com/burdettadam/darling-xnu/blob/4f3ba31ef4f63056a6a449cbe1cc84fc55204f20/darling/tests/dup2-same-fd.c)
  now checks all seven repair cases. It passed 20 ordinary and 20
  sanitized Linux runs. A simulated failure of same-slot duplication
  rejected all seven. Both Darwin declaration modes linked with 18
  matched imports each.

The replay uses native descriptors with controlled path and transport
fixtures. Live guest returning exec, cancellation and retry, child
retirement, installed CLI testing, provider review and qualification
remain open.

## 2026-12-14 · Darwin CLI and utility bindings

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `34c20459bfa45f79d7eca056d609d7b02e1d38d3`](https://github.com/burdettadam/darling/commit/34c20459bfa45f79d7eca056d609d7b02e1d38d3)
retains XNU `03709b500b4c7a378671bb6e8fb2ef2093b4a289` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- In both cached layouts of unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`, the new check matched
  eager and lazy bindings against 222 distinct CLI imports and 131
  utility imports. The utility names libSystem for 120 and LibreSSL for
  11. The CLI uses a flat namespace. Every import had a staged export.
  Each layout rejected 21 missing symbol cases and 15 binding, provider
  and dependency mismatches.
- Rebuilt all 49 affected objects in each cached core and CLI profile
  using the four changed XNU runtime inputs. Relinked both kernel
  libraries and both loaders in temporary directories. Undefined and
  globally defined symbol sets were unchanged. Both layouts passed the
  parser and closefrom link checks with the rebuilt CLI kernel library.

This checks link metadata. No guest or installed sudo was run. Runtime
provider selection, returning exec, cancellation and retry, child retirement,
installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Hostname and user information dependencies

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `d81ffcff508347f7e3e32d51415aef73fc1d4810`](https://github.com/burdettadam/darling/commit/d81ffcff508347f7e3e32d51415aef73fc1d4810)
retains XNU `03709b500b4c7a378671bb6e8fb2ef2093b4a289` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The parser fixture skips user information collection. The link checker
  now inspects the actual CLI, utility and libc imports separately and
  checks the expected providers for hostname, working directory, limits,
  file status and system queries. Both cached Darwin layouts passed with
  40 parser imports and 47 with the closefrom regression. All 21 simulated
  missing imports and exports failed at the expected check. This tests
  staged symbols only. Runtime provider selection remains unverified.
- An offline host fixture combined the unchanged hostname unit from sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`, the pinned libc unit
  and Darling's hostname handler with synthetic system data. Seven limit
  settings each passed lengths 0 through 64 and an injected query error,
  both normally and under ASan/UBSan. No runtime change was indicated.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI testing, provider review and qualification remain open.

## 2026-12-14 · Read-only resource limit reporting

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Limit enforcement and policy are unchanged.

[Darling `d64a0e097a37c268c7bb0bcdb7f871d688970d03`](https://github.com/burdettadam/darling/commit/d64a0e097a37c268c7bb0bcdb7f871d688970d03)
pins [XNU `03709b500b4c7a378671bb6e8fb2ef2093b4a289`](https://github.com/burdettadam/darling-xnu/commit/03709b500b4c7a378671bb6e8fb2ef2093b4a289)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [resource limit test](https://github.com/burdettadam/darling-xnu/blob/03709b500b4c7a378671bb6e8fb2ef2093b4a289/darling/tests/getrlimit-report.c)
  detected 176 bytes for the old x86-64 emulation record against Darwin's
  16 bytes. Removing unused padding preserves the two field offsets.
  No incorrect limit value was observed. The new pair passed 32-bit and
  64-bit layout checks. All 24 cached Darwin consumer builds compiled
  with the changed header. Both test links resolved eight imports.
- The offline host fixture compared nine read-only queries in both flag
  modes across three descriptor profiles. The unchanged serializer from
  sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` produced ten
  expected strings including the RSS alias and rejected a short array.
  Normal and ASan/UBSan runs passed. The fixture supplied saved values
  directly from the query results. It did not set limits or execute sudo
  main, a policy or a guest.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Working directory lookup beyond PATH_MAX

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Test, documentation and XNU pin only.

[Darling `a583205ef702938c2f2ae6f1b7b4d168bb47c32b`](https://github.com/burdettadam/darling/commit/a583205ef702938c2f2ae6f1b7b4d168bb47c32b)
pins [XNU `f2fdd469ada5be0e6f24ac3ebe17353eabbd7fbc`](https://github.com/burdettadam/darling-xnu/commit/f2fdd469ada5be0e6f24ac3ebe17353eabbd7fbc)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [working directory test](https://github.com/burdettadam/darling-xnu/blob/f2fdd469ada5be0e6f24ac3ebe17353eabbd7fbc/darling/tests/getcwd-rename.c)
  now fills sudo's PATH_MAX buffer exactly, then grows the leaf by one
  byte while it is current. The next lookup must return ERANGE and a
  larger buffer must recover the entire path. Twenty standalone Linux
  runs passed. Wrong errno, false success and truncated retry controls
  were rejected normally and under ASan/UBSan.
- The host replay compiled the pinned Darling libc getcwd unit with
  adapters and used Darling's native getdirentries64 for the fallback.
  A 1,023-byte path fit with its terminator. A 1,024-byte path required
  the directory walk and a larger buffer. All seven wrapper builds
  passed normally and under sanitizers. Both Darwin declaration modes
  linked with 28 imports covered. Managed traversal and guest execution
  remain unverified.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Working directory identity after rename

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Test, documentation and XNU pin only.

[Darling `595ee0461a8cee6ccd84369ee6603dbe33d18a68`](https://github.com/burdettadam/darling/commit/595ee0461a8cee6ccd84369ee6603dbe33d18a68)
pins [XNU `4d125690a0b64281bac845e67d49125af9cb6f29`](https://github.com/burdettadam/darling-xnu/commit/4d125690a0b64281bac845e67d49125af9cb6f29)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- [getcwd-rename.c](https://github.com/burdettadam/darling-xnu/blob/4d125690a0b64281bac845e67d49125af9cb6f29/darling/tests/getcwd-rename.c)
  checks the physical directory after symlink traversal, rename, reuse of
  the old name and fchdir. It checks the PATH_MAX lookup used by sudo,
  exact storage and ERANGE with one byte less. Twenty standalone Linux
  runs passed. Stale names, wrong identities and incorrect short-buffer
  errors failed deliberately, normally and under ASan/UBSan.
- In a separate local replay the pinned Darling libc getcwd unit
  (`17773d855960ebfc35169fadb7060c89c46037fa`) ran with host adapters,
  real native wrapper functions and a temporary prefix. All seven builds
  passed normally and under sanitizers. The directory scan fallback was
  unused. Both Darwin declaration modes linked with all 26 test imports
  covered by staged providers. No guest, policy or installed sudo ran.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Native descriptor pathname errors

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No change to managed path selection.

[Darling `f3a1b83ca50402a5ddf29e16019dabbb85259014`](https://github.com/burdettadam/darling/commit/f3a1b83ca50402a5ddf29e16019dabbb85259014)
pins [XNU `b45d37031c688dd29cdfea0ffb70bd7542d394b6`](https://github.com/burdettadam/darling-xnu/commit/b45d37031c688dd29cdfea0ffb70bd7542d394b6)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Both Darwin builds of sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  import getcwd. The staged libc and kernel providers cover getcwd and
  five related pathname and metadata imports, including fcntl$NOCANCEL.
- With an actual closed directory descriptor the native path helper
  returned ENOENT. Both F_GETPATH commands previously passed it through.
  The wrapper now reports EBADF only when a native F_GETFD confirms it.
  An unavailable path on a still-open descriptor retains ENOENT.
- All seven wrapper variants passed 674 checks under ASan/UBSan.
  The local replay with the real resolver functions and a temporary
  prefix passed 688 checks, including guest-root projection and both
  error results. Four cached Darwin compile commands built the changed
  source. These checks did not execute guest libc or sudo.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Upstream descriptor cleanup regression

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Test tooling and documentation only.

[Darling `a4c3b963a6da1695500c1d35cec320218029fa93`](https://github.com/burdettadam/darling/commit/a4c3b963a6da1695500c1d35cec320218029fa93)
retains XNU `4ea7f9a079dd9a7b1d029145858f4c086d248996` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Both Darwin builds of unmodified sudo 1.9.17p2
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` selected the
  `proc_pidinfo` path and close-on-exec flags. The optional
  [`--closefrom` link check](../../tests/mldr/exec-transition.md)
  linked upstream's regression in both layouts. All 47 probe imports
  had staged providers. The original parser check covered 40 imports.
  A fallback object, unrelated probe and mixed layout each failed.
- In a separate unprivileged Linux replay, upstream's five checks passed
  across seven wrapper builds normally and under ASan/UBSan. The fixture
  checked that the pipe flags started clear and ended at FD_CLOEXEC with
  both ends still usable. It used the native phase of each build, Darling
  pipe and fcntl handlers and the self-list helper with a host adapter.
  This does not exercise guest libproc or managed descriptor inheritance.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Last matched returning-exec marker

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No changes to admission, retry release,
workflow selection or successful receipt validation.

[Darling `e4bf6add12d52a101b80eff9cce5cd0646630df1`](https://github.com/burdettadam/darling/commit/e4bf6add12d52a101b80eff9cce5cd0646630df1)
retains XNU `4ea7f9a079dd9a7b1d029145858f4c086d248996` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The returning fixture now keeps the last matched guest marker label
  separately from the rejected line. This distinguishes a missing control
  or final record from a missing guest marker. Only failure diagnostics
  include the label. Ordinary replacement diagnostics stay unchanged.
- All 92 focused tests passed, including bounded failure export and cleanup.
  A replay combined a modeled PRE with the retained rejected RETURN from
  [run 49116889495](https://github.com/burdettadam/darling/actions/runs/49116889495).
  All 131 read patterns preserved PRE and the rejected line digest.
  None advanced to observation or released retry.
- This replay does not reconstruct the later size failure in
  [run 49185866843](https://github.com/burdettadam/darling/actions/runs/49185866843).
  No hosted run was started.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Exec error socket lifetime

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only tests and documentation changed.

[Darling `5568c41fcdc90cc20ba587b519bec62856a4f5aa`](https://github.com/burdettadam/darling/commit/5568c41fcdc90cc20ba587b519bec62856a4f5aa)
retains XNU `4ea7f9a079dd9a7b1d029145858f4c086d248996` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A local replay of unmodified sudo 1.9.17p2
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` PTY monitor callbacks
  used Darling socket, terminal and wait handlers. Matching sudo's signal
  masking across fork and event registration fixed an early-exit race in
  the replay. Foreground and background self-exec, ENOENT and E2BIG passed
  40 cases each on select and pselect, then again under ASan/UBSan.
- The separate `--selected-retry --error-socket` host test received E2BIG
  after rollback, then EOF before the replacement exited. Both retirement
  orders passed normally and under ASan/UBSan. Clearing close-on-exec in a
  disposable copy failed as expected. The default and selected baselines
  passed. Invalid flag combinations were rejected.
- The monitor used a test child. The separate retry used a modeled peer.
  Neither ran sudo main, policy or an installed guest command.

Live guest returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · PTY status writes after peer shutdown

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only tests and documentation changed.

[Darling `a3523e489c3819a3820cd74cd9e386658c5a8bd5`](https://github.com/burdettadam/darling/commit/a3523e489c3819a3820cd74cd9e386658c5a8bd5)
pins [XNU `4ea7f9a079dd9a7b1d029145858f4c086d248996`](https://github.com/burdettadam/darling-xnu/commit/4ea7f9a079dd9a7b1d029145858f4c086d248996)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The tty status test now verifies a reply after the peer closes its write
  side. After peer exit, select and pselect report write readiness and the
  send fails with EPIPE while SIGPIPE is ignored. The test restores the
  previous disposition. Substituting EIO failed the check as expected.
- Native and Darling socket adapters each passed 20 runs per wait backend
  normally and under ASan/UBSan. Both Darwin declaration modes linked.
  Each had 40 imports with a matching staged provider.
- The local replay used unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` sender callbacks,
  signal setup and event loop with Darling stream and wait handlers.
  Four closure cases passed on both backends with default and ignored
  initial SIGPIPE, normally and under sanitizers. The parent dropped its
  queued messages on EPIPE. The monitor did not resend a failed status.
  Reused descriptor numbers carried fresh messages. Signal delivery,
  duplication and close used host facilities.

No guest run. Live returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · PTY status messages on local streams

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only tests and documentation changed.

[Darling `ccd86949ed5e82018def1ce6ff3f5f90678b608d`](https://github.com/burdettadam/darling/commit/ccd86949ed5e82018def1ce6ff3f5f90678b608d)
pins [XNU `2d20f673652f38d8abe9f8fec1e14201369a4da6`](https://github.com/burdettadam/darling-xnu/commit/2d20f673652f38d8abe9f8fec1e14201369a4da6)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The tty status test now waits for the reader to consume the first word
  before sending the second, then sends a truncated record and half-closes.
  Dropping MSG_WAITALL in the host adapter failed the full-record check.
- Native Linux and Darling socket adapters passed 20 runs per wait backend
  with select and pselect, both normally and under ASan/UBSan. The resize
  and device adapters passed their checks. Both Darwin declaration modes
  linked and each had 39 imports with one matching staged provider each.
- Local controls compiled upstream sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` PTY and monitor callbacks
  unchanged with a host socket bridge. Each normal and sanitized run
  observed 40 wait-all receives including all seven splits of a status
  record, 14 short reads, EOF, interruptions and a subsequent successful
  read. Synthetic records exercised no command or policy.

No guest run. Live returning exec, cancellation and retry, child retirement,
installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Terminal character width translation

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `4bb3eb077bf9855ebeb5bc43a5be1acf518e460d`](https://github.com/burdettadam/darling/commit/4bb3eb077bf9855ebeb5bc43a5be1acf518e460d)
pins [XNU `bcc745b3318b8eaf1da068ddc0b2f45ee98ac3d1`](https://github.com/burdettadam/darling-xnu/commit/bcc745b3318b8eaf1da068ddc0b2f45ee98ac3d1)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The old converter widened CS6 and CS7 to CS8 on reads and ordinary writes.
  Decode CSIZE as one field in both directions. Soft writes retain the
  destination's control word. No changes to sudo or error handling.
- On Linux x86-64, run `sh darling/tests/tty-settings/run-host.sh` in XNU.
  The previous handler failed 8 of 28 checks. GCC, Clang and GCC ASan/UBSan
  passed all 28 after the fix. The local Clang ASan runtime was unavailable.
- On a Linux PTY, six of twelve explicit requests previously sent the wrong
  width. All twelve now match at the ioctl boundary. Twelve soft writes
  retained CS8. The PTY normalizes widths, so this does not establish
  six- or seven-bit hardware support. Linux libc reported EINVAL for CS6
  and CS7 even though the underlying ioctl succeeded.
- Unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  terminal copy, raw and restore controls passed normally and under GCC
  ASan/UBSan. The host tty suite passed ten runs per mode. Both Darwin
  emulation variants compiled.

Guest returning exec, cancellation and retry, child retirement, installed
CLI validation, provider review and qualification remain open.

## 2026-12-14 · Terminal tab delays during raw mode and restore

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `ed9e0dcec3d1c24b1eadb5ec6069dddfa3d78141`](https://github.com/burdettadam/darling/commit/ed9e0dcec3d1c24b1eadb5ec6069dddfa3d78141)
pins [XNU `7157f5d570cb8609c854342955c7803a60c4de10`](https://github.com/burdettadam/darling-xnu/commit/7157f5d570cb8609c854342955c7803a60c4de10)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A Linux PTY replay with unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` terminal routines and
  Darling libc `17773d855960ebfc35169fadb7060c89c46037fa` restored
  TAB1 and TAB2 as TAB3. Linux encodes expansion using both delay bits.
  The XNU emulation now translates each setting in both directions.
- All four settings survived raw mode and restore. With output processing
  enabled, only TAB3 expanded a leading tab. Copy and restore checks passed
  normally and under ASan/UBSan. The expanded tty test covered 32 output
  flag combinations and passed ten host runs per mode. Both Darwin emulation
  objects compiled and the tty test linked with both declaration modes.
- Both sudo layouts import `setlocale`. A temporary core locale staging
  matched 418 files and 824 links with no dangling links. All six
  `en_US.UTF-8` categories were present. Guest locale behavior is untested.

Live guest returning exec, cancellation and retry, child retirement, installed
CLI validation, provider review and full qualification remain open.

## 2026-12-14 · Darwin startup slots and parser exports

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only tests and documentation changed.

[Startup slots `d75bfa199524abfe1420f7052c9bbf00fd356c35`](https://github.com/burdettadam/darling/commit/d75bfa199524abfe1420f7052c9bbf00fd356c35),
[Darwin exports `0bdda97c670dec0284094edc547b76a93c5c7f64`](https://github.com/burdettadam/darling/commit/0bdda97c670dec0284094edc547b76a93c5c7f64)
and [forwarded symbols `6b23d3f4f2804817ac7e6719046a651f4a98d081`](https://github.com/burdettadam/darling/commit/6b23d3f4f2804817ac7e6719046a651f4a98d081)
retain XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The host parser now uses the dynamic startup accessors from Darling libc
  `17773d855960ebfc35169fadb7060c89c46037fa`. They share the
  loader's argument and environment vectors with sudo's hooks. A copied
  environment slot failed even when it held the same pointer.
- Unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  passed 46 Linux parser cases and 54 Darling cases on the host. All 54
  passed again under ASan/UBSan. Four runs passed the 80 exec, 32 image,
  82 descriptor and 42 + 28 stack checks.
- System and isolated Darwin builds each had 9 local references and 40
  imports in the parser and hooks. Staged libraries covered all 40, including
  five libc aliases backed by `libsystem_platform`. Twelve modeled metadata
  omissions and a swapped layout were rejected.

The host fixture supplies the startup slots. Link checks cannot establish
guest dyld selection. Live returning exec, cancellation and retry, child
retirement, installed CLI validation, provider review and qualification remain open.

## 2026-12-14 · Program names after loader relocation

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Diagnostic checks `08286a67eab1bfc5a26adb6717d367353d46419c`](https://github.com/burdettadam/darling/commit/08286a67eab1bfc5a26adb6717d367353d46419c)
and [name checks `a9e9caf037e044e8b7314fdb8fe1e85f476a7095`](https://github.com/burdettadam/darling/commit/a9e9caf037e044e8b7314fdb8fe1e85f476a7095)
retain XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Linux `warnx` could read a stale name after argument relocation. The
  host fixture routes option warnings through sudo's utility reporter.
  Eight invocation spellings cover help, version and invalid options.
- Unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  passed 46 Linux parser cases. With option and name routines from Darling
  libc `17773d855960ebfc35169fadb7060c89c46037fa`, all 54 passed
  with Clang and again under ASan/UBSan. A wrong basename was rejected.
  All four runs passed 80 exec, 32 image, 82 descriptor and 42 + 28 stack
  checks. Both Darwin layouts resolved 49 parser and hook references each.
- A private name slot and simulated notification leave guest startup and
  Darwin warning output unverified. The Darwin checks were link only.

Guest returning exec, cancellation and retry, child retirement, installed
CLI validation, provider review and qualification remain open.

## 2026-12-14 · Late returning-exec failure diagnostics

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest run or workflow changes.

[Darling `49a186eca7e906597278adbfcc05b76df00925a0`](https://github.com/burdettadam/darling/commit/49a186eca7e906597278adbfcc05b76df00925a0)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- A modeled fifth-case failure reached 67,209 bytes and the local workflow
  logger refused the 48 KiB export. The producer now shortens diagnostic
  text only on oversized failed returning results. Original byte counts,
  hashes, errors, cleanup outcomes and structured observations remain.
  Completed results and fitting failures are unchanged. Structured evidence
  alone exceeding the bound still causes export refusal.
- All 91 focused tests passed. Four text variants produced failed results
  between 49,147 and 49,150 bytes. Six local pipe replays preserved the
  emitted results exactly, including failure status.

Live guest returning exec, cancellation and retry, child retirement, installed
CLI validation, provider review and qualification remain open.

## 2026-12-14 · Returning report capacity during delayed cleanup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest run or workflow changes.

[Startup transport `88fa6f76e2ad07c606145f36075e29ca69340cd9`](https://github.com/burdettadam/darling/commit/88fa6f76e2ad07c606145f36075e29ca69340cd9)
and [recovery counts `3fff651abb13ed8d5da40ad1002b1cbf5665fced`](https://github.com/burdettadam/darling/commit/3fff651abb13ed8d5da40ad1002b1cbf5665fced)
retain XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The model with 26 retirement observations per case and a full 48 KiB
  returning result reached 279,808 bytes against a 256,000-byte limit.
  When ordinary grouping falls short, the producer now compresses remaining
  inline command lists with the existing bounded codec. Status and cleanup
  fields remain inline. Recovery counts the decoded evidence entries.
- All 146 local tests passed. Four local pipe replays preserved canonical
  evidence and failure status. The delayed full-size replay used 209,352
  bytes. The previous hosted failure's exact receipt remains unavailable.

Live guest returning exec, cancellation and retry, child retirement, installed
CLI validation, provider review and qualification remain open.

## 2026-12-14 · Child supervision and startup cleanup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest or production changes.

[Actor supervision `dfa0e19063bf7d4e20e15ce640b9c0af4429b6cf`](https://github.com/burdettadam/darling/commit/dfa0e19063bf7d4e20e15ce640b9c0af4429b6cf)
and [case cleanup `6508398e35e1b0c870cf4cefdeff3a8ff707844f`](https://github.com/burdettadam/darling/commit/6508398e35e1b0c870cf4cefdeff3a8ff707844f)
retain XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The startup supervisor reserves its selector before spawning. A failure
  unregistering the observer no longer skips child retirement. Independent
  handles are released even when closing the selector fails.
- Startup and Server cases share the same cleanup helpers. A repeated
  close cannot hide an earlier failure. Failed descriptor closes are
  recorded once and uncertain retirement prevents fixture removal.
- Local tests passed for startup (74), Server contracts (48), returning
  exec (10), native observation (20) and workflow contracts (5). Tests
  used private host children and simulated errors without guest mounts.

Live guest returning exec, cancellation and retry, child retirement, installed
CLI validation, provider review and qualification remain open.

## 2026-12-14 · Returning exec cancellation order

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. This change covers host tests only.

[Darling `f18b1e3738d0aa68eb2280a9e59c215032673dcb`](https://github.com/burdettadam/darling/commit/f18b1e3738d0aa68eb2280a9e59c215032673dcb)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [selected retry test](../../tests/mldr/xnu-exec-transition.md#selected-ordinary-retry)
  now runs listener-first and explicit-cancellation-first cleanup after
  both a refused Bind and a Linux `E2BIG` return. In each order, the first
  handler released the image and any bound environment outside the locks.
  Two local controls retained an extra reference and failed as expected.
- The default caller passed 187 checks. Both schedules passed with GCC,
  Clang and GCC ASan/UBSan. The independent observer recorded the error
  and a fresh replacement for each child. All 20 observer tests passed.

The fixture controls Bind and scheduling and calls Server methods locally.
Live guest returning exec, cancellation and retry, child retirement, installed
CLI validation, provider review and qualification remain open.

## 2026-12-14 · System-prefix sudo build and layout checks

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No authorization changes.

[Darling `2c6567b55f3c674a195e1889fec5c9279253dae5`](https://github.com/burdettadam/darling/commit/2c6567b55f3c674a195e1889fec5c9279253dae5)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Cross-compiled unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  with the system recipe and the same cached Darling toolchain used for
  the isolated build. All 17 products agreed on library IDs, load paths,
  command types and versions after accounting for the prefix difference.
  The system CLI referenced `/usr/libexec/sudo/libsudo_util.0.dylib`.
  All 348 references across 43 libraries resolved in scratch copies.
- The [parser link check](../../tests/mldr/exec-transition.md) previously
  accepted a complete build from the opposite layout. It now honors an
  explicit `SUDO_LAYOUT`. Both builds matched all 49 symbol classifications.
  Ten layout cases, six mixed combinations and twelve earlier negative
  controls passed.

No install, signing or guest execution took place. Installed CLI behavior,
guest returning exec, cancellation and retry, child retirement, provider
review and qualification remain open.

## 2026-12-14 · Unmodified sudo CLI library paths

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No authorization changes.

[Darling `4b8fba03eb03f5eca83624ab1aca30be6917c5c6`](https://github.com/burdettadam/darling/commit/4b8fba03eb03f5eca83624ab1aca30be6917c5c6)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [parser link test](../../tests/mldr/check-sudo-parser-link.py)
  matched all 49 symbol classifications for the isolated build of sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The CLI, probe and
  utility library agreed on the versioned install path and both version
  fields. Twelve negative controls caught metadata or reference mismatches.
- Following the CLI's four direct loads through scratch copies found
  348 references to 43 libraries. All paths and compatibility versions
  matched without the unversioned utility alias. This covers recorded
  Mach-O dependencies only. No guest program ran.

The system layout, installed CLI, guest returning exec, cancellation and
retry, child retirement, provider review and qualification remain open.

## 2026-12-14 · Native loader startup and packaging

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No authorization or admission changes.

[Darling `7d579830984cbc549b1191eaeee24e2c33ff34ac`](https://github.com/burdettadam/darling/commit/7d579830984cbc549b1191eaeee24e2c33ff34ac)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The three registered socket path tests passed three times on each
  native loader. Both were staged under temporary directories. Startup
  stopped before opening a guest image.
- The [packaging step](initial-macho/build.py) now checks the recorded
  native libraries for the ELF interpreter and every direct dependency
  before changing the runtime copy. Removing each required entry in turn
  stopped packaging in all six cases. Complete inputs produced identical
  packaged bytes before and after this change.
- All 22 focused tests passed. Scratch manifests combined the recent
  loaders with 41 core or 48 CLI library files from earlier local builds.

These were partial staging checks. The full runtime inventory, live guest
returning exec, cancellation and retry, retirement, installed CLI validation,
provider review and qualification remain open. No guest or sudo command ran.

## 2026-12-14 · Loader assembly dependency records

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No changes to authorization or admission.

[Darling `a29f332ffb0a6547c4314941c9945dc211d3b00d`](https://github.com/burdettadam/darling/commit/a29f332ffb0a6547c4314941c9945dc211d3b00d)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Clang with Unix Makefiles generated compiler dependency files for only
  65 of 68 loader objects. The loader's CMake rules now use Clang's
  existing dependency flags for assembly when compiler tracking is enabled
  for C and CMake has left the assembly setting unspecified.
- Both incremental builds generated all three missing records. Each
  assembly object and both loaders stayed byte-identical. A second build
  compiled zero loader objects. The 372 compiler inputs matched the prior
  supplemental inventory apart from the generated commit identifier.
- Nine CTests passed per configuration. The arm64 Apple vector test skipped
  on x86-64. All 18 focused inventory and library tests passed. An isolated
  inventory test read the three records and rejected an untracked source.

These checks cover loader inputs. The complete runtime inventory, guest
returning exec, cancellation and retry, retirement, installed CLI checks,
provider review and qualification remain open. No guest or sudo command ran.

## 2026-12-14 · Fresh loader builds and native retry storage

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No authorization or admission changes.

[Darling `b061b86ec7dd98868199e4724cc5d32e22fb296e`](https://github.com/burdettadam/darling/commit/b061b86ec7dd98868199e4724cc5d32e22fb296e)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Fresh core and focused CLI CMake builds compiled all 68 loader objects
  per configuration and the RPC archive at `2b2644aca32fa0640469596d8534c0060d88f495`.
  The 372 compiler inputs matched across profiles after normalizing paths.
  Three assembly objects per build were reproduced byte for byte to
  supplement missing dependency files. Activation stayed off.
- The retry fixture failed with a read-only `/tmp`. It now creates and
  unlinks its source inside the runner's private temporary directory.
  Each profile passed nine focused CTests. The arm64 Apple vector test
  skipped on x86-64. The standalone manifest test passed. ASan/UBSan
  passed 264 loader checks and 30 parser cases with pinned option routines.
- A scratch inventory paired the new CLI loader with twelve prior build
  artifacts. All 13 individual content changes and omissions were detected.

No runtime was installed. These focused builds do not cover all components
or qualify a guest. Guest returning exec, cancellation and retry, retirement,
installed CLI checks, provider review and qualification remain open.

## 2026-12-14 · Interpreter names and executable metadata

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No changes to authorization or admission.

- [Loader fix `2b20759c0ee7fbb9f109f303c2ab580eb2ae824b`](https://github.com/burdettadam/darling/commit/2b20759c0ee7fbb9f109f303c2ab580eb2ae824b)
  shares host path translation between interpreter arguments and stack
  metadata. A sibling directory with a similar name keeps its full path
  under `SYSTEM_ROOT`. Trailing root separators no longer remove the
  leading slash. Already guest-supplied executable metadata stays unchanged.
- [Loader tests `36c5214f380c4fc7ed42c6a42b3881ae01340db6`](https://github.com/burdettadam/darling/commit/36c5214f380c4fc7ed42c6a42b3881ae01340db6)
  check both fields on the stack using the real interpreter helper. The
  prior sources failed four standalone and six loader checks.
  XNU remains `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
  `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.
- Passed 13 interpreter and 9 target checks, 264 loader checks, 30 sudo
  parser cases, 187 default caller checks, 28 selected retry checks and
  29 with the observer. The loader and parser passed ASan/UBSan. Core
  and CLI loaders relinked using three rebuilt objects in each build.

These are host results. Guest returning exec, cancellation and retry,
child retirement, installed CLI checks, provider review and qualification
remain open. No guest, interpreter or sudo command ran.

## 2026-12-14 · Empty guest arguments and native retry

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No admission or authorization changes.

- [Loader fix `4b52e238056f19b1fc0b2825da256d50d840616b`](https://github.com/burdettadam/darling/commit/4b52e238056f19b1fc0b2825da256d50d840616b)
  keeps the original string address when a target in the loader name has
  no guest arguments. UBSan caught a null pointer in the previous move.
  The regression checks the cleared prefix, empty guest vector and first
  environment entry on the stack.
- [Retry test `dda2e1f40b259db63d2989640e3e797ff0afa554`](https://github.com/burdettadam/darling/commit/dda2e1f40b259db63d2989640e3e797ff0afa554)
  uses the same relocation helper after Linux returns E2BIG and a short
  retry replaces the process. An altered suffix failed the new check.
  XNU remains `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
  `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.
- Passed 9 target checks, 256 loader checks, 30 sudo parser cases, 187
  default caller checks, 28 selected retry checks and 29 with the observer.
  ASan/UBSan passed for the loader, parser and unobserved caller suites.
  Both core and CLI loaders relinked with the two rebuilt objects and
  the remaining objects from the earlier local builds.

Image preparation and Bind remain modeled. Live guest returning exec,
cancellation and retry, child retirement, installed CLI validation, provider
review and qualification remain open. No guest or sudo command ran.

## 2026-12-14 · Environment lookups on the loader stack

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only tests and documentation changed.

[Darling `ca9d68d32f7218576d30da41eb37eaf34bdf5c90`](https://github.com/burdettadam/darling/commit/ca9d68d32f7218576d30da41eb37eaf34bdf5c90)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [host test](../../tests/mldr/exec-transition.md#actual-source-controls)
  compiles the unchanged sudo environment hooks and dispatcher at
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. A synthetic
  guest-only value exposed the previous host lookup. The parser now reads
  the environment on the loader stack through private test symbols.
- All 255 loader checks and 30 parser cases passed, including ASan/UBSan.
  Controls detected host lookup, a host-only entry copied to the guest,
  and an omitted empty variable. The Darwin link check still matched 49
  references. No hooks were registered.

This tests parser output before policy or execution. Guest returning exec,
cancellation and retry, retirement, installed CLI checks, provider review
and qualification remain open. No target executable ran.

## 2026-12-14 · Darwin parser link check

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only tests and documentation changed.

[Darling `3b729637d82476f9c1135e80c4aa42bd4b4114f1`](https://github.com/burdettadam/darling/commit/3b729637d82476f9c1135e80c4aa42bd4b4114f1)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [link check](../../tests/mldr/check-sudo-parser-link.py) uses the
  unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  x86-64 parser, environment hooks, dispatcher and utility dylib.
  The initial fixture linked without the hooks but imported `getenv`.
  The actual CLI defines it locally.
- With both hook objects, the fixture matched the unstripped CLI for
  all 49 references (9 local and 40 imported). Three negative controls
  rejected missing hooks or an incorrect comparison binary. All 255 host
  loader checks and 26 parser cases passed, including ASan/UBSan.

This comparison covers symbol classification. The CLI uses a flat namespace
and the fixture uses two-level linking. Runtime resolution, guest returning
exec, cancellation and retry, retirement, installed CLI checks, provider
review and qualification remain open. No target executable ran.

## 2026-12-14 · Invocation names on the loader stack

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Darling `9c0ff8177d9f89adefe6ad38353f1861f811a9de`](https://github.com/burdettadam/darling/commit/9c0ff8177d9f89adefe6ad38353f1861f811a9de)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Moving the Linux argument strings left the host program name pointing
  into an option. In the [loader test](../../tests/mldr/exec-transition.md)
  this caused `sudoedit --help` to select sudo usage. The unchanged sudo
  program name utility now uses a private fallback slot in this test.
- All 255 loader checks and 26 parser cases passed locally, including
  bare and absolute sudo and sudoedit names with short and long help and
  version options. The test checks the invocation and executable path
  separately. Controls caught a stale name and changes to either path.
- The pinned Darling getter also passed with a controlled name slot.
  Target startup and the target setter remain untested.

No guest, policy, editor or command ran. Guest returning exec, cancellation
and retry, child retirement, installed CLI checks, provider review and
qualification remain open.

## 2026-12-14 · Darling option parsing with unmodified sudo

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Darling `ba912623c61a2134d0efdfcce28597cfec36e341`](https://github.com/burdettadam/darling/commit/ba912623c61a2134d0efdfcce28597cfec36e341)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The [loader test](../../tests/mldr/exec-transition.md#actual-source-controls)
  accepts `--darling-getopt` with `--sudo-parser`. It builds the option
  routines from libc `17773d855960ebfc35169fadb7060c89c46037fa`
  for Linux and links them to the unchanged sudo parser at
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
- The host and Darling providers passed all 14 cases. The Darling tests
  passed with GCC, Clang and ASan/UBSan. All 255 loader checks passed.
  Removing either option object stopped the link. Host and target headers
  agreed on the x86-64 option structure layout and argument constants.

No option mismatch was observed. The remaining libc interfaces and program
name handling use host support. The installed CLI, guest returning exec,
cancellation and retry, child retirement, credential provider review and
full qualification remain open. No guest, policy or command ran.

## 2026-12-14 · Upstream sudo parser on loader stack arguments

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Darling `b806d27f9361b66909a4df06bc4a0f4493fe1288`](https://github.com/burdettadam/darling/commit/b806d27f9361b66909a4df06bc4a0f4493fe1288)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The optional [loader test](../../tests/mldr/exec-transition.md#actual-source-controls)
  sends the 64-bit stack arguments to unmodified `parse_args.c` from sudo
  1.9.17p2 at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
- Ten cases passed normally and with ASan/UBSan, covering help, version
  mode, option and assignment boundaries, directory arguments, empty
  strings, spaces, tabs and UTF-8. Five negative controls detected changes
  to the program name, version flag, empty argument, directory or assignment.
  The 255 existing loader checks passed.
- The target parser object imports `getopt_long`, `getprogname`, `optarg`
  and `optind`. The linked target records `libsystem_c` for all four.

The parser test uses Linux libc, a host-configured static sudo utility
library and controlled loader entry. It stops before policy or command
execution. Target libc behavior, installed CLI, guest returning exec,
cancellation and retry, child retirement, credential provider review
and full qualification remain open.

## 2026-12-14 · Native Server and loader packaging

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `c9bc10c584be2235eb1fe6b0bf450141674c94cc`](https://github.com/burdettadam/darling/commit/c9bc10c584be2235eb1fe6b0bf450141674c94cc)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The Server runtime check now identifies the first library that differs.
  Six focused tests passed. An inert test using the measured inventory
  named the correct library in 36 cases covering absence and changed
  size, digest or source path.
- Built darlingserver, server-startup-test and initial-macho-test from
  `6a72caf6086a0ba6fe2521dd937836ef7e2c0b15` offline. The compiler settings matched
  across 46 shared production sources. Checked 301 dependency files.
- Combined those three targets with the original native loader from
  `f810128d7feec690f38f55ed6decb31e05319217`. The packaging helper
  copied nine libraries totaling 15,324,512 bytes. Original and stripped
  Server inputs and reversed input order produced identical file inventories.

This covers the Server and loader subset. The full VM probe and consumer,
native link evidence, complete installation, guest returning exec,
cancellation and retry, child retirement, credential provider review
and sudo qualification remain open. No guest or sudo execution occurred.

## 2026-12-14 · Required libraries in the returning-exec package

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `05e0a52912177cea6ef68eecb3acc85b7fb41dc1`](https://github.com/burdettadam/darling/commit/05e0a52912177cea6ef68eecb3acc85b7fb41dc1)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The returning-exec builder checks required absolute `/usr/lib/` imports
  from both images before writing its receipt. A missing dependency now
  identifies the importing image and library path. Weak imports remain optional.
- The focused build at `f810128d7feec690f38f55ed6decb31e05319217`
  supplied 40 libraries, dyld and mldr for a disposable packaging replay.
  The unsigned caller and replacement reached 340 library references.
  The complete set passed. A smaller control passed structural checks
  but lacked required Objective-C and resolver libraries.
- All 40 individual library omissions were detected. Two failed existing
  manifest checks and 38 failed the new check. The restored package and
  all 116 focused tests passed.

This is static build evidence. No full installation, signed guest run or
sudo execution occurred. Complete source and installed runtime verification,
guest returning exec, cancellation and retry, child retirement, credential
provider review and full qualification remain open.

## 2026-12-14 · Runtime receipt diagnostics and build layout

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review.

[Darling `1ee7225ea87c1b427037ddba64102191ce39bbb7`](https://github.com/burdettadam/darling/commit/1ee7225ea87c1b427037ddba64102191ce39bbb7)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Receipt verification now names changed required runtime files in sorted
  order. All nine manifest tests passed, including simultaneous changes,
  a changed shell symlink target and unrelated receipt metadata.
  The receipt format and full comparison are unchanged.
- A non-executable scratch copy of the focused CLI build at
  `f810128d7feec690f38f55ed6decb31e05319217` matched all 13 required
  hashes using the generated install paths. Individual content changes
  altered only the corresponding digest. All 13 missing paths failed.
- Across 17 sudo products, 46 Darling libraries, bash and ncurses, 408
  static library references resolved to 47 paths with matching compatibility
  versions. Of those paths, 39 under `/usr` and one under `/opt` are
  outside the 13 required receipt entries.

This checks build products only. No system install, installed receipt or
guest execution. Complete source inventory, installed runtime validation,
returning exec, cancellation and retry, child retirement, credential-provider
review and full qualification remain open.

## 2026-12-14 · Ordinary loader startup after native layout retry

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Darling `6bbfae67b8309d93e369086d7b4086efaaa51471`](https://github.com/burdettadam/darling/commit/6bbfae67b8309d93e369086d7b4086efaaa51471)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Two Linux children each re-executed through the layout retry path.
  The extracted loader main removed its prefix and moved seven arguments.
  Both children preserved six ordered environment entries on the guest
  stack. A native-only addition stayed out of the guest environment.
- Normal and ASan/UBSan runs each passed 71 loader execution, 32 image,
  82 descriptor and 70 stack metadata checks. Both environment cases
  detected a changed argument, a duplicated environment entry, an
  uncleared suffix and either missing vector terminator.

The fixture controls registration, mapping and image loading. It rejects
selected startup and stops at guest entry. No guest or sudo CLI ran.
Guest returning exec, cancellation and retry, child retirement, installed
manifest, credential-provider review and full qualification remain open.

## 2026-12-14 · Argument and environment vectors on the loader stack

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Darling `6bde79d09f93e39cd33d31bd1c9278ee7170cb48`](https://github.com/burdettadam/darling/commit/6bde79d09f93e39cd33d31bd1c9278ee7170cb48)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- After a Linux self-exec, the selected fixture skips the loader prefix
  and feeds the six remaining arguments and five restored environment
  entries to setup_stack64. It checks both arrays, their terminators
  and the following Apple metadata.
- All 70 stack checks passed across five layouts, including relocated
  strings in the 32-bit cases. Four negative controls per layout detected
  incorrect argument and environment entries and missing terminators.
- Default and selected XNU runs passed 187 and 27 checks, both normally
  and under ASan/UBSan. The observed run passed 28 checks, including
  the kernel E2BIG return and fresh exec after modeled cancellation.

No guest, live Server or sudo CLI ran. Guest returning exec, cancellation
and retry, child retirement, installed manifest, credential-provider
review and full qualification remain open.

## 2026-12-14 · Sealed guest environment across an exec retry

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Darling `5b04fe6574e7c5df288738a3740a484aee21ad7f`](https://github.com/burdettadam/darling/commit/5b04fe6574e7c5df288738a3740a484aee21ad7f)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Each modeled Bind checks a distinct five-entry snapshot. After a host
  self-exec, the replacement uses mldr's actual environment reader and
  seal validator. It checks the empty value, whitespace, duplicate names,
  order and terminator after closing the snapshot. Both attempts keep
  the guest entries out of the native environment.
- The default caller passed 186 checks and the selected retry passed 19,
  both normally and with ASan/UBSan. The observed retry passed 20 checks
  including a real kernel E2BIG return and fresh exec after modeled
  cancellation. Four negative controls caught a stale snapshot, exchanged
  duplicate entries, altered whitespace and a native guest marker.

No guest, live Server or sudo CLI ran. Guest returning exec, cancellation
and retry, child retirement, installed manifest, credential-provider review
and full qualification remain open.

## 2026-12-14 · Argument preservation on returning exec errors

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only host tests and documentation changed.

[Darling `0e6dbedb5cdf0ce1d5fb8e38102e9bd92aa979e1`](https://github.com/burdettadam/darling/commit/0e6dbedb5cdf0ce1d5fb8e38102e9bd92aa979e1)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The ordinary XNU caller fixture now reuses both input arrays after
  ENOENT and checks the outgoing vectors before a modeled E2BIG return.
  All 179 checks passed normally and with ASan/UBSan. The selected retry
  and observer variants compiled. Neither retry ran in this cycle.
- Separate local replays linked the same 19 checks to unchanged
  sudo_execve from sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
  Both native Linux and target-configured callers returned -1 with
  errno 2 for ENOENT and 7 for E2BIG. The final execution
  boundary was simulated. No command or guest image ran.
- Four negative controls detected changed argument bytes, reordered
  duplicate environment names, caller vector mutation and incorrect errno.

The selected environment uses a separate sealed snapshot. Live guest
returning exec, cancellation/retry, child retirement, installed manifest,
credential-provider review and full qualification remain open.

## 2026-12-14 · Restoring alarm handlers during sudo cleanup

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only the diagnostic changed.

[Darling `e013106fe58385bda72bbc9924d5bc45b72eadb4`](https://github.com/burdettadam/darling/commit/e013106fe58385bda72bbc9924d5bc45b72eadb4)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- `event-timers.c` checks that the prior SIGALRM handler, mask and flags
  return after explicit event removal and after freeing the base first,
  as in free_exec_closure in sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
  The restored handler received a signal in both cases.
- The target Mach-O link passed. All 60 target-configured Linux replays
  passed through pinned Libc, libplatform and Darling sys_sigaction,
  including 30 with ASan/UBSan on the emulation and host bridge.
  A separate replay delivered two one-second alarms using pinned alarm().
- Ten native Linux runs passed. Eight negative controls detected the
  expected failures, including a changed mask, ignored signal and
  missing registration.

Linux delivered signals through a test adapter. Guest signal dispatch,
the signal trampoline and the sudo CLI remain unverified. Returning exec,
guest cancellation/retry, child retirement, the installed manifest,
credential-provider review and qualification remain open.

## 2026-12-14 · Interrupted waits and alarm delivery

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. Only the diagnostic changed.

[Darling `7c004a44b7d01e0bbe7b015ccf24e0bb49d5be34`](https://github.com/burdettadam/darling/commit/7c004a44b7d01e0bbe7b015ccf24e0bb49d5be34)
retains XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- `event-timers.c` registers SIGALRM through SUDO_EV_SIGINFO like
  exec_pty in unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
  It checks the callback's signal number, read readiness, byte value
  and removal of the reader's deadline. The target Mach-O link passed.
- In 60 local replays the target-configured event loop and cancelable
  Darwin pselect wrapper retried an unrelated interruption with less
  time left. Each run delivered one alarm and one read. The replay used
  ordinary descriptors and descriptors 1024 and 1056, both time paths
  and 30 runs with ASan/UBSan on the host bridge and emulation code.
- The native Linux probe passed 22 runs. Five negative controls caught
  a stale deadline, early firing, missed cancellation, missing wakeup
  and incorrect byte.

Linux signal delivery and host ABI adapters limit these results. Neither
the guest probe nor the sudo CLI ran. Returning exec, guest cancellation
and retry, child retirement, installed manifest, credential-provider
review and full qualification remain open.

## 2026-12-14 · Event timers and clock selection

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No runtime or clock policy changed.

[Darling `da51ae41e5184956cb21cbe53444a4c9f733fde7`](https://github.com/burdettadam/darling/commit/da51ae41e5184956cb21cbe53444a4c9f733fde7)
keeps XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- `event-timers.c` linked against the target libsudo_util from unchanged
  sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. All nine sudo imports
  matched exports. The probe checks callback order, elapsed time,
  rescheduling and cancellation. It reports the clock sample separately.
- In 40 local Linux replays with target-configured event, gettime and
  Libc code, sysconf(_SC_MONOTONIC_CLOCK) returned -1. Sudo used realtime.
  All passed through Darling pselect and gettimeofday with both vDSO and
  syscall paths, including 20 with ASan/UBSan on the host bridge and
  emulation code. No system clock was changed.
- Ten native Linux runs passed with a monotonic clock. Three negative
  controls detected a stale deadline, early firing and missed cancellation.

The Mach-O probe still needs a guest run. Behavior during wall-clock
changes is unverified. Guest returning exec, cancellation/retry, child
retirement, installed manifest, credential-provider review and full
qualification remain open.

## 2026-12-14 · PTY slave name and device identity

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. This cycle changed tests only.

[Darling `c9f04f44f57a4094cffd9bb0ff2fdca73113f77c`](https://github.com/burdettadam/darling/commit/c9f04f44f57a4094cffd9bb0ff2fdca73113f77c)
pins [XNU `d26424dfbeadc88a4a484f0470c22b6f129e6a53`](https://github.com/burdettadam/darling-xnu/commit/d26424dfbeadc88a4a484f0470c22b6f129e6a53)
and retains Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  get_pty object imports openpty. The compiled Libc openpty object
  imports ptsname_r. The extended tty-ioctls test compiled and linked
  as Mach-O with strict warnings against the existing target libraries.
- With host openpty, pinned Libc ptsname_r and Darling's terminal
  handler and formatter, 10 normal and 10 ASan/UBSan runs passed.
  Checks cover slave device identity, terminated names, exact fit,
  ERANGE for a short buffer and ENOTTY on a pipe without output changes.
  A separate check passed for 13 simultaneous PTYs and detected
  deliberately mismatched descriptors.

No runtime defect was reproduced in this subset. Guest openpty and sudo
were not executed. Installed manifest, guest returning exec, cancellation
and retry, child retirement, credential-provider review and qualification
remain open.

## 2026-12-14 · SDK paths and compiler dependency diagnostics

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No runtime source changed.

[Darling `2233e9f858fae9cac5dcf3819a94e6bddd2fff79`](https://github.com/burdettadam/darling/commit/2233e9f858fae9cac5dcf3819a94e6bddd2fff79)
keeps XNU `5acb7f779ba2c328bb303a930e114100f3690bf2` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The returning build's generated include map was correctly empty.
  All 1,207 SDK paths whose spelling changed during resolution originated
  in the checkout. Across the project, 1,962 paths traversed symlinks.
  All 1,047 distinct links matched their Git blobs. No path under the
  build directory resolved to a project source.
- Core inventory failures now identify the build-relative dependency
  file and retain the original cause. Three new cases reproduced missing
  context. A separate CMake/Clang test mapped one generated directory to
  its tracked header and reported both the missing header and its .d file
  when the header was moved.
- All 32 selected inventory, profile, returning and VM contract tests
  passed. The compiler-input subset for the 3,082 dependency files
  retained its previous digest.

The complete source inventory and installed manifest remain unverified.
No guest or sudo executable ran. Live returning exec, cancellation/retry,
child retirement, credential-provider review and qualification remain open.

## 2026-12-14 · Compiler input checks for the returning build

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. This change affects build diagnostics only.

[Darling `05f0a276138e31f921b923f9b6388d75600b44dc`](https://github.com/burdettadam/darling/commit/05f0a276138e31f921b923f9b6388d75600b44dc)
uses the existing XNU `5acb7f779ba2c328bb303a930e114100f3690bf2` and
Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The shared Make dependency reader groups ordinary filename characters.
  Escapes and unsupported operators still use the original checks.
  All 3,082 dependency files from the previous core rebuild produced the
  same 535,511 ordered references. One paired local comparison measured
  5.33 and 0.57 CPU seconds for parsing alone.
- All 50,000 generated examples agreed on output or refusal. The 44 Server
  build tests, five inventory and profile checks, ten modeled returning
  tests and five VM contract checks passed.
- Replayed compiled_inventory against the read-only build. Verified 6,587
  project inputs against Git blobs. The 5,220 generated and 736 system
  records also matched. The serialized subset was identical in both runs.
  No generated include aliases appeared in this build.

The checkout still lacks 106 recursive repository entries. This subset
cannot establish a complete source inventory or the size of its envelope.
Installed manifests, a live returning receipt, cancellation/retry, child
retirement, provider review and runtime qualification remain open. Neither
the guest nor the sudo executable ran.

## 2026-12-14 · Returning build and loader dependency check

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled.
This checkpoint records a focused local rebuild. No runtime source changed.

Tested [Darling `f810128d7feec690f38f55ed6decb31e05319217`](https://github.com/burdettadam/darling/commit/f810128d7feec690f38f55ed6decb31e05319217)
with XNU `5acb7f779ba2c328bb303a930e114100f3690bf2`, Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9` and unmodified sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

- Rebuilt both configurations from the pinned sources. CMake dependency
  files traced nine changed runtime inputs to ten objects per variant,
  including two extra signal-header consumers. The final kernels and
  loaders differed in file hash from the manual links. Their named Mach-O
  sections, imports and exports matched. Use the CMake outputs for follow-up.
- The local libSystem-only check missed libobjc.A and libresolv.9. For a
  focused core build include `--target system system_loader mldr darlingserver
  objc resolv-darwin`. This added both libraries plus libc++ and libc++abi.
  The hosted build already selects `all`. No workflow change is needed.
- Linked the ordinary returning caller and replacement. Verified 342 core
  and 405 CLI dependencies with no missing names or compatibility-version
  differences. All 17 sudo outputs retained their imports and library links.
  The generated install rules matched 43 core paths and 13 CLI manifest paths.
- Eight native tests passed three times each. One ARM64-only test skipped.
  Ten modeled returning tests, five VM contract tests and six native send
  scenarios passed.

Both source trees are partial. No installation, signing, guest launch or
sudo execution occurred. The complete source and installed manifests, live
returning receipt, cancellation/retry, child retirement, credential-provider
review and runtime qualification remain open.

## 2026-12-14 · File locking and offset restoration

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review. No runtime source changed.

[Darling `7550c8439d4159edea39d59ca5f3ef62fa5e6322`](https://github.com/burdettadam/darling/commit/7550c8439d4159edea39d59ca5f3ef62fa5e6322)
pins [XNU `5acb7f779ba2c328bb303a930e114100f3690bf2`](https://github.com/burdettadam/darling-xnu/commit/5acb7f779ba2c328bb303a930e114100f3690bf2).
Server stays at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The target build of unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  selects HAVE_LOCKF. A probe linked against its libsudo_util. The same
  probe passed Linux replays with pinned Libc lockf, upstream locking.c
  and Darling fcntl and lseek wrappers in two configurations, ordinary
  and ASan/UBSan. Coverage included lock contention above 8 GiB,
  interruption, retry, offset restoration, closed descriptors and PTYs.
- Extended the readonly-open fixture. A child checks the lock's absolute
  range independently, including an adjacent request and retry after
  unlock. Managed files still refuse all three lock commands before a
  native call. All 660 checks across seven configurations passed. Both
  sanitizer controls detected a one-byte overlap.

The replay used host processes and signal delivery. An interrupted record
lock does not establish guest exec cancellation or retry. Guest returning
exec, child retirement, installed manifest, credential-provider review
and runtime qualification remain open. Neither the guest nor the sudo
executable ran.

## 2026-12-14 · Preserve terminal control settings during soft updates

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and maintainer review.

[Darling `ebc68bd5b70e492f19037bbb6aaf1ec818d92ff8`](https://github.com/burdettadam/darling/commit/ebc68bd5b70e492f19037bbb6aaf1ec818d92ff8)
pins [XNU `3f91f8977343085d6c169be69effdcb1884f598b`](https://github.com/burdettadam/darling-xnu/commit/3f91f8977343085d6c169be69effdcb1884f598b).
Server stays at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Replayed unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  with pinned Libc termios and Darling ioctl handlers on Linux. Before
  the fix sudo_term_copy changed the destination speed from 9600 to 19200.
  All three actions failed the new tty-ioctls check.
- Darling now honors [TCSASOFT](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/tcsetattr.3.html)
  by retaining the destination control word when CIGNORE is set. A failed
  read returns its error without a write. Ordinary setters still change
  control flags and speed.
- The same copy replay retained 9600. All four raw-mode combinations
  restored software settings and preserved subsequent control changes in
  ordinary and ASan/UBSan runs. The full host tty-ioctls adapter passed
  ten runs per mode. Interrupted reads produced no writes.
- Rebuilt regular and dyld kernel objects, kernel libraries and loaders for
  both configurations. The target regression linked. Only the kernel changed
  among 46 CLI inputs. All 17 sudo outputs retained their imports and links.

No guest or sudo executable ran. Guest PTY behavior, returning exec,
cancellation/retry, retirement, the installed manifest, credential-provider
review and runtime qualification remain open.

## 2026-12-14 · Foreground terminal resizing

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No runtime source changed.

[Darling `353eb83411addf94c2468129dfaa65a4a43f34d4`](https://github.com/burdettadam/darling/commit/353eb83411addf94c2468129dfaa65a4a43f34d4)
pins [XNU `ce6da0eddb504c95e7bb20ca24dbc3535d6204c3`](https://github.com/burdettadam/darling-xnu/commit/ce6da0eddb504c95e7bb20ca24dbc3535d6204c3).
Server stays at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Replayed unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  terminal detection and size helpers on Linux with pinned Libc isatty
  and Darling ioctl handlers. Both ordinary and ASan/UBSan runs passed
  PTY sizing, partial zero sizes, environment defaults, non-terminals
  and bad descriptors. The adapter used host fstat and descriptor paths.
- Extended tty-status-channel to resize the PTY after foreground transfer.
  The child checks that SIGWINCH interrupts its masked pselect wait and
  verifies rows, columns and both pixel dimensions. The target linked.
- All 40 host sessions using Darling pselect, signal masks and terminal
  handlers passed. Another 40 used the process and device lookup adapter.
  Controls detected a wrong device, wrong column count and missing signal.

Guest signal delivery, sudo's live PTY monitor, returning exec,
cancellation/retry, retirement, installed manifest, credential-provider
review and runtime qualification remain open. No guest or sudo executable
ran in this cycle.

## 2026-12-14 · Terminal lookup through devname

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. This cycle changed tests only.

[Darling `3cef07f2617b190600cd72ec9ddad6780b1413a1`](https://github.com/burdettadam/darling/commit/3cef07f2617b190600cd72ec9ddad6780b1413a1)
pins [XNU `e51d177ba0ec441fe6ed3e8acb4c2cf61e0bf0f3`](https://github.com/burdettadam/darling-xnu/commit/e51d177ba0ec441fe6ed3e8acb4c2cf61e0bf0f3).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The CLI build of unmodified sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
  selects HAVE_KINFO_PROC_44BSD and HAVE_DEVNAME. The earlier generic
  directory search did not cover this combination.
- Replayed both upstream lookup units with pinned Darling Libc
  `17773d855960ebfc35169fadb7060c89c46037fa` on Linux. All 24 ordinary
  and 24 sanitized trials covered detached and attached sessions, exact
  and short name buffers, and an unknown device. The adapter used real
  PTYs, the project process parser, and modeled Darwin directory entries,
  device numbers and process records.
- The expanded tty-status-channel test checks the controlling device
  against the open slave and both [devname(3) interfaces](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/devname.3.html).
  Its target binary linked. All 40 host adapter sessions passed, and both
  negative controls rejected a mismatched device number.

Neither the guest nor the sudo executable ran. Guest device lookup,
signal behavior, returning exec, cancellation/retry, retirement, the
installed manifest, credential-provider review and runtime qualification
remain open.

## 2026-12-14 · Inherited signal dispositions before command exec

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest or sudo executable ran.

[Darling `3aa6ab848e16be0eeed597f9d20932326dc32df1`](https://github.com/burdettadam/darling/commit/3aa6ab848e16be0eeed597f9d20932326dc32df1)
pins [XNU `4f406909a4b8d0964aefe587c8ec19b047033fc5`](https://github.com/burdettadam/darling-xnu/commit/4f406909a4b8d0964aefe587c8ec19b047033fc5).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Before the first guest handler install, querying SIGCHLD could miss an
  inherited ignore. Replacing SIGTTIN or SIGTTOU could return a runtime
  handler. Both operations now report the same guest action. Signal
  routing, startup and kernel child-reaping policy are unchanged.
- A host replay linked unchanged src/signal.c from sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` with Darling sigaction.
  Three of four initial cases failed. After the fix all 40 ordinary and
  40 sanitized cases passed, including checks after a real host exec.
  The adapter modeled terminal startup handlers and sigexc notifications.
- The expanded spawn test linked. Its action checks passed in 40 host
  runs covering inherited settings and explicit SETSIGDEF. [POSIX exec](https://man7.org/linux/man-pages/man3/exec.3p.html)
  permits either result for an inherited SIGCHLD ignore. The test checks
  consistency and an explicit reset. Actual guest reaping remains open.
- Rebuilt core and CLI kernel and dyld. Unmodified sudo retained the
  same 17 outputs, 46 library inputs and 2,051 matched imports.

Guest stop reasons, returning exec, cancellation/retry and retirement
still need verification. The installed manifest, credential-provider
review and unmodified sudo runtime qualification remain open.

## 2026-12-14 · Signal masks during handler execution

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest or sudo executable ran.

[Darling `2a0e1faa2bbd436a3e650cb29007696e3b9312f4`](https://github.com/burdettadam/darling/commit/2a0e1faa2bbd436a3e650cb29007696e3b9312f4)
pins [XNU `b12773bf527ca9d7c32008c3b42fe374dd911bac`](https://github.com/burdettadam/darling-xnu/commit/b12773bf527ca9d7c32008c3b42fe374dd911bac).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Upstream event.c installs handlers with a full mask. Despite correct
  query results, the installed mask could defer the signal representing
  SIGSTOP. Darling now filters SIGKILL and SIGSTOP once at installation
  for both direct Linux handlers and the saved mask used by sigexc.
  Signal mapping and default stop handling are unchanged.
- Host comparisons across five signals and four masks went from ten
  mismatches to zero. Direct delivery confirmed the fix for SIGCHLD,
  SIGTTIN and SIGTTOU. The SIGUSR1 and SIGTSTP comparisons used stored
  state. These checks also passed ten times under sanitizers.
- The expanded wait-stop-reason test requires a stop before the handler
  exits. All four new cases failed on the previous code and passed on
  the fix in ten ordinary and ten sanitized runs with modeled guest
  delivery. The target binary linked. Live guest delivery remains open.
- Relinked both kernel and dyld profiles. Unmodified sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` rebuilt with the same
  17 outputs, 46 library inputs and 2,051 matched imports.

Returning exec, cancellation/retry, child retirement, the installed
manifest, credential-provider review and unmodified sudo runtime
qualification still require separate evidence.

## 2026-12-14 · Process signal masks and child notifications

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest or sudo executable ran.

[Darling `98109a197a1e54d6045fad8741c896b56db41f15`](https://github.com/burdettadam/darling/commit/98109a197a1e54d6045fad8741c896b56db41f15)
pins [XNU `7186cb26402a8a2e6c68b276659fbae6e7fa2754`](https://github.com/burdettadam/darling-xnu/commit/7186cb26402a8a2e6c68b276659fbae6e7fa2754).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Sudo blocks a full signal set during non-PTY startup and event handling.
  Darling's sigprocmask could block and report the Linux stand-in for
  SIGSTOP. It now shares sigaction's filter for SIGKILL and SIGSTOP on
  input and output. The underlying signal mapping is unchanged.
- Seven host mask discrepancies fell to zero. Ten ordinary and ten
  sanitized runs checked native and reported masks, pending delivery,
  and restoration. The expanded target sigpending test linked.
- Host replays passed 240 ordinary and 480 instrumented sanitized trials.
  A separate sanitized run failed a pipe-count assertion. In 96 controlled
  terminal handoffs, waiting for exit before the next waitpid let one
  callback collect both stop and exit after one pipe read. All 96 verified
  status, reaping and cleanup. Two reads are not guaranteed. The earlier
  failure lacked detailed counts and its cause remains unconfirmed.
- Rebuilt both kernel and dyld profiles and unchanged sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. All 17 outputs retained
  the same 2,051 matched imports across 46 library inputs.

Guest stop reasons, returning exec, cancellation/retry and retirement
still need verification. The installed manifest, credential-provider
review and unmodified sudo runtime qualification remain open.

## 2026-12-14 · Saved signal masks and repeated suspension

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest or sudo executable ran.

[Darling `f24379f091b1789aefc8a3fa7adf0e39f7ace7e3`](https://github.com/burdettadam/darling/commit/f24379f091b1789aefc8a3fa7adf0e39f7ace7e3)
pins [XNU `03f8fcf9d787385557628e8a0d54c7d1722665df`](https://github.com/burdettadam/darling-xnu/commit/03f8fcf9d787385557628e8a0d54c7d1722665df).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Sudo's event loop saves and restores handlers with sigaction. A host
  probe of Darling's syscall found that replacing SIGCHLD, SIGTTIN or
  SIGTTOU exposed a SIGSTOP bit and dropped Darwin-only mask bits.
  Query and replacement now report the same saved Darwin mask. Handler
  installation and signal routing are unchanged.
- The probe passed for five signals and two masks in one ordinary and
  ten sanitized runs. The expanded signal-state-report test linked for
  the target. A separate sigprocmask check still reported SIGSTOP.
- A host replay of upstream non-PTY handling checked four alternating
  stops per command plus terminal handoffs. An initial sanitized run
  failed a strict empty-pipe check. In 480 follow-up trials, three had
  one unread SIGCHLD byte after dispatch. All command results, handler
  restoration, child reaping and descriptor cleanup checks passed.
  This replay used Linux sigaction. The syscall probe tested the fix.
- Relinked core and CLI kernel and dyld and rebuilt unchanged sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The same 17 outputs
  retained all 2,051 matched imports across 46 library inputs.

Guest stop reasons, returning exec, cancellation/retry and retirement
still need verification. The installed manifest, credential-provider
review and unmodified sudo runtime qualification remain outstanding.

## 2026-12-14 · Distinguishing terminal stop reasons

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. This cycle changed tests only.

[Darling `dd1e47683bd89aace34a5b2c4710e80fca7621b8`](https://github.com/burdettadam/darling/commit/dd1e47683bd89aace34a5b2c4710e80fca7621b8)
pins [XNU `4d6b4ac9d3e4ed47c0e72166a178b1e0ff97f85f`](https://github.com/burdettadam/darling-xnu/commit/4d6b4ac9d3e4ed47c0e72166a178b1e0ff97f85f).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- `darling/tests/wait-stop-reason.c` checks SIGSTOP and SIGTSTP in
  separate non-orphan groups. It observes each stop with waitid WNOWAIT,
  consumes it with waitpid, continues the child and checks its exit.
- In both ordinary and sanitized host runs, ten native pairs and ten
  pairs through Darling's waitid and wait4 passed. Both Darling calls
  returned 17 for SIGSTOP and 18 for SIGTSTP.
- A separate host model issued SIGSTOP in the default SIGTSTP path.
  Both calls then returned 17. All 20 negative controls caught the
  discrepancy. The model exercises just that action from sigexc.c.
- The target diagnostic linked with warnings treated as errors. Run it
  in an ordinary guest to check live delivery before changing routing.
  Neither the guest nor the sudo executable ran in these checks.

Returning exec, cancellation/retry, child retirement, installed manifest,
credential-provider review and unmodified sudo runtime qualification
remain open.

## 2026-12-14 · Non-PTY suspension and terminal handoff

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled
pending qualification and review. No guest or sudo executable ran.

[Darling `1b094b6bb47ba08ef915e4de6fefcd34026768e2`](https://github.com/burdettadam/darling/commit/1b094b6bb47ba08ef915e4de6fefcd34026768e2)
pins [XNU `e746523ebd62a6a23827abc7fad0249cafc52502`](https://github.com/burdettadam/darling-xnu/commit/e746523ebd62a6a23827abc7fad0249cafc52502).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Replayed unchanged suspend_parent.c and the non-PTY monitor from sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` on the host. All 48 ordinary
  and 48 sanitized trials passed. SIGSTOP and SIGTSTP suspended the parent.
  SIGTTIN and SIGTTOU prompted foreground handoff. Checks covered resume,
  command status, reaping and cleanup.
- The existing terminal regression now continues the stopped group and
  checks that the original read or tcsetpgrp finishes in the foreground.
  All 12 cases passed ten times each with and without sanitizers using
  Darling terminal and read routines on Linux. The target test linked.
- The replay used native Linux signal delivery and Darling wait conversion.
  The guest default handler in sigexc.c issues Linux SIGSTOP for both
  SIGTSTP and SIGSTOP. Check whether the parent sees Darwin 17 instead
  of 18 for SIGTSTP in the guest. Signal routing is unchanged.

Guest returning exec, cancellation/retry, retirement and live job control
remain open. The installed manifest, credential-provider review and
unmodified sudo runtime qualification still require separate evidence.

## 2026-12-14 · Non-PTY child retirement and waitid status

**NOT_QUALIFIED**. No guest or sudo executable ran. Production sudo and
privilege activation remain disabled pending qualification and review.

[Darling `52a780582f5f2df0cf544d4cba17d041c977d2d8`](https://github.com/burdettadam/darling/commit/52a780582f5f2df0cf544d4cba17d041c977d2d8)
pins [XNU `a6f4ac4c48c11b415dd898e82363c907025ebd68`](https://github.com/burdettadam/darling-xnu/commit/a6f4ac4c48c11b415dd898e82363c907025ebd68).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- The non-PTY monitor uses waitpid with a wildcard PID. An independent
  waitid observation before reaping exposed a mismatch. Both waitid
  variants reported Linux signal numbers 10 and 12 where waitpid reported
  Darwin 30 and 31. They now share SIGCHLD's status conversion. An exit
  code of 10 stays 10. The x86_64 target's Linux siginfo record measured
  136 bytes before the header fix and 128 after it.
- Ten sanitized host runs checked both signals, ordinary exit, stop,
  continue and ECHILD. The expanded guest waitid test linked. Direct
  syscall calls in this test still emit SDK deprecation warnings.
- Ordinary and sanitized host replays each passed 60 non-PTY trials with
  upstream event registration, callbacks and cleanup. Each trial reaped
  a sibling and the command, preserved the command result and checked
  handler and descriptor cleanup. Each run included 12 selected retries.
  Signal delivery and the absence of traced children were modeled in the
  host adapter. No privileged startup was involved.
- Relinked kernel and dyld for the cached core and CLI profiles. Rebuilt
  unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
  All 17 outputs retained their dependencies and 2,051 matched imports.
  The probe used waitid as an observer. Sudo itself still uses waitpid.

Guest returning exec, cancellation/retry, child retirement and live signal
delivery need separate evidence. The installed manifest, credential-provider
review and unmodified sudo runtime qualification remain outstanding.

## 2026-12-14 · Preserve SIGINFO across signal translation

**NOT_QUALIFIED**. No guest or sudo executable ran. Production sudo and
privilege activation remain disabled pending qualification and review.

[Darling `325811e76ef2882f16c646e9da3c51449a76249c`](https://github.com/burdettadam/darling/commit/325811e76ef2882f16c646e9da3c51449a76249c)
pins [XNU `277d78c9eadbd034f41abf7702c3ea1babc89b75`](https://github.com/burdettadam/darling-xnu/commit/277d78c9eadbd034f41abf7702c3ea1babc89b75).
Server remains at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- Upstream sudo registers SIGINFO in its non-PTY execution path. Darling
  already mapped it to Linux SIGPWR. The reverse conversion omitted it.
  The expanded sigpending test reproduced the missing pending bit before
  the fix. The same controlled Linux test passed ten ordinary and ten
  sanitized runs after the fix. The sigprocmask argument now also compiles
  with strict pointer conversion checks.
- Each of two host runs (ordinary and ASan/UBSan) passed 12 queued and
  timed signal pairs through unchanged sudo event sources. Two queued
  signals coalesced to one callback. A signal during pselect interrupted
  the wait and reached the next callback. The pipe drained to EAGAIN,
  masks were restored and descriptors closed. These tests use host
  signal registration with an adapter and Darling's conversion routines.
- The older pipe fixture sometimes observed child exit before its EOF
  callback (5/180 with the change, 6/180 before). All missed cases had
  correct status and an empty pipe. Retain that limitation. A closer
  replay used the monitor's close-on-exec stream socket pair, foreground
  handshake and a real helper exec before stopping. It passed all 540
  targeted trials and 72 monitor cases per ordinary and sanitized run.
- Relinked the kernel library and dyld from cached core and CLI builds
  with the two changed units. Rebuilt unchanged sudo
  `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` against the updated CLI library.
  All 17 outputs retained the same dependencies and 2,051 matched imports.
  The updated sigpending probe linked. Runtime binding is unverified.

Guest signal delivery, returning exec, cancellation/retry, child retirement,
an installed manifest and unchanged sudo qualification remain open.
Overlapping credential providers still require separate maintainer review.

## 2026-12-14 · Extended pselect interruption and retry

**NOT_QUALIFIED**. No guest code ran. Production sudo and privilege
activation remain disabled pending qualification and maintainer review.

[Darling `ed3821f046d593d501a5ffb5272ccab92761fe71`](https://github.com/burdettadam/darling/commit/ed3821f046d593d501a5ffb5272ccab92761fe71)
pins [XNU `65d7451e8733e8fcbdc37e37357c1e19129abf31`](https://github.com/burdettadam/darling-xnu/commit/65d7451e8733e8fcbdc37e37357c1e19129abf31).
Only the host test changed in XNU. Server remains at
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- `darling/tests/select-masks/run-host.sh` now covers descriptors 1024
  and 1056 with 33 and 34 Darwin words. A bounded wait times out, a real
  timer signal interrupts the next wait, and a pipe byte makes the retry
  ready. The test checks the caller's timeout, adjacent word, interrupted
  copyout and cancellation dispatch counts.
- GCC and Clang each passed six ordinary and six ASan/UBSan runs.
  Each run included 72 queued waits, six extended waits and two injected
  errors. Both GCC variants also passed after pinning.
- The controlled host replay used unchanged event and monitor sources
  from sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. Ordinary and sanitized
  runs each passed 72 monitor cases including 12 selected retries.
  In two additional cases per run the upstream loop delivered a timeout,
  retried after EINTR and delivered the read callback once.
- A cross-linked public API probe and the retained sudo event object both
  imported `_pselect$DARWIN_EXTSN` and weak `___darwin_check_fd_set_overflow`.
  The host replay models the descriptor check and calls Darling's syscall
  implementation. Live public wrapper behavior still needs guest evidence.

The installed manifest, guest returning exec, cancellation/retry, child
retirement and unchanged sudo runtime qualification remain outstanding.
Credential-provider review remains separate.

## 2026-12-14 · Loader and shell build checks for unchanged sudo

**NOT_QUALIFIED**. Production sudo and privilege activation remain disabled.
No installation, signing, staging, daemon startup or guest execution.

- Built mldr, dyld and Darling Server for returning core
  `8bd9f549e1d72167641b2362a9d08ae3d894b8b9` and focused CLI
  `a71d67226615dfebb01acd4d9a4be8aac3d7ae64`. Both use the XNU
  and Server pins below. Both native startup pairs resolved the same nine
  runtime files including the ELF interpreter.
- Checked both retained builds of unmodified sudo 1.9.17p2. All eight
  executables per build requested `/usr/lib/dyld` and had entry points
  inside executable text. Both dyld images declared that path and had
  initial instruction pointers in executable text.
- Each build had 405 library references across the 17 sudo outputs and
  46 Darling libraries. All install names and compatibility versions
  matched. For 25 references to libdyld, the recorded current version
  was 0.0.0 and the final library reported 421.1.0. Each dyld link also
  emitted eight duplicate-symbol warnings. Live binding remains untested.
- Added the pinned Bash unit to the local CLI build and built the launcher.
  All 13 runtime manifest paths had corresponding build outputs and
  generated install rules, including the planned `sh` link to Bash.
  The previous 82 Mach-O inputs were unchanged. This does not establish
  an installed manifest.
- Eight host tests passed three times each, covering loader paths, target
  selection, segment mapping, both stack metadata widths, process startup,
  message reuse and stalled sends. The ARM64-only vector test skipped.

Next check the configured extended pselect path. Guest returning exec,
cancellation/retry, child retirement, installed runtime verification and
unchanged sudo qualification remain open. Credential-provider review
stays with maintainers.

## 2026-12-14 · Unmodified sudo 1.9.17p2 builds and links locally

**NOT_QUALIFIED**. No guest code ran. Production sudo and privilege
activation remain disabled pending qualification and maintainer review.

- Tested [Darling `a71d67226615dfebb01acd4d9a4be8aac3d7ae64`](https://github.com/burdettadam/darling/commit/a71d67226615dfebb01acd4d9a4be8aac3d7ae64)
  with XNU `393556713bdb4273f48859ae3a3d115b770201de` and
  Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.
- Unchanged upstream sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` built
  twice from clean out-of-source directories with the existing isolated
  configure recipe. The focused CLI build used 46 local Darling libraries,
  including libutil, PAM, LibreSSL 3.3.6 and zlib. Credential activation
  was off. This was a build-tree check. No installation or staging.
- Both builds produced 17 x86_64 Mach-O images targeting macOS 10.15,
  with matching dependencies and import names. Sixteen were byte-identical.
  Each front end embeds its own LibreSSL configure path.
- All 2,051 imports had at least one matching export. Static matching
  cannot determine live bindings. The front end selected the upstream
  flat-namespace option. Overlapping credential exports need separate
  maintainer review before any qualification decision.
- The configured event loop imports `_pselect$DARWIN_EXTSN`. The earlier
  controlled build used `_pselect$1050`. The PTY status probe linked
  against both ABI variants using the default flags and, separately,
  `-D_DARWIN_C_SOURCE=1`.

Discard the earlier incomplete library run. Missing libresolv changed
a linker feature check. The two retained builds include final resolver
and Objective-C libraries. A complete installed runtime and verified
manifest, guest returning exec, cancellation/retry, child retirement and
unchanged sudo runtime qualification remain outstanding.

## 2026-12-14 · Full Darwin links for both PTY probes

Built the CMake `system` target at
[Darling `8bd9f549e1d72167641b2362a9d08ae3d894b8b9`](https://github.com/burdettadam/darling/commit/8bd9f549e1d72167641b2362a9d08ae3d894b8b9),
with XNU `393556713bdb4273f48859ae3a3d115b770201de` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Used the existing
ordinary returning-exec build profile on x86_64 Ubuntu 26.04, with
credential token activation off. Verified 69 top-level and three nested
Git revisions for this focused build.

Darling's ld64 and the recipe compiler wrapper linked `pty-header.c`
and XNU's `darling/tests/tty-status-channel.c` as macOS 10.15 Mach-O
executables against the new libSystem and its 35 re-exported libraries.
All three header-probe imports and all 28 status-channel imports had
a unique provider. This includes openpty, both wait backends, terminal
groups, socket operations, fork and waitpid. Neither link needed an
unresolved-symbol exception. Repeat links were byte-identical. Omitting
libsystem_c or libsystem_kernel from separate test roots caused the
expected link failures.

This supersedes the partial PTY probe link only. The build used a
temporary library tree and did not install or execute guest programs.
The unchanged sudo clients still have partial link evidence. Their full
build, guest returning exec, live cancellation/retry, retirement and
qualification remain open. **NOT_QUALIFIED**. Production sudo and
privilege activation remain disabled pending qualification and review.

## 2026-12-14 · Terminal handoff and local status messages

[Darling `5a1adf289241f1501f24e5fe17f11d8fd385d11c`](https://github.com/burdettadam/darling/commit/5a1adf289241f1501f24e5fe17f11d8fd385d11c)
pins [XNU `393556713bdb4273f48859ae3a3d115b770201de`](https://github.com/burdettadam/darling-xnu/commit/393556713bdb4273f48859ae3a3d115b770201de)
with Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Only a
standalone regression was added to XNU. No runtime or CI changes.

`darling/tests/tty-status-channel.c` creates a private PTY and a local
stream socket pair. It checks foreground handoff and restoration,
descriptor flags, empty and readable sockets, status transfer, EOF and
child reaping. Both select and pselect passed 20 times each on Linux
in ordinary and sanitized builds. The Darwin object compiled cleanly.
A partial link bound 14 imports and left 13 outside the test.

For unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`,
the two partial clients now include the terminal utility. Each bound
28 imports and left 32 outside the test. All 14 missing-provider checks
per backend failed on the expected symbol. Separately checked 29 BSD
dispatch table entries. The host replay of monitor callbacks with
Darling socket and terminal handlers passed 288 trials across both
backends and both builds, including 48 selected retry cases.

These checks used controlled configurations, a host syscall bridge and
modeled Server responses. Full linking, execution in the guest, returning
exec, live cancellation/retry and retirement remain open. Production
sudo and privilege activation stay disabled pending qualification and
review. **NOT_QUALIFIED**.

## 2026-12-14 · Partial Darwin link of sudo's event loop and monitor

Tested [Darling `55c7cb13177e1f5ac2682803d1b1d72a0853099d`](https://github.com/burdettadam/darling/commit/55c7cb13177e1f5ac2682803d1b1d72a0853099d),
XNU `a5f9fe2a20de4ba47c4db8305101bc732561cb62` and unchanged sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. No runtime changes.

With controlled configuration headers and the recipe compiler wrapper,
compiled upstream event, event_select, exec_monitor, dup3 and pipe2 for
both wait backends. Each Mach-O test client bound 13 selected imports
to partial kernel and libc libraries built from the pinned sources.
These include `_select$1050` or `_pselect$1050`, pipe, read, write,
signal masking and waitpid. The libc waitpid wrapper bound to
`___wait4` in the kernel library. Removing the wait backend, read,
sigprocmask, pipe, waitpid or wait4 provider in turn produced the
expected link error in all six tests per backend.

Separately checked 20 compiled BSD table relocations against their
handlers. The static platform objects supply memcpy and strcmp, and
the regular platform symbols match libc's aliases. The pinned libc
object supplies strcspn.

The diagnostic link permits a fixed list of unresolved symbols,
leaving 37 imports per client outside the check. The partial
libraries also have external dependencies. Dispatch was checked at the
object level. No product was installed or run. A full link against the
installed runtime, guest returning exec, cancellation/retry, retirement
and unchanged sudo qualification remain open. **NOT_QUALIFIED**.
Production sudo and privilege activation remain disabled pending review.

## 2026-12-14 · Darwin object checks for emulation and the loader

[Darling `872f68e3dababe056d9a2700333aa769a223c441`](https://github.com/burdettadam/darling/commit/872f68e3dababe056d9a2700333aa769a223c441)
pins [XNU `a5f9fe2a20de4ba47c4db8305101bc732561cb62`](https://github.com/burdettadam/darling-xnu/commit/a5f9fe2a20de4ba47c4db8305101bc732561cb62)
with Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

Clang's strict implicit declaration check caught missing prototypes for
`strcspn` in vchroot and `strcmp` and `memcpy` in VM sysctl. Added the
declarations beside existing emulation declarations. Path handling,
ownership and authorization logic are unchanged.

Cross-compiled 99 selected emulation sources twice per profile using
Clang 14, the pinned SDK headers, generated RPC and signal headers and
a local build configuration. Both passes produced the same 198 x86_64
Mach-O objects targeting macOS 11.0. Checked selected references for
select, counted memory, TTY metadata and returning exec. The loader
variant has no references from execve to the two returning exec helpers.
Existing qualifier warnings in connect and posix_spawn remain.

The Linux path suite passed 52 dirfd checks and compared 1,107 cases
in each of the ordinary and sanitized runs, retaining three documented
symlink-depth differences. Selected retry (18), returning contracts (10)
and startup transport (49) passed locally. A full target link, guest
returning exec, cancellation/retry, retirement and unchanged sudo
qualification remain open. **NOT_QUALIFIED**. Production sudo and
privilege activation remain disabled pending qualification and review.

## 2026-12-14 · Child status after a returning exec

Tested [Darling `dc9dfdd81287f2b9908288d8cc15c95950b4239e`](https://github.com/burdettadam/darling/commit/dc9dfdd81287f2b9908288d8cc15c95950b4239e),
XNU `9b6fa9c0f61cb59559b87ced733377e1d35f39d1` and Server
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. No runtime changes.

An offline Linux replay compiled the unchanged exec_monitor.c callbacks
and event loop from sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.
Darling handled descriptor waits, error-pipe reads, child wait status and
foreground group queries. Six cases passed 12 times each on select and
pselect in ordinary and ASan/UBSan builds, for 288 trials. The monitor
reported normal exit, signal termination and stop/resume, preserved
ENOENT and E2BIG, and reported the final exit after a successful retry.
Each trial consumed exactly one error value or EOF and reaped its child.

In 48 of those trials the selected caller fixture checked a real Linux
E2BIG return, cleanup and a same-PID replacement. A separate run of
`run-xnu-exec-transition.py --selected-retry --observe-retry` confirmed
the native return and fresh exec. Signal delivery used host libc. The
Server peer was modeled. This covers monitor callbacks only. The full
guest monitor, live cancellation/retry and retirement, linking and
unchanged sudo qualification remain open. Keep production sudo and
privilege activation disabled pending qualification and review.

## 2026-12-14 · Darwin descriptor masks in event waits

[Darling `a9284e11f8700a6c4ba6cb17bf25cba296b209a2`](https://github.com/burdettadam/darling/commit/a9284e11f8700a6c4ba6cb17bf25cba296b209a2)
pins [XNU `9b6fa9c0f61cb59559b87ced733377e1d35f39d1`](https://github.com/burdettadam/darling-xnu/commit/9b6fa9c0f61cb59559b87ced733377e1d35f39d1).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

Darwin defines fd_mask as 32 bits. The upstream select backend allocates
its sets in those units. On Linux x86_64, rounding the guest transfer to
a native word changed the next queued request. Sixteen of 64 pipe waits
lost readiness on the previous pin. The adapter now keeps native padding
private and reuses counted transfers for the additional staging.

Run `sh darling/tests/select-masks/run-host.sh` in XNU on Linux x86_64
with descriptor 1024 available. All 64 waits, interruption and short
input passed normally and under ASan/UBSan. The existing PTY hangup
test also passed in both modes. Counted memory (39), read dispatch (36),
selected retry (18), returning contracts (10) and startup transport (49)
passed locally.

The unchanged sudo event loop now has a Linux replay using Darwin's
public descriptor macros and 32-bit allocations. Both select and pselect
passed 393 checks each in ordinary and sanitized runs. The fixture uses
a controlled syscall bridge and host libc. Target linking, live guest
event handling, returning exec, cancellation/retry, retirement and full
qualification remain open. Production sudo and privilege activation
stay disabled pending qualification and review.

## 2026-12-14 · Darwin event backend

[Darling `874b8d1514793c04d3bc869a149d283df47c14d9`](https://github.com/burdettadam/darling/commit/874b8d1514793c04d3bc869a149d283df47c14d9)
pins [XNU `d94319c1f6269093e150ed0d594d0c19961d6eb2`](https://github.com/burdettadam/darling-xnu/commit/d94319c1f6269093e150ed0d594d0c19961d6eb2).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

Correction to the earlier object probe. Upstream sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` defaults to event_select.c
for Darwin. The recipe leaves this default in place. The earlier poll
probe covered an alternate build. Both branches of the pselect link
check cross-compiled with the pinned public headers and template
configurations. The objects import _pselect$1050 or _select$1050.
The optional devname lookup also compiled. Actual link results and
the generated target configuration remain open.

Strict compilation found that the shared syscall macro cast only the
condition of some optional pointer expressions. Grouping each full
argument fixes the conversion without changing cancellation policy.
The project normally suppresses this warning. GCC and Clang passed all
36 native dispatch checks. The unchanged upstream event loop and select
backend passed 377 checks per path in both ordinary and sanitized Linux
runs with pipes, PTYs, timers, repeated reads and closure. These used
host fd sets, Darling wait functions and a controlled syscall bridge.
Selected retry (18), returning contracts (10) and startup transport (49)
also passed.

Guest descriptor layout, live cancellation/retry, returning exec,
retirement and full unchanged sudo qualification still require the
target runtime. Keep production sudo and privilege activation disabled
pending qualification and review.

## 2026-12-14 · Foreground terminal handoff

[Darling `a085e753eb088254c1269dfd2c4715986219735e`](https://github.com/burdettadam/darling/commit/a085e753eb088254c1269dfd2c4715986219735e)
pins [XNU `952e7e70259dc51857732e7c3eb10c601f0dd56b`](https://github.com/burdettadam/darling-xnu/commit/952e7e70259dc51857732e7c3eb10c601f0dd56b).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

During a PTY handoff, tcgetpgrp followed the foreground job while both
process queries reported group zero. The public sysctl.h and proc_info.h
records distinguish the process group from the tty group. Both queries
now share the device and foreground group conversion. The full BSD
record also refreshes the terminal flags from the same stat sample.

Seven checks failed on the old pin. All 49 process checks now pass in
ordinary and ASan/UBSan builds, including detachment between reads.
An unprivileged Linux fixture checked the initial group, transfer to a
child and restoration in 24 ordinary and 24 sanitized trials across eight
PTYs. Both process queries agreed with the terminal ioctl and native
tcgetpgrp at all 144 observations. The previous unchanged sudo lookup
units still resolved the exact slave path. Selected retry (18), returning
contracts (10) and startup transport (49) passed.

The fixture uses real PTYs and a modeled Server peer. It exercises
terminal diagnostics and lookup only. Running the unchanged sudo monitor,
guest returning exec, cancellation/retry, retirement and qualification
remain outstanding. Keep production sudo and privilege activation
disabled pending qualification and review.

## 2026-12-14 · Controlling terminal identity

[Darling `1eac10887273093629675c75df22999c62f23c42`](https://github.com/burdettadam/darling/commit/1eac10887273093629675c75df22999c62f23c42)
pins [XNU `c0c989111fca9d0e0667e1f352cdd6f24607a534`](https://github.com/burdettadam/darling-xnu/commit/c0c989111fca9d0e0667e1f352cdd6f24607a534).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

A process query returned Linux tty_nr while stat returned a Darwin device
number. This prevented terminal lookup by device. KERN_PROC_PID now uses
the existing stat converter, including signed tty_nr values, and reports
NODEV for a detached process. KERN_PROC_TTY compares the guest device.
The seven new process-info checks failed on the previous pin. All 37
passed normally and with ASan/UBSan after the fix.

An offline Linux x86_64 fixture compiled upstream sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` src/ttyname.c and
lib/util/ttyname_dev.c unchanged. With the BSD process-query path and
generic device lookup, it reproduced the missing PTY name on the old pin.
After the fix it detected the detached session and resolved the exact
slave path in 24 ordinary and 24 sanitized trials across eight PTYs.
The test used real kernel process records and PTYs with a controlled
Server peer, a sysctl adapter and stat device conversion. It does not
prove guest libc or the target configure selection. Selected retry (18),
returning contracts (10) and startup transport (49) passed.

Live guest returning exec, cancellation/retry and retirement still need
the approved VM. Full CLI linking, unchanged sudo qualification and
maintainer review remain outstanding. Production sudo and privilege
activation stay disabled.

## 2026-12-14 · Admitted pipe inheritance in the host fixture

[Darling `a8f463f61ec32dfbe974319c93297767b56edf6c`](https://github.com/burdettadam/darling/commit/a8f463f61ec32dfbe974319c93297767b56edf6c)
pins [XNU `5d298872f36e838f8d46ab3bfd51bc015369129e`](https://github.com/burdettadam/darling-xnu/commit/5d298872f36e838f8d46ab3bfd51bc015369129e).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.
The change extends the existing host test and its documentation.

The owned-pipe test now duplicates a registered pipe in a private child,
marks the writer close-on-exec and restores the reader to standard input.
After Linux self-exec the reader must receive the queued byte and EOF.
An unrelated pipe must remain unadmitted. All 636 wrapper checks passed
across seven builds. Leaving a writer open in a negative control failed
the EOF assertion.

A separate Linux x86_64 replay used unchanged sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` preserve_fds.c and closefrom.c
with the Apple code paths and the prior local descriptor-list adapter.
All four selected builds preserved the intended pipe across self-exec
and rejected an unregistered pipe. The three public-read builds also
checked a restored regular-file alias before exec and its close-on-exec
retirement. These checks passed again with ASan/UBSan instrumentation.

The admission peer and regular-file leases are controlled. Actual Server
admission, guest inheritance, returning exec, cancellation/retry and
retirement still require VM evidence. Production sudo and privilege
activation remain disabled pending full qualification and review.

## 2026-12-13 · Ordinary descriptor inheritance

[Darling `a3451c5e41d98f030ef2df29c31d9efaa216447a`](https://github.com/burdettadam/darling/commit/a3451c5e41d98f030ef2df29c31d9efaa216447a)
pins [XNU `f3cdcfa8bba42f55992442cebff242625c26805e`](https://github.com/burdettadam/darling-xnu/commit/f3cdcfa8bba42f55992442cebff242625c26805e).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.
Only a standalone XNU regression was added. Production behavior is unchanged.

The new `darling/tests/proc-info-listfds.c` exercises the two-call
PROC_PIDLISTFDS interface with 65 pipe aliases, a vnode, a socket and
a closed slot. The host adaptation passed all seven open-wrapper builds
and rejected a list truncated to 64 entries.

On Linux x86_64, unchanged sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`
src/preserve_fds.c and lib/util/closefrom.c were compiled for their Apple
descriptor paths against the utility archive. The local adapter used the
pinned public descriptor layout, extracted XNU list helpers and actual
descriptor operations on the fixture's native route. Across seven builds
the preserved pipe delivered its byte after a real self-exec. The preserved
socket retained FD_CLOEXEC, and unpreserved file, pipe and socket aliases
were absent after replacement. The default replay passed ASan/UBSan.
The process-info suite passed all 30 controls normally and with non-PIE
sanitizers after the initial sanitizer startup failed.

Guest libproc, managed descriptor inheritance and unchanged sudo as a
whole remain unverified. The fixed VM still needs returning-exec,
cancellation/retry and retirement evidence. Production sudo and privilege
activation remain disabled pending qualification and maintainer review.

## 2026-12-13 · Native return observed in the selected caller

[Darling `73db55a2b5485d24e7205b28be76613ac9d3fc37`](https://github.com/burdettadam/darling/commit/73db55a2b5485d24e7205b28be76613ac9d3fc37)
keeps XNU `519cb3e89f51a6f256dd3dcaeea01d116e8af831` and
Server `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

```sh
python3 -I -B tests/mldr/run-xnu-exec-transition.py --selected-retry --observe-retry
```

The opt-in Linux x86_64 test joins the selected XNU caller and in-process
Server retirement methods to the existing native observer. On an owned
fixture child it requires the kernel execve entry and E2BIG exit on the
original generation, checked rollback and cancellation, a second exec
in the same process, fresh inherited state, observer detach and normal
exit. The default path is unchanged.

Three local repetitions and one ASan/UBSan run each observed 16 stops in
the return window. Independent negative controls rejected a reported
E2BIG without a syscall, omitted cancellation and a failed replacement.
The native observer suite (20), default caller (160), ordinary selected
retry (18), returning contracts (10) and startup transport (49) passed.

Bind, RPC, phase bindings and image selection remain controlled. No new
guest run exists. The fixed VM still needs a complete bounded receipt
covering actual returning exec, cancellation, retry and retirement.
Production sudo and privilege activation remain disabled pending full
unmodified sudo qualification and maintainer review.

## 2026-12-13 · PTY output modes and restore

[Darling `3b16de8a14794a1096521f4b98ff3a95ff0a632e`](https://github.com/burdettadam/darling/commit/3b16de8a14794a1096521f4b98ff3a95ff0a632e)
pins [XNU `519cb3e89f51a6f256dd3dcaeea01d116e8af831`](https://github.com/burdettadam/darling-xnu/commit/519cb3e89f51a6f256dd3dcaeea01d116e8af831).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

The old conversion lost OCRNL, ONOCR and ONLRET on read and write. Seven
of eight combinations failed the extended tty-ioctls test. Upstream sudo
uses these bits both to copy the user terminal to the PTY leader and to
check for intervening changes before restoring a terminal. The old helper
lost OCRNL during copy and allowed a later change to be overwritten.
XNU now translates all three bits in both directions.

On Linux x86_64 the adapted tty-ioctls test and unchanged sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` lib/util/term.c passed 25
repetitions and an ASan/UBSan run. The two-PTY copy exercised all 32
combinations with OPOST and ONLCR, window size, control bytes, destination
tab expansion and four byte-stream checks. Restore left each intervening
flag change intact and resumed once the settings matched. The selected
retry checks (18), returning contracts (10) and startup transport (49)
passed locally.

The harness uses public Darwin layouts, the XNU ioctl handler and local
adapters for terminal actions and speed accessors. It strips TCSASOFT.
Guest libc, PTY behavior, returning exec, cancellation/retry and full
unmodified sudo still need VM evidence. Production sudo and privilege
activation remain disabled pending qualification and review.

## 2026-12-13 · Terminal queue selection

[Darling `27af28d90c3818d1a1e298860fbbee63dfaf8985`](https://github.com/burdettadam/darling/commit/27af28d90c3818d1a1e298860fbbee63dfaf8985)
pins [XNU `1864440d1d647d6f90cabff9eacaf805e6d490f2`](https://github.com/burdettadam/darling-xnu/commit/1864440d1d647d6f90cabff9eacaf805e6d490f2).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

A zero `TIOCFLUSH` mask returned `EINVAL` and left input pending. It now
flushes both queues as documented in `tty(4)`. The helper builds with the
five previous warnings treated as errors. The PTY test checks packet
notifications and pending input for all four supported masks.

In an isolated Linux x86_64 adapter the full `tty-ioctls.c` test and 55
additional checks passed 25 times and under ASan/UBSan. The additional
checks cover unsupported-mask refusal and the separate drain and flush
requests from unchanged sudo `lib/util/term.c` at
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. Terminal readback (1,032),
selected retry (18), returning contracts (10) and startup transport (49)
also passed.

**NOT_QUALIFIED**. The guest PTY path, actual return, cancellation, retry,
cleanup and full unmodified sudo validation remain open. Production sudo
and privilege activation stay disabled pending qualification and review.

## 2026-12-13 · Noncanonical terminal read settings

[Darling `2759045613b8b169b7be2fd330a8586aa04b2ff6`](https://github.com/burdettadam/darling/commit/2759045613b8b169b7be2fd330a8586aa04b2ff6)
pins [XNU `e4870ffa97a62ed11be0e8379854ec274325d9f6`](https://github.com/burdettadam/darling-xnu/commit/e4870ffa97a62ed11be0e8379854ec274325d9f6).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

The terminal conversion mapped numeric `VMIN` and `VTIME` through the
disabled-character conversion. A zero timeout read back as 255, causing
the raw-mode check in unchanged sudo to reject a raw PTY. Both fields now
retain all byte values. Disabled special characters keep their conversion.

An isolated Linux x86_64 PTY replay used unchanged `lib/util/term.c` from
sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`, the public Darwin
termios layout and adapters to the XNU ioctl handler. Nine checks failed
on the prior helper. All 1,032 passed in ordinary and ASan/UBSan runs,
including raw-mode detection, cbreak and restoration. The six new
`tty-ioctls.c` cases were exercised through the adapter. Selected retry
(18), returning contracts (10) and startup transport (49) passed.

**NOT_QUALIFIED**. The actual guest terminal path, return, cancellation,
retry, cleanup and full unchanged sudo validation remain open. Production
sudo and privilege activation stay disabled pending qualification and review.

## 2026-12-13 · Selected retry and native build checks

[Darling `dec1e24580979dac50461c97fcc64f66f7574aa8`](https://github.com/burdettadam/darling/commit/dec1e24580979dac50461c97fcc64f66f7574aa8)
follows `082de1dbf9dc706bc49e4f7f2ba5f49670ec07c4`. XNU remains
`8996919d5ee4b1a907375812a28afd0318277d04` and Server remains
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

The local `exec` profile now runs [selected retry](../../tests/mldr/xnu-exec-transition.md#selected-ordinary-retry)
separately from the default caller. Its input inventory covers the two
additional XNU sources. Both entries passed through the local runner
(18 and 167 checks respectively) normally and with ASan/UBSan. The
acceptance suite passed 76 tests.

A minimal Linux CMake parent configured the pinned Server in Release mode
with `DSERVER_HOST_TESTS_IN_ALL=OFF`. Both requested targets compiled
explicitly and passed the returning workflow's exact CTest filters for
`darlingserver_message_recv_reuse` and `darlingserver_message_send_stall`.
This covered the Server subdirectory only.

An isolated x86_64 test built the utility library from unchanged sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. Its event loop dispatched
a timer and two self-signals, then closed both pipe ends. Seven profiles
passed 660 checks including 632 existing wrapper checks. The test selected
the poll and pipe2 fallback paths and adapted their I/O to XNU. Signal
delivery and timing came from Linux.

**NOT_QUALIFIED**. The full guest build, return, cancellation, retry,
cleanup and end-to-end unchanged sudo evidence remain outstanding.
Production sudo and privilege activation stay disabled pending review.

## 2026-12-13 · Pipe allocation and guest register handoff

[Darling `135f297fa6d32ebab014d43cc378622399a74e42`](https://github.com/burdettadam/darling/commit/135f297fa6d32ebab014d43cc378622399a74e42)
pins [XNU `8996919d5ee4b1a907375812a28afd0318277d04`](https://github.com/burdettadam/darling-xnu/commit/8996919d5ee4b1a907375812a28afd0318277d04).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

The previous wrapper exposed closed descriptor numbers on a guest limit
refusal. A stack-protected x86_64 build also lost the writer register.
The fix checks both ends before counted delivery and separates the register
handoff from allocation. Failed delivery retires both ends. A short copy
can still write a prefix. Successful delivery requires the existing
same-process counted memory helper.

Local Linux x86_64 checks passed across seven profiles (632 ordinary and
632 ASan/UBSan), counted memory (39), selected retry (18), startup transport
(49) and returning contracts (10). A separate 744-check run includes the
632 wrapper checks. It compiled unchanged `lib/util/pipe2.c` from sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` with its fallback selected,
Darwin constants and host adapters. The previous default wrapper failed
the caller's limit test. All updated profiles passed refusal, retry, flag,
poll, read, write, hangup and close controls.

**NOT_QUALIFIED**. The host checks cover x86_64 only. The guest stub, live
return, cancellation, retry and cleanup still require validation. Production sudo
and privilege activation stay disabled pending full qualification and review.

## 2026-12-13 · Native asynchronous file status

[Darling `ddccfa1a5a58b20ce69416108bb72095fda2a886`](https://github.com/burdettadam/darling/commit/ddccfa1a5a58b20ce69416108bb72095fda2a886)
pins [XNU `ae140185d4114966f51d87dda7b6297b87d5dc90`](https://github.com/burdettadam/darling-xnu/commit/ae140185d4114966f51d87dda7b6297b87d5dc90).
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

Native `F_GETFL` omitted `O_ASYNC` and `F_SETFL` discarded it when a caller
changed `O_NONBLOCK`. The correction preserves status across aliases.
Managed files and directories still refuse the unsupported flag. The pipe
controls set no signal recipient and make no claim about signal delivery.

Three native checks failed before the fix. Across seven wrapper profiles,
569 checks passed in each of the ordinary and ASan/UBSan runs. The selected retry (18), default caller (167) and
returning contract (10) controls also passed with this pin.

A separate Linux fixture compiled unchanged `lib/util/dup3.c` from sudo
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` with the fallback selected,
Darwin flag constants and adapters to the XNU wrappers. All four combinations
of nonblocking and close-on-exec failed on the previous default profile
and passed across all seven updated profiles.

**NOT_QUALIFIED**. This exercises a single upstream utility on the host.
The actual guest return, cancellation, retry, cleanup and full unchanged
sudo qualification remain outstanding. Production sudo and privilege
activation stay disabled pending review.

## 2026-12-13 · Measuring a refused namespace receipt

[`53e1c292a921fb0c5b471df0f818edb503c1edf8`](https://github.com/burdettadam/darling/commit/53e1c292a921fb0c5b471df0f818edb503c1edf8)
follows `0f65381c4a8f5afac4e31f915422e4afc75e548e`. Server and XNU pins are unchanged.

If the aggregate still exceeds 256,000 bytes after regrouping, the child
reports its total and the standalone canonical sizes of startup, source FD,
Server startup and initial Mach-O. Missing sizes are null. A fixed set of
status and cleanup fields accompanies the sizes. The parent still rejects
the failure frame even if the child exits successfully.

Local Linux checks passed across startup (66), Server recovery (33), selected
VM contracts (8), initial Mach-O (97) and the five returning profile groups
(31, overlapping). A separate synthetic overflow crossed a real child pipe
with a 339-byte error and no payload text. No transport limit changed.

**NOT_QUALIFIED**. The previous guest result cannot be reconstructed from
the old failure. A new fixed-VM run must demonstrate the actual guest return,
cancellation, retry and cleanup. Unmodified sudo still needs end-to-end
qualification and review. Production sudo and privilege activation stay disabled.

## 2026-12-13 · Server cancellation during selected caller retry

[`b6b12b9249c65279f51c67a486f9e936be3c573f`](https://github.com/burdettadam/darling/commit/b6b12b9249c65279f51c67a486f9e936be3c573f)
follows `782ed438113d8745f2676f75751375aee233ec25` on the diagnostics branch.
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9` and XNU remains
`dc413950e4cabb4b059b0405bc37a1a1995244b7`. Only tests and documentation changed.

The [selected retry control](../../tests/mldr/xnu-exec-transition.md#selected-ordinary-retry)
now calls the pinned Server's actual `noteExecFailed` and `cancelExecCheckout`
methods. Listener-first retirement after refused Bind allowed an idempotent
cancel. After Linux returned `E2BIG`, explicit cancellation closed the Server's
image and environment references outside the observed locks. The delayed
first-attempt callback left the pending retry intact.

Selected (18) and default (167) caller checks passed in both ordinary and
non-PIE ASan/UBSan runs. Three temporary negative controls caught skipped
retirement by either method and delivery of the wrong delayed attempt ID.
Server attempt (289), transport (463) and constructor (61) checks passed.

**NOT_QUALIFIED**. Pending state, scheduling and RPC delivery were modeled
in process. The fixed VM still needs to show the actual acknowledgement,
guest return and retry, complete receipt and cleanup. End-to-end unchanged
sudo evidence and review remain open. Production sudo and restricted startup
stay disabled.

## 2026-12-13 · Selected exec retry and sealed guest environment

[`dd79f0c16c6a9c59a273234d1b07230461190716`](https://github.com/burdettadam/darling/commit/dd79f0c16c6a9c59a273234d1b07230461190716)
follows `b9286f998cecb16ae62ce0bd00981ecfd1c11162` on the diagnostics branch.
XNU remains `dc413950e4cabb4b059b0405bc37a1a1995244b7` and Server remains
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`. Only host tests and documentation changed.

The [selected retry profile](../../tests/mldr/xnu-exec-transition.md#selected-ordinary-retry)
runs the extracted XNU caller with its actual environment capture and memory
helpers. It distinguishes an early environment-size refusal from a kernel
`E2BIG` after modeled Bind. A Bind refusal and the kernel return both closed
the environment descriptor and sent cancellation after cleanup. The same PID
executed the short retry with a fresh sealed guest value outside the native
environment. A temporary omitted-close control failed as expected.

All 15 checks passed in each of three regular and three non-PIE ASan/UBSan
runs. The default caller (167) and loader (209) passed in both modes.
The separate generated startup transport passed 49 checks.

**NOT_QUALIFIED**. Filesystem selection and Server responses were modeled.
The fixed VM must establish the guest return, actual cancellation and retry,
receipt size and cleanup. Unchanged sudo needs end-to-end evidence and review.
Production sudo and restricted startup remain disabled.

## 2026-12-13 · Native synchronized file opens

Darling `c4d41ff0094b09c6d3aedf337383f0c2760628d2` updates the XNU pin on
the diagnostics branch. Server stays at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.
The two commits are on `burdettadam/darling-xnu` branch `work/ordinary-dirfd-20261213`.

- [`a480ed0fd9007732f0dc5649c31ada32c326d66f`](https://github.com/burdettadam/darling-xnu/commit/a480ed0fd9007732f0dc5649c31ada32c326d66f)
  preserves `O_SYNC` and `O_DSYNC` through native open and `F_GETFL`.
  Linux includes the data-only bit in full synchronization. Requests for
  both therefore report full synchronization. Managed regular-file opens
  continue to reject both options before acquiring a lease.
- [`dc413950e4cabb4b059b0405bc37a1a1995244b7`](https://github.com/burdettadam/darling-xnu/commit/dc413950e4cabb4b059b0405bc37a1a1995244b7)
  is the new pin. It enables the same Darwin errno declarations for the
  cwd/stat test as the other recorded-stat controls.

Six native checks failed before the conversion fix. All 536 wrapper checks
passed in ordinary and non-PIE ASan/UBSan builds across seven configurations.
The tests used owned Linux memory files and checked the kernel flags, aliases
and changes to shared mutable flags. They do not establish storage durability.
The related pathname (110), held statfs (6), exec preparation (19), directory
descriptor (70) and cwd/stat probe (66) checks passed.

**NOT_QUALIFIED**. No guest or sudo execution occurred. The fixed VM still
needs to establish the actual receipt size, returning exec, cancellation,
fresh retry and cleanup. Production sudo and restricted startup stay disabled
pending end-to-end unchanged sudo evidence and review.

## 2026-12-13 · Returning-exec receipt size under delayed retirement

[`6c85896b4be3324a7e58537b929b38abc6674fd1`](https://github.com/burdettadam/darling/commit/6c85896b4be3324a7e58537b929b38abc6674fd1)
follows `1781d6b905fecbdd859df20ccf84e99d5460f5b6` on the diagnostics branch.
Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9` and XNU remains
`de7db76c9817088cacd5787ac19515fd405365b5`.

Repeated lock observations can push the grouped command lists past the raw
detail table limit. The fixture now groups a subset when necessary, including
at the startup boundary before namespace assembly. It compares the expanded
canonical bytes before using the alternative encoding. The 163,840-byte
startup and table limits, 4,096 entries and 256,000-byte namespace cap remain
unchanged. Unrepresentable results still fail.

- With ten modeled observations per case, the former full table required
  179,315 bytes. The new table used 157,661 bytes. A modeled namespace with a
  48 KiB returning result shrank from 261,734 to 218,137 bytes.
- With 25 delayed observations followed by release, the modeled startup
  receipt shrank from 199,861 to 159,372 bytes. This measures startup alone.
- Linux checks passed for startup (65), namespace failure handling (3),
  returning exec (10) and selected VM contracts (8). Two additional pipe
  round trips preserved the failed outcomes and exact expanded content.

These models do not establish what happened inside the failed guest run
[49185866843](https://github.com/burdettadam/darling/actions/runs/49185866843).
The fixed VM still needs to report the actual size, returning exec, cancellation,
fresh retry and cleanup. **NOT_QUALIFIED**. Production sudo and restricted
startup remain disabled pending end-to-end unchanged sudo evidence and review.

## 2026-12-13 · Deferred returning BindSent on Linux

[`2a168109a3096a7176df03569e6d449ff4944c46`](https://github.com/burdettadam/darling/commit/2a168109a3096a7176df03569e6d449ff4944c46)
adds a host regression test after `65e9654580244b3ff13a6a77051fe0cb0a6703f9`.
Server stays at `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9` and XNU at
`de7db76c9817088cacd5787ac19515fd405365b5`. No runtime code changed.

From the Darling root with the pinned Server checkout, run

```sh
sh tools/upstream-sudo/initial-macho/test-native-returning-send.sh
```

The test extracts the fixture's send wrapper, route validation, snapshot
and dispatch functions. It uses generated RPC layouts and a Linux Unix-domain
datagram socket. A failed send and an accepted prefix that excludes Bind
produce no notification. A complete Bind arrives byte for byte and triggers
one callback on polling. A rejected callback, expired owner, duplicate reply,
invalid envelope and missing gate each leave a terminal failure.

All six cases passed in regular and non-PIE ASan/UBSan builds. Temporary
controls caught a missing wrapper and a liveness read during send. Server
attempt (289), transport (463) and constructor (61) checks also passed.

The test starts with a selected route and controlled owners. It cannot verify
request selection, actual Server lock scheduling or guest behavior.
**NOT_QUALIFIED**. Production sudo and restricted startup remain disabled.
The fixed VM still needs to establish returning exec, cancellation, retry,
receipt size and cleanup. Unmodified sudo needs end-to-end evidence and review.

## 2026-12-13 · Descriptor path and record-lock compatibility

Root `73b75dc0f4cea304d7389916446d855a613e43d1` advances only XNU on the
diagnostics branch. Server remains `166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.
The XNU commits are on `work/ordinary-dirfd-20261213`.

- [`92a63a63ef7fb23571d83df38b218779ff70b025`](https://github.com/burdettadam/darling-xnu/commit/92a63a63ef7fb23571d83df38b218779ff70b025)
  routes Darwin `F_GETPATH_NOFIRMLINK` through the existing path operation.
  Neither current filesystem model has a separate firmlink layer. Managed
  regular files and pipes still have no native path fallback.
- [`de7db76c9817088cacd5787ac19515fd405365b5`](https://github.com/burdettadam/darling-xnu/commit/de7db76c9817088cacd5787ac19515fd405365b5)
  is the new pin. It removes the wrapper fixture's integer conversion
  warning exception. Native `F_GETLK` reports conflict details or changes
  only the lock type when unblocked. Setters leave the input record alone.

All 449 wrapper checks passed in ordinary and non-PIE ASan/UBSan builds.
Another 3,114 checks passed for directory descriptors (70), path queries (75),
cwd (34), directory-relative paths (52) and attribute metadata (2,883).
Native lock comparisons used a real child. Path callbacks in the wrapper
fixture were controlled. No guest or sudo execution occurred.

**NOT_QUALIFIED**. Production sudo and restricted startup remain disabled.
Outstanding work includes guest returning exec, cancellation and fresh retry,
namespace receipt size, cleanup and end-to-end unchanged sudo review.

## 2026-12-13 · Kernel return through the XNU caller

[`2441b14adabc13caf12abbb615bb85069932a30c`](https://github.com/burdettadam/darling/commit/2441b14adabc13caf12abbb615bb85069932a30c)
follows `290ab02beadaa517dda9a34c6647b12c3d119bf8` on the diagnostics branch.
XNU remains at `7dd19df74fd0fad9a5a7c369fd69edfef4f705ba` and Server at
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

The [host caller test](../../tests/mldr/xnu-exec-transition.md) now passes
the extracted caller's actual argument and environment vectors to Linux
for an oversized invocation and a short retry. After `E2BIG`, the caller
closed its descriptors and sent the expected cancellation to the modeled
peer. The test binary executed again with the same PID, fresh arguments,
the second modeled attempt and the original read-only image descriptor
object. The guest loader and real Server were outside this test.

The caller passed 167 checks per run, three ordinary and three with
ASan/UBSan. The loader passed 209 checks in each mode. Local sanitizer
runs used non-PIE test binaries after intermittent default sanitizer
startup failures also affected an empty program. Recipe manifest (7)
and acceptance ledger (76) fixture tests passed. The recipe still pins
sudo `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`.

**NOT_QUALIFIED**. Production sudo and restricted startup remain disabled.
No new sudo build or guest run occurred. The fixed VM must still establish
the guest return, Server cancellation, fresh retry, receipt size and cleanup.
End-to-end unmodified sudo qualification and maintainer review remain open.

## 2026-12-13 · Returning-exec controller and marker diagnostics

On `work/ordinary-namespace-diagnostics-20261213`, following
`ac4fd9fbbcc1dec720e01260acc51e411a2a6428`, both pins in the managed paths entry remain unchanged.

- `80c1541417e4d3db2c26cf050ddaf450db09efa5` exercises the returning controller with
  the existing ordinary ELF child on Linux x86-64. The child returned
  `E2BIG` on generation 2 and executed again on generation 3. The return
  receipt was unchanged after detach. A different real errno or a missing
  modeled cancellation reply prevented retry. Guest markers and Server
  stages are modeled. No guest cancellation is established by this test.
- `37c485d452f4550a3df3f583ea4ffe0f7673a35a` identifies a guest marker arriving
  in place of a Bind, BindSent or Cancel record. A premature RETURN previously
  surfaced as a generic JSON error. The error now names the marker and
  missing stage using fixed labels. No record is accepted on that path.

All 245 local tests passed across returning controls (10), native observer (20),
startup (62), initial Mach-O (97), selected VM contracts (5), Server fixture (48)
and namespace failure pipes (3). Five extra runs of the combined control passed.
No workflow or guest run was requested. The fixed VM still needs evidence of
the actual returning exec, cancellation, fresh retry, receipt size and cleanup.
Production sudo and restricted startup remain disabled. Unmodified upstream
sudo remains **NOT_QUALIFIED** pending end-to-end evidence and review.

## 2026-12-13 · Managed relative paths

Root `1894571214f18c8bce8e28bfc0884a62c76a2dd1` advances only the XNU pin
from `cbe353c67b2b6bb9f2829d68db0a7984a917bc3f` to
[`7dd19df74fd0fad9a5a7c369fd69edfef4f705ba`](https://github.com/burdettadam/darling-xnu/commit/7dd19df74fd0fad9a5a7c369fd69edfef4f705ba)
on `work/ordinary-dirfd-20261213`. Server remains at
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

Host controls reproduced two errors. Relative managed `openat` and both
`fstatat` layouts treated Linux's `-100` as Darwin's current directory.
Plain `open` could also pass a native thread descriptor to a managed lookup.
The wrappers now share the path-query rule for Darwin `AT_FDCWD` (`-2`).
Absolute paths still ignore the descriptor. The `fsctl` metadata check
translates its implicit cwd marker and retains explicit descriptor checks.

All 589 counted Linux x86-64 host checks passed with the pinned Server.
These covered open wrappers (418 across seven variants), path queries (75),
working directories (34) and recorded stat (62). Both native stat controls,
two include-order checks and six fortified compilation checks also passed.
Existing compiler warnings remain in unchanged fcntl and vchroot sources.

**NOT_QUALIFIED**. Production sudo and restricted startup remain disabled.
The fixed VM still needs the returning-exec run with both current gitlinks,
the actual namespace receipt size and complete cleanup evidence. Track
cancellation and retry separately. No guest or unmodified sudo ran here.

## 2026-12-13 · Guest fixture cleanup

Commit `4b57234e8c2a79cf2041eadbeb2f9d11b64259ec` follows
`110189c09f52e4975b1d3140c9f5f263296f91bf` on the same diagnostics branch.
An injected receive failure followed by a close error previously lost the case
result. The Server and initial Mach-O fixtures now keep the case error and first
teardown error separately. They attempt independent closes, skip tree removal
after resource retirement fails, and reject incomplete cleanup. This local fault
model is separate from the observed guest receipt overflow below.

All 101 focused Linux checks passed. These covered the Server fixture (48),
returning-exec model (8), selected initial Mach-O controls (8), startup cleanup (8),
native observer (19), failure pipe (3) and selected VM contracts (7).
No guest ran in this cycle. Both gitlinks below remain unchanged. The next
validation is the single returning profile in the fixed VM. Production sudo
remains disabled and unmodified upstream sudo remains **NOT_QUALIFIED**.

## 2026-12-13 · Returning-exec receipt transport

[Guest run 49185866843](https://github.com/burdettadam/darling/actions/runs/49185866843)
**failed** at root `6e2b62858eb4b04ac99ab06dc4a105a67b83a1e0` with Server
`c5d9d6ae7bf27841139fe92b677a23d32d63535f`. The run used the same tree as
`ff8a3f9d63ed5efbccd0fccf97ead78c5a4426cb`. Both message tests passed.
The supervisor reported that the authority namespace receipt exceeded 256,000 bytes.
The failed run did not retain the full receipt or its exact size. The guest outcome
inside that receipt remains unknown.

Fixture commit `e6969ca50f872ac01189fe9f90bf5e234d734477` on
`work/ordinary-namespace-diagnostics-20261213` builds on
`af6eb2f325081525189d5af422ad36990e9a10b5`. It retains the newer Server pin
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9` and XNU
`cbe353c67b2b6bb9f2829d68db0a7984a917bc3f`.
Only on aggregate overflow, the fixture tries storing complete startup command
lists together in the existing bounded detail table. The decoded startup evidence
must match the original canonical bytes. Excess size still fails the run.

Local Linux container checks passed with Python 3.11.2 and no elevated privileges.

| Focused check | Passed |
| --- | ---: |
| Native exec observer | 19/19 |
| Namespace failure pipe | 3/3 |
| Modeled returning exec | 7/7 |
| Startup contract including the new receipt controls | 62/62 |
| Selected VM contract tests without guest execution | 7/7 |

Next, check only the returning profile in the fixed Linux 7.3 VM. Record the actual
namespace size, case outcomes, cleanup and cancellation/retry evidence before
claiming guest success. The newer Server pin still needs a composed run.
**Production sudo and restricted startup remain disabled.** Unmodified upstream
sudo remains **NOT_QUALIFIED** pending end-to-end evidence and review.

## Earlier checkpoints

**Independent credential admission hardening is published on the Server fork and ready for the next composed build.**
[Server 166ddd6](https://github.com/burdettadam/darlingserver/commit/166ddd6fc84e18695e9f8e2aa28d2a1429a260c9)
rejects reserved six-ID baselines and a trusted set-ID policy without set-ID metadata.
The separate [short source-built header run 49186239364](https://github.com/burdettadam/darlingserver/actions/runs/49186239364)
passed **41 controls**. This does **not** authorize restricted startup; its status remains
`-EOPNOTSUPP`. It was not part of the failed
[diagnostic guest run 49185866843](https://github.com/burdettadam/darling/actions/runs/49185866843),
which is independently pinned to earlier Server `c5d9d6a`.
See [metadata prerequisite](EXEC-ADMISSION-METADATA-2026-12-13.md).

**The isolated-namespace failure transport now preserves bounded child exceptions and exit status.** The short hosted [run 49178330695](https://github.com/burdettadam/darling/actions/runs/49178330695) passed 19 native exec observer controls and three new real-pipe failure controls against root [5901b5b](https://github.com/burdettadam/darling/commit/5901b5b28c2005936f71d9e9006dae15e2f7ce56).

The immediately preceding [guest run 49170728349](https://github.com/burdettadam/darling/actions/runs/49170728349) at root `43a8fcda` / Server `c5d9d6a` passed source checkout, targeted host controls, the production build, and both message-queue CTests, but **failed inside the VM**. It emitted `ValueError: ordinary actor closed its protocol early` before a completed namespace/initial-Mach-O result was retained. The prior exception-swallowing boundary did not supply the child failure or exit status. No completed returning-exec, cancellation or retry witness can be inferred.

The new code provides a bounded, explicitly failed child diagnostic and preserves a nonzero or signaled exit code if no record arrives. It **does not correct or qualify the underlying guest failure**. See [namespace failure record](NAMESPACE-PROTOCOL-DIAGNOSTICS-2026-12-13.md). Production privileged activation and restricted startup remain **OFF**. Unchanged upstream sudo remains **NOT_QUALIFIED**; the historical 9 passed / 10 failed / 5 not run ledger is unchanged.

## Previous checkpoint (reply observation and build selection)


**The returning fixture's reply observation now runs outside sender locks.**
The diagnostic run recovered the first observer exception and complete failed
result. Source review identified a recursive Thread-lock acquisition consistent
with that failure; the correction is published and awaits a repaired guest run.

Production activation and restricted startup remain **OFF**. Unchanged upstream
sudo remains **NOT_QUALIFIED**. The historical candidate-18 ledger remains
**9 passed / 10 failed / 5 not run** and was not rerun or rescored.

## Published changes

- [Root f30ce2c](https://github.com/burdettadam/darling/commit/f30ce2c5a1c0b888b53dbd78145920d5079539d2)
  moves authenticated Bind observation to the forwarding reply entry before the
  Thread lock. Native send acceptance queues a one-shot notification delivered
  by the existing fixture loop, with fresh liveness checks outside sender locks.
  Exact link and recovery evidence binds the additional wrapper, and short
  metadata controls now run before the returning profile's production build.
- [Root db0ea91](https://github.com/burdettadam/darling/commit/db0ea91e2dd9aa32f6aa382d43568afec34bed4d)
  with [Server c5d9d6a](https://github.com/burdettadam/darlingserver/commit/c5d9d6ae7bf27841139fe92b677a23d32d63535f)
  excludes unselected host tests from that profile's default build and explicitly
  builds both required native message tests with the complete production graph.
  Default builds and other profiles retain their previous behavior. No speedup
  has been measured.

These changes are on the user's forks: root `work/sudo-managed-exec` and Server
`work/sudo-standard-repair-server-20261212`. XNU remains
`cbe353c67b2b6bb9f2829d68db0a7984a917bc3f`. Follow-ups use `[skip ci]`.

The earlier owned standard-descriptor preparation remains implemented. Ordinary
Admit selects `PreserveExisting`; `RepairClosed` remains unselected. All twelve
inventoried typed Process consumers use retained submission.

## Latest actual runtime

[Run 49116889495](https://github.com/burdettadam/darling/actions/runs/49116889495),
at **8e47a3f / c33fc3d**, passed production compilation in 708.245 seconds,
both production message-queue CTests, seven modeled returning controls and five
native return-observer controls. Signed, unsigned, tampered and ordinary
replacement cases completed; the signing refusals are expected.

The returning case **failed**. The complete 34,405-byte result is retained and
correctly rejected by the existing validator. Its first observer exception is
code 13, with A Checkout/Bind/Cancel requests and sent replies recorded but no
accepted stage sequence or retry. The guest RETURN text is retained; the separate
native error-return observer remained idle, so no independent E2BIG witness is
claimed. The earlier truncated-result and compilation failures are preserved.

## Short validation

Both changed C++ translation units passed actual-header syntax checks in about
3.46 and 3.70 seconds, with 106 stable inputs. Eleven authored-ELF link methods
and four offline recovery methods passed. The final bounded route projection
passed focused rechecks; source reviews found no blocking issue. These checks
establish syntax, link metadata and recovery rules, not actual observer execution.

The private full-result extractor also passed five modeled scenarios, including
rejection of altered hashes and failed runtime status. The faster-build recipe
passed a 0.305-second modeled command/failure-order control. Neither supplies new
guest qualification.

## Next bounded milestone

Obtain the native behavioral regression result and complete guest
return/cancel/retry witness on the repaired source. No second guest run or broad
matrix was launched in this cycle. Keep the original assertions and failed
receipts. Native descriptor installation, exact observer retirement, unequal-ID
saved-ID publication, privileged recovery and full unchanged sudo acceptance
remain separate requirements.

Read the [reply-boundary record](RETURNING-REPLY-BOUNDARY-2026-12-13.md),
[build-selection record](RETURNING-BUILD-SELECTION-2026-12-13.md), and earlier
[descriptor preparation record](STANDARD-DESCRIPTOR-REPAIR-2026-12-12.md).

Provenance: AI-assisted development using existing project source and public interfaces.
