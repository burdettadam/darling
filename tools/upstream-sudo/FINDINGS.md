# Upstream sudo integration experiment

This branch qualifies an unchanged upstream sudo release against a pinned Darling
runtime. It is separate from `fix/sudo-identity-setup-failures` and is not a
replacement for Darling's installed sudo. The branch-specific workflow replaces
the stock full-build workflow only on this experiment branch; do not include that
workflow replacement in a production fix PR.

## Inputs

| Input | Pinned revision |
|---|---|
| Upstream sudo v1.9.17p2 | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Darling SDK and runtime source | `bfd3cae463fd45a4cfd1b164d438e68b73e35ab6` |
| Darling binary artifact | `darlinghq/darling`, run `45704448943`, artifact `15065757973` |
| Artifact SHA256 | `310f92fe7e942265475680123dc8ab890ccace6acfabd30844ed10a9071c9c35` |
| Darling libutil before the header fix | `e3782a467c248c8d181aba1200ee0642abb65baf` |

The SDK bootstrap checks out the exact submodule revisions recorded by Darling.
No Apple SDK download or restricted Apple implementation is used. Upstream sudo
is built without source changes, with PAM, required authentication and TLS enabled.
Its installation is staged under `/opt/sudo-upstream` inside the guest.

## Reproduced build failures

### TLS headers and default libraries disagree

Darling's SDK `openssl` headers come from LibreSSL 3.3.6, while the installed
unversioned `libssl.dylib` and `libcrypto.dylib` aliases select OpenSSL 0.9.8.
The original build failed to link `SSL_CTX_set_min_proto_version` in
`sudo_logsrvd`. The function already exists in the installed modern library.

`prepare-libressl-prefix.sh` selects the existing `libssl.48.dylib` and
`libcrypto.46.dylib` with matching headers. The build passes that directory through
sudo's documented `--enable-openssl=DIR` configure option. This is explicit
dependency selection; it does not change runtime aliases or replace TLS APIs.

### The available libutil header omits existing PTY declarations

sudo detects `<libutil.h>` and includes it in preference to `<util.h>`, then its
PTY source fails to compile because `openpty` is undeclared. Darling already
provides the implementation and the declarations in `<util.h>`.

