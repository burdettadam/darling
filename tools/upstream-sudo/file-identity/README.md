# File object lifecycle contract

This standalone guest regression describes the object behavior required by the
ownership backend. It adds no production metadata implementation. Run it as an
ordinary guest user, through the normal guest launcher, without the sudo shim or
a set-ID test executable.

The test creates a private directory under the supplied writable guest root. It
checks that descriptor and pathname queries agree through hard links, rename,
symbolic-link traversal, chmod, unlink, reopen and name reuse. An open but
unlinked object must keep its own identity and contents while a newly created
file uses its former name. Denied ownership changes must report `EPERM` and leave
ownership and mode unchanged. Unchanged-ID sentinels must not conceal `EBADF` or
`ENOENT`. An open writable descriptor remains writable after chmod, while a new
writable open observes the new read-only mode.

The symlink assertions cover link type and traversal. They do not guess the
ownership treatment of symlinks from an older manual: that requires a separately
verified current Darwin contract before metadata activation.

## Directory descriptor contracts

The same fixture also calls public `openat` and `fstatat` directly. Relative
paths must reject both a negative descriptor and a closed positive descriptor
with `EBADF`. A regular file or pipe used as the directory must produce
`ENOTDIR`; `..` cannot turn a regular-file descriptor into a directory. Absolute
paths ignore a negative or regular-file directory argument and must still name
the independently inspected fixture directory.

These checks exercise guest errno conversion and the runtime path resolver
without changing credentials or touching objects outside the existing private
fixture. The original 74 object/ownership checks remain unchanged. A complete
successful run now has 98 checks; an unexpected successful open adds its own
descriptor-close check while retaining the original error assertion. Lower-level
Linux `O_PATH` cases, descriptor-close/reuse races and atomic object authorization
are outside this public guest test's coverage.

## Build and run

Use the matched runtime's existing cross compiler and signer, as described in
the parent build recipe. The source-tree SDK, installed guest libSystem and
`BUILD_DIR/toolchain` linker wrapper must refer to the same recorded build.

```sh
"$DARLING_SRC/tools/upstream-sudo/darling-clang" \
  -std=c11 -Wall -Wextra -Werror \
  "$DARLING_SRC/tools/upstream-sudo/file-identity/file-identity.c" \
  -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" \
  -o "$test_work/file-identity"
"$SIGNER" "$test_work/file-identity"
```

Install that image normally at an ordinary executable guest path, with no set-ID
bits. Configure this test-only project with the existing guest runner:

```sh
cmake -S tools/upstream-sudo/file-identity -B "$test_work/ctest" \
  -DGUEST_RUNNER="$DARLING_SRC/tools/upstream-sudo/contracts/run-contract.sh;darling" \
  -DGUEST_FILE_IDENTITY_BINARY=/opt/darling-file-contracts/file-identity \
  -DGUEST_WORK_ROOT=/tmp
(cd "$test_work/ctest" && ctest -N)
(cd "$test_work/ctest" && ctest --output-on-failure)
```

CTest registers `guest-files.object-lifecycle`, requires the final zero-failure
marker and rejects `FAIL:` output. The runner also checks the actual guest exit
status and bounds execution. No failed case is inverted or marked as an expected
success. `GUEST_RUNNER` is mandatory; this project never discovers or substitutes
a native runner automatically.

The caller owns startup, bounded shutdown and survivor checks. Test `unlinkat`
calls are part of the object-lifetime assertions. Remaining fixtures are left in
the printed directory for inspection and must be removed from the host after
shutdown; this program does not run guest cleanup commands.

## Validation boundary

Strict native C11 compilation and native reference execution can check the test
program, but cannot qualify the Darling API. A Linux user namespace mapping only
one native UID may return `EINVAL` for an unmapped chown target. That is not a
reason to change the guest's required `EPERM` assertions or to count the native
run as successful. Real guest execution remains required.

On December 1, 2026, strict source-SDK compilation produced an x86_64 Mach-O
object for the expanded fixture; it was not linked, signed or executed as a
guest. Linux-native runs with ASan/UBSan retained the baseline's two unmapped-UID
`EINVAL` failures: the original had 74 checks/2 failures, and the expanded
fixture had 98 checks/2 failures. Both exited 1. The 24 added descriptor checks
passed in that native fixture run only. LeakSanitizer was disabled in this
executor. These results validate fixture construction, not the Darling repair.

This case does not yet cover identity changes between observers, both Darwin
stat ABIs, `getattrlist`, root-authorized `chown`, copy-up, remount/restart,
symlink ownership, ACLs or concurrent filesystem operations. The existing
ownership and privilege matrices remain required alongside it.

## Provenance

The independently written test follows Apple's public manuals for
[stat](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/stat.2.html),
[chown](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/chown.2.html),
[link](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/link.2.html),
[rename](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/rename.2.html),
[unlink](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/unlink.2.html),
[open](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html)
and the corresponding
[POSIX `chown`/`fchownat` contract](https://pubs.opengroup.org/onlinepubs/9799919799/functions/chown.html).
The directory-descriptor cases also use the public
[`openat` manual](https://github.com/burdettadam/darling-xnu/blob/19acbaf3afb44a7e4e90723f2648e7de393e6338/bsd/man/man2/open.2)
and
[`fstatat` manual](https://github.com/burdettadam/darling-xnu/blob/19acbaf3afb44a7e4e90723f2648e7de393e6338/bsd/man/man2/stat.2)
retained in the pinned source checkout.
No external implementation, fixture or restricted Apple material was used.
