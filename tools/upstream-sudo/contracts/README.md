# Guest privilege contract matrix

These opt-in regressions measure requirements for replacing Darling's sudo with
unmodified upstream sudo. They exercise guest APIs directly and do not use the
existing fake-sudo bootstrap. They are expected to fail on the current runtime.
No failing assertion is inverted with CTest's `WILL_FAIL` property.

The four CTest cases execute identical Mach-O images with different installed
modes:

| Image | Owner | Mode | Expected effective UID/GID | Expected real UID/GID |
|---|---|---|---|---|
| `normal` | `0:0` | `0755` | Invoking guest IDs | Invoking guest IDs |
| `setuid` | `0:0` | `4755` | `0`, invoking guest GID | Invoking guest IDs |
| `setgid` | `0:0` | `2755` | Invoking guest UID, `0` | Invoking guest IDs |
| `setid` | `0:0` | `6755` | `0:0` | Invoking guest IDs |

Every case checks:

- Real/effective IDs after exec and the `issetugid()` result.
- Stable executable and private-file ownership, including full set-ID mode bits.
- `open()` of a guest-root-owned `0400` file: effective root succeeds, an ordinary
  effective UID receives `EACCES`.
- `access()` of that file using the ordinary real identity, including after a
  successful set-ID transition.
- A separate host-root-owned `0400` file remains unreadable through
  `/Volumes/SystemRoot`, including from guest root.
- Fork preserves the guest real/effective IDs and taint state. The child then
  executes a native Linux helper, which checks that the invoking host's real,
  effective and saved UID/GID are unchanged. The native helper is never set-ID.
- Failed exec leaves credentials and taint state intact.
- Temporary effective-ID drops preserve real and saved IDs, restoration works,
  and an unprivileged attempt to select an unrelated ID fails with `EPERM` without
  changing credentials or taint state.

`0400` deliberately isolates owner access from supplementary-group membership.
The actual upstream sudo experiment still retains sudoers mode `0440`.

The guest prints a `TAINT` line at entry and on each side of the failed
exec and rejected UID and GID changes. Compare the two observed values
for each operation to identify a change. The expected value comes from
the test case and stays fixed even if the entry observation differs.
The original assertions still decide the result.

## Build and fixture setup

Build `guest-privileges.c` with the experiment's existing Darling cross compiler
and installed guest libraries, using strict C11 warnings. Ad-hoc-sign the Mach-O
image with the same signer used for the sudo build. Build `native-credentials.c`
with the native Linux C compiler. The shared `contract-ids.h` validates fixture
IDs for both programs; it is not installed into Darling.

On a disposable runner, before starting a fresh prefix:

1. Copy the signed guest image to the four names in a dedicated installed guest
   directory, such as `/opt/darling-privilege-contracts`.
2. Set the four files' guest owner to `0:0` and the modes in the table. In the
   current baseline installation this is done with native root ownership; a
   future virtual ownership implementation must stage the same guest metadata
   through its normal supported installation path.
3. Place a nonempty regular file at
   `/opt/darling-privilege-contracts/private`, owner `0:0`, mode `0400`.
4. Create a separate nonempty native host fixture, outside the guest system image
   and prefix, owned by native root with mode `0400`. Its parent directories must
   allow traversal by the invoking host user. Keep its native ownership/mode
   unchanged throughout the test.
5. Install the native credential helper as an ordinary executable, with no set-ID
   bits. Record the invoking native UID/GID before launching Darling.
6. Verify all native fixture types, ownership and modes. Confirm that the guest
   images are Mach-O and that the native helper is ELF. Start the guest as an
   ordinary user with nonzero real guest UID and GID.

The distinction between guest-owned and host-owned fixtures is intentional. A
future guest metadata representation may store guest-root objects in the host
user's private prefix. It must not turn arbitrary native root-owned host files
into readable guest objects. Changing the host fixture's permissions, running
the guest as native root, or calling Darling's fake sudo would invalidate this
matrix.

## CTest discovery and execution

This directory is a test-only CMake project. It registers already-built/staged
programs and does not build or install Darling. For example, after supplying the
fixture paths and IDs:

```sh
cmake -S tools/upstream-sudo/contracts -B "$work/privilege-ctest" \
  -DGUEST_PROBE_DIR=/opt/darling-privilege-contracts \
  -DGUEST_PRIVATE_FILE=/opt/darling-privilege-contracts/private \
  -DHOST_PRIVATE_FILE="/Volumes/SystemRoot$work/host-private" \
  -DNATIVE_CREDENTIAL_HELPER="/Volumes/SystemRoot$work/native-credentials" \
  -DGUEST_REAL_UID="$guest_uid" -DGUEST_REAL_GID="$guest_gid" \
  -DHOST_UID="$host_uid" -DHOST_GID="$host_gid"
(cd "$work/privilege-ctest" && ctest -N)
(cd "$work/privilege-ctest" && ctest --output-on-failure)
```

`GUEST_RUNNER` is a semicolon-separated command prefix. Its default is
`run-contract.sh;darling`; replace the launcher with its absolute path if needed.
The runner bounds guest execution, disconnects stdin and checks both the launcher
exit status and a host-visible guest exit-status file. It reuses the status-file
approach from `run-guest.sh`. CTest additionally requires the final success marker
and rejects every `FAIL:` line. Empty output, a swallowed nonzero status, a
timeout, missing native helper or incomplete execution cannot pass.

The cases run serially within the selected `DPREFIX`. The caller owns startup,
shutdown, survivor checks and fixture cleanup, using the existing integration
workflow. Do not install into or concurrently run tests against someone else's
Darling instance. No cleanup command runs inside the guest.

## Coverage limits and follow-ups

This is an initial contract matrix, not proof that sudo has been replaced. It
does not yet cover supplementary-group setters, credential visibility across
threads, all fork/exec failure races, set-ID loader environment handling,
set-ID suppression on `nosuid` mounts, script/interpreter rules, ownership
lifecycle, PAM authentication or sudo policy enforcement. Those remain explicit
integration requirements in [OWNERSHIP.md](../OWNERSHIP.md).

No guest run is claimed by adding these sources. The experiment's published
results remain the baseline until a matched runtime is built and this matrix is
executed. Passing a host compilation or `ctest -N` does not test guest behavior.

## Provenance

The source cites Apple's public `execve`, `issetugid`, effective-ID setter,
`access` and `open` manuals. The tests were written from those observable
contracts. Host-file denial and unchanged native child credentials pin Darling's
existing host-user boundary. No Apple implementation, restricted source,
disassembly, third-party test fixture or external implementation code was copied.
