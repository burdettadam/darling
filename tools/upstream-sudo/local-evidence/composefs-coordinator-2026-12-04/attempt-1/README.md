# Attempt 1: static helper link failure before VM launch

[Workflow 47443062762, attempt 1](https://github.com/burdettadam/darling/actions/runs/47443062762)
failed on job `145425514544` while building the dedicated static mount helper.
The source tuple was root `94c4cb1aa6da03b068c53ffaf4d32dcb3bb45c1c`
and server `6d1fc484d19184afdd87e8ececa3ca3bdf460002`.

**The VM was not launched. No native startup case or dedicated-helper native
source-FD fault case executed. All five component outcomes and broader
qualification flags remain false.** The host report is `blocked`, and the
workflow conclusion is `failure`.

## Failure evidence

[commands.json](commands.json) retains the ten exact host command records. The
last command, index 9, ran `cargo build --locked --release --bin
darling-composefs-mount --target x86_64-unknown-linux-gnu` with
`RUSTFLAGS=-C target-feature=+crt-static` and `OPENSSL_STATIC=1`. Cargo returned
101 after the linker returned 1. The failed build process was reaped.

The complete original [linker stderr](commands/09.stderr) is preserved, including
its reported link arguments. System `libcrypto.a` references five symbols the
link could not resolve:

- `jent_version`
- `jent_entropy_collector_alloc`
- `jent_read_entropy`
- `jent_entropy_collector_free`
- `jent_entropy_init_ex`

The [runner environment](runner-environment.json) records Ubuntu 26.04.1,
image `ubuntu-26.04` version `20261129.15.1`, and installation of OpenSSL
packages `3.5.5-1ubuntu3.8`. No static archive digest was recorded in this
attempt. This is the observed static-link failure, not a Composefs mount,
capture or child-lifetime result. The integrated C++ consumer build, its ordinary refusal
control, exact upstream checkout/patch operations, and dynamic investigation
probe build completed before the static helper failure.

## Ordinary checks that completed on the CI host

| Check | Result |
| --- | --- |
| VM contracts | 20 passed |
| Startup contracts | 33 passed |
| Dependency contracts | 11 passed |
| Source-FD contracts/tooling | 19 passed |
| Coordinator process/protocol controls | 71 passed |

No prerequisite skip occurred in these CI host suites. Their exact terminal
summaries and coordinator pass lines are preserved in
[ordinary-checks.log](ordinary-checks.log). These checks include modeled
receipts and ordinary process/tooling controls; they do not replace the native
mounting, source-FD refusals, eleven lifecycle cases or guest execution gates.

## Recovery and source binding

[verification.json](verification.json) verifies all 49 root source files and
86 server source files directly against the executed Git objects, including
the root tree, server tree and exact root/server gitlink. It uses no later
working-tree implementation as the source reference. Original host output,
before-source inventory, before-tool inventory, Cargo lock, workflow metadata,
and all command streams except the large metadata stdout are retained.

[extraction.json](extraction.json) binds the single-fetched raw log and every
recovered evidence group. Each of the 20 stdout/stderr streams was reconciled
against its recorded byte count and SHA-256 before any omission. The full raw
log is 550,314 bytes with SHA-256
`63449282d81ef134bd0e128d5960f7d14771a664fcc8e15e9590bb0122abbf5c`.

Only `commands/07.stdout`, the 403,587-byte Cargo metadata output, is omitted
from this compact bundle. Its exact hash remains in the original command
record and extraction index:
`33d35e67b5c399ae0923803ffb0f7476b325558e514f1a511ea96e96f03122ce`.
[cargo-metadata-summary.json](cargo-metadata-summary.json) preserves the selected
packages/features, pinned patch contract and reproduction inputs. Absolute
runner work paths appear in the original metadata; recreating exact bytes also
requires those recorded paths and toolchain. The lock itself is preserved and
matches the executed root commit.

There is no completed build report, guest input, VM preparation report, guest
transport, native output or after-source/tool inventory for this failed stage.
No post-build stability or native cleanup claim is inferred from their absence.
The recovery script only reads existing logs, metadata and Git objects; it
performs no CI lookup, network operation, build or native execution. Its fixed
CI-summary parser is embedded, so replay needs only Python, Git, the two exact
Git histories, the original decoded raw log and the preserved workflow metadata;
it does not depend on a scratch-only recovery module.