`libutil-pty.patch` adds one include to the existing libutil header. It reuses the
declarations instead of copying prototypes or modifying sudo. `pty-header.c`
reproduces the compile failure with the baseline header and links successfully
after applying the patch. The complete sudo build, staged install and signing
also succeeded locally after this change. This patch is carried here for the
experiment; a component PR should contain the small header fix and its focused
regression coverage rather than this entire experiment. The one-line component
change is published as [libutil commit 1f2161f](https://github.com/burdettadam/darling-libutil/commit/1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955).

## Runtime qualification

The local workspace denies Unix-domain socket creation with `EPERM`, including
in a standalone host program. Darling's server therefore cannot start here. This
is a host prerequisite failure, not a guest API finding.

The workflow uses a standard `ubuntu-26.04` runner in the public fork and retains
the `ci-approval` environment. It reuses the package installation route proven by
[fork run 46125803711](https://github.com/burdettadam/darling/actions/runs/46125803711).
It creates no cloud resources, caches or uploaded CI artifacts. Results are kept
in job logs and summaries.

`run-guest.sh` first verifies a fresh guest starts. It then records separately:

- Normal upstream sudo startup, including the effective-root check.
- Startup through Darling's existing fake sudo bootstrap.
- Guest-visible ownership and mode before and after that bootstrap.
- `visudo -c`, policy listing and command execution.
- Standalone real/effective credential and stable file-ownership contracts.

A bootstrap success does not prove that normal setuid execution or authentication
works. Nonzero results stay nonzero; the workflow collects independent failures
and fails overall. The generated sudoers policy, mode 0440, expected root
ownership, and upstream security checks are retained. No permissive PAM service
is injected. Guest startup and shutdown are bounded, and surviving runtime
processes are reported.

### File ownership regression and rejected candidate

**The native-owner stat candidate is not suitable for merging.** The complete
[before/after run](https://github.com/burdettadam/darling/actions/runs/46611806618/job/142518672803)
built and installed both cores, and both passed all 89 CTests. The baseline
started and completed the ownership matrix, reproducing 60 incorrect stat
ownership fields while `getattrlist` succeeded. The patched fresh prefix failed
to reach shellspawn. Its 168-check ownership matrix never ran. The production
substitution was withdrawn in [XNU commit 378f4a3](https://github.com/burdettadam/darling-xnu/commit/378f4a3c5da1476fe347eafc68a52e65725b1317); the pinned failed candidate and its regression
are retained for reproducible investigation.

The [final diagnostic run](https://github.com/burdettadam/darling/actions/runs/46615492111/job/142531372675)
confirmed the cause with identical logging-only instrumentation in both phases:

| Check | Baseline | Native-owner candidate |
|---|---|---|
| Full core build and normal installation | Passed | Passed |
| Installed kernel and dyld match build outputs | Passed | Passed |
| Registered CTests | 89/89 passed | 89/89 passed |
| Fresh guest startup | Passed | Failed |
| Ownership matrix | 168 checks; 60 expected stat-field mismatches | Not reached |
| Shutdown and surviving-process check | Passed | Passed |

In both phases the installed lower LaunchDaemons directories were owned by
`0:0`, while their writable prefix upper directories were owned by `1001:1001`,
all with mode `0755`. Only the candidate triggered launchctl's existing guard:

```text
ownership rejection: path=/System/Library/LaunchDaemons owner=1001:1001 mode=040755 caller_uid=0 caller_euid=0
```

The same rejection occurred for `/Library/LaunchDaemons`,
`/Library/LaunchAgents`, and `/System/Library/LaunchAgents`. The baseline had no
ownership rejection. The candidate prevented those directories from being
loaded, so shellspawn never started. This confirms that stable guest filesystem
ownership is a prerequisite; passing native IDs through is insufficient.

The first [guest run](https://github.com/burdettadam/darling/actions/runs/46605281404)
reproduced six failures in 48 credential/metadata assertions. Effective-only ID
changes also changed real IDs, and `stat` reported the caller's IDs as the file
owner and group. The native sudoers file remained root-owned with mode 0440;
starting upstream sudo through fake guest root reached the policy plugin but
failed to open that file with `EACCES`. Fake guest identity does not grant native
filesystem access.

`qualify-stat-ownership.sh` isolates the metadata defect. It performs a complete
CMake `COMPONENTS=core` build and normal installation before and after applying
only the conversion change from [XNU candidate 0bcc35a](https://github.com/burdettadam/darling-xnu/commit/0bcc35a4c73d270c88be2c044a35a9fb21f9a5e0).
This rebuilds both `libsystem_kernel.dylib` and the static copy in `dyld`; installed
images must match their build outputs. The original pinned CLI packages supply
the unchanged guest shell and bootstrap sudo. The baseline and fixed core must
each start successfully in a fresh prefix and shut down completely.

The canonical regression source is fetched from that component commit. It checks
`stat`, `fstat`, `lstat` and `getattrlist`, using both stat ABIs, three caller
identities and two files with different known owners. The attribute query requests
`ATTR_CMN_RETURNED_ATTRS` and checks that both ownership fields are returned before
comparing their values. The baseline must reproduce
an ownership mismatch while the existing `getattrlist` behavior succeeds. The
fixed phase must pass all 168 checks and introduce no additional CTest failures or
skips. A timeout, missing guest exit status or incomplete API coverage fails the
experiment. This is the qualification gate the candidate failed, against the
pinned runtime cohort rather than the whole newer XNU revision.

The [first full core run](https://github.com/burdettadam/darling/actions/runs/46609050934/job/142509233687)
built and installed the baseline successfully, passed all 89 CTests, started the
guest and reproduced caller-dependent ownership through all three stat APIs.
It also showed that the initial probe used an unsupported legacy `getattrlist`
request form. Darling implements these ownership attributes through the
returned-mask request form documented in Apple's public
[getattrlist manual](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/man/man2/getattrlist.2).
The corrected probe retains every ownership assertion and adds a support-mask
assertion. The legacy query limitation remains a separate compatibility gap.

Darling's `getattrlist` already returns native file ownership for these fixtures.
The candidate attempted to make stat agree with that existing behavior. The
public API requires coherent file ownership, as described in
Apple's public [getattrlist manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getattrlist.2.html).
However, native ownership is not a complete guest ownership model: Darling
deliberately mirrors system directories into a writable upper layer as the host
user. [OverlayFS reports upper-directory metadata](https://docs.kernel.org/filesystems/overlayfs.html#directories).
Guest ownership therefore needs stable object metadata initialized from the
system image and maintained across creation, copy-up and `chown`. All stat
variants and `getattrlist` must share that model, with native host access
restrictions preserved.

The diagnostic recipe adds the same temporary logging at launchctl's existing
ownership rejection to both core phases, enables server debug logs, and records
native lower/upper directory ownership. `instrument-launchctl.py` preserves the
comparison, error and rejection; it records only which path and IDs triggered
the guard. It changes no acceptance behavior and is not a production patch.

Guest mode diagnostics use `%p`
because `%Lp` masks off the set-ID bits and cannot establish whether they remain
set. The [second clean sudo run](https://github.com/burdettadam/darling/actions/runs/46609050934/job/142509233319)
reported full mode `104755` for the executable, confirming that its setuid bit
remained set despite the incorrect ownership.

[CREDENTIALS.md](CREDENTIALS.md) records the separate real/effective-ID defect,
the server and library state involved, and the policy decisions needed for a
coordinated fix. No credential implementation is changed by this experiment.

## Provenance

The header fix follows the public [FreeBSD openpty manual](https://man.freebsd.org/cgi/man.cgi?apropos=0&manpath=FreeBSD+13.5-RELEASE+and+Ports&query=openpty&sektion=3),
which documents the BSD `<libutil.h>` entry point. Existing Darwin declarations
are reused from `<util.h>`, the header documented by the public
[Apple openpty manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/openpty.3.html).
No API implementation or prototype was copied from either document.

The credential test cites public `seteuid`, `setreuid` and `stat` manuals in its
source. These are contract assertions; runtime failures must be recorded before
using them to justify changes to guest credential or file metadata behavior.

The build uses the existing public Darling and upstream sudo sources under their
existing licenses, preserving their notices. No third-party implementation is
vendored into this experiment, and no restricted source or Apple binary
disassembly was used.
