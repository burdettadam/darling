# XNU exec caller controls

`run-xnu-exec-transition.py` compiles the actual `sys_execve` body and its five
local helpers from
`src/external/xnu/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c`.
It reads that source once, prints its SHA-256, and extracts complete definitions
without changing their bodies. The fixture includes the current real vchroot
argument definition and shared `darlingserver/exec-transition.h`. Extraction or
compilation failure fails the test; there is no substitute implementation of
the exec caller and no skipped capability result.

Run from the root checkout:

```sh
python3 -B tests/mldr/run-xnu-exec-transition.py --cc cc
ASAN_OPTIONS=detect_leaks=0 python3 -B tests/mldr/run-xnu-exec-transition.py --cc cc --sanitize
```

The registered CTest is `mldr_xnu_exec_transition`. Its outer deadline is 60
seconds; the driver bounds compilation to 30 seconds and execution to 15,
and the native fixture also arms a ten-second alarm. Temporary image data is
created with mode 0600 under the driver's private directory and immediately
unlinked. No binary image is executed.

## What the controls observe

The fixture provides controlled RPC, vchroot, errno-conversion, signal-mask,
platform and native-exec boundaries. Classification reads use a real native
regular-file descriptor. Checkout uses a real close-on-exec pipe and duplicates
its read end to model a server retaining the listener. Each error-path assertion
observes local descriptor ownership and the independent retained reader's byte
and EOF state before fixture teardown. The failure-byte-write control records
EOF without claiming that cancellation was delivered.

The 54 assertions cover:

- Absent or unsupported protocol versions and an oversized returned loader
  path rejected before image opening, listener creation or checkout.
- Exact managed-image carrier formatting from the two values returned by
  checkout, including wide unsigned values, invalid zero components, and a
  null incoming environment. Expected strings are literal independent values;
  the oracle does not call the production formatter.
- Removal of multiple caller-supplied private carriers, retention of ordinary
  and similarly named entries, and preservation of the caller's strings.
- Managed Mach-O and script argument routing, including interpreter arguments;
  unchanged native ELF environment forwarding remains explicit.
- Error returns from loader-path lookup, path expansion, image open/read,
  listener creation, checkout and native exec. These controls include cleanup
  after a checkout error that occurs after the fixture retains a server copy.
- Close-on-exec listener flags, closure of the caller's read end before the
  native-exec boundary, one failure byte followed by EOF when delivered, and
  cleanup even when writing that byte returns an error.
- Coexistence with the existing borrowed lifetime descriptor and nofile
  handoff. The borrowed descriptor remains open when native exec returns.

The errno adapter deliberately returns distinguishable negative values. It
tests which errors pass through the translation boundary, not Darwin errno
number mappings. Signal operations are controlled and begin with an empty
mask; this verifies balanced operations for that case, not restoration of every
possible pre-existing native mask. The lifetime control does not assert that
the borrowed descriptor's original close-on-exec flag is restored after a
returned failure. Android routing, the real RPC transport, successful native
exec, loader startup, credential commits and guest runtime behavior are outside
this fixture. Those remain separate tests and acceptance requirements.

## Historical comparison

The optional `--execve-source` selects an earlier source file. The driver then
adapts only the fixture's old or new RPC function signatures; selected caller
and helper bodies are still compiled unchanged. The current shared transport
header supplies the test's proposed contract, so the historical comparison is
an old caller evaluated against that contract, not a reconstruction of an old
complete runtime.

For example, preserve the historical source outside the checkout:

```sh
git -C src/external/xnu show c22807a0d9caf8eec275560cb77bb77f6a4f61f7:darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c > /tmp/xnu-execve-c22807a0.c
baseline_status=0
python3 -B tests/mldr/run-xnu-exec-transition.py --cc cc --execve-source /tmp/xnu-execve-c22807a0.c || baseline_status=$?
test "$baseline_status" -ne 0
```

The recorded local comparison ran all 54 assertions: that historical source
(SHA-256 `85d4774c08563315216ce5036bc7ff94351466d1b3e7e25cec81963d2357c1ac`)
failed 17, including version handling, carrier replacement, checkout-error
cleanup and classification-read cleanup. The repaired caller (SHA-256
`924af38baa109f563778c2ccb823b146d21002910ee3ae4638bd0c023e57e2d8`)
passed all 54 both normally and with ASan/UBSan. LeakSanitizer is unavailable in
this executor, so the sanitizer run explicitly disabled it; native descriptor
accounting and retained-reader assertions remained enabled.

These are host caller controls. Passing them does not qualify managed exec,
privileged entry, fork inheritance or the guest integration gates.
