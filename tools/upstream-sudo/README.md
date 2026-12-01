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
regression coverage rather than this entire experiment.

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
