# Loader managed-exec transition

The original version-3 handoff foundation is described below. The current
version-6 selected standard-descriptor continuation is documented in
[Post-exec ordinary preservation](#post-exec-ordinary-preservation).
One private carrier identifies an
existing Process and pending attempt; a second can identify the inherited
read-only source descriptor for a direct Mach-O image. These fields supply no
executable trust, guest owner projection, native privilege or new saved-ID
formula.

## Startup and completion

`process_special_env` parses the original `envp` with the shared strict parser.
An absent `__mldr_exec` selects initial launch only when `__mldr_exec_fd` is also
absent. The image field is a canonical decimal descriptor from 0 through
`INT_MAX`; it requires a valid tuple. Malformed or duplicate fields terminate
startup before image loading or registration; `getenv` is not used to select
one of several carriers. Both values remain in `load_results`, and their
environment representations survive the existing layout retry and architecture
re-exec paths, which occur before registration. A tuple without an image field
retains the existing managed-script route.

During setup, `checkin_process` has two routes:

| Route | Required call order |
|---|---|
| Initial launch | Existing `checkin`, including the lifetime reader, then the known `mldr_path(NULL, 0, ...)` call to require the matched runtime version. |
| Managed replacement | Known `mldr_path` version check, then `exec_checkin` with the exact Process/attempt tuple, current main-stack hint and original source descriptor, or `-1` for the descriptor-free script route. No legacy check-in fallback. |

Initial registration precedes version negotiation because an ordinary RPC must
not register the Process before its legacy lifetime reader is delivered. A
managed replacement instead uses the existing Process lifetime. Linux 5.3 and
newer retain the existing pidfd route with no lifetime pipe. On the older-kernel
route, a missing inherited writer is an error; the loader does not silently
create an unregistered replacement pipe. A supplied inherited writer retains
the existing socket-bitmap placement and ownership behavior.

Setup removes both carriers from native `environ`. Before building the guest
stack, main also filters the original environment array, which can differ from
`environ` after a native `setenv`. Removal compacts pointers and zeroes the
removed string while preserving every surviving string address. This avoids
stale pointers in a separate native environment array and handles a private
variable at the end without dereferencing the terminating null pointer.

`exec_complete` runs after the main image and dyld have loaded, existing
code-signing checks have returned, the guest stack is constructed, and the
dyld/path/UUID metadata calls have succeeded. It runs immediately before
`start_thread`, using the same exact tuple. Initial launch sends no completion.
Any returning load/metadata/registration/completion error terminates startup
before guest entry. This does not restore the previous image: native exec has
already replaced it by the time the loader runs.

The server's early `exec_checkin` owns task/thread/code-signing reset; completion
does not clear newly registered image metadata. It applies only the reviewed
ordinary-exec effect and notification. Trusted set-ID activation and shared
filesystem ownership authority remain separate work. Native thread teardown
passes `-1` for Checkout's image input and null pointers for both outputs,
preserving its existing exit path.

## Original source and mapping snapshot

For a direct descriptor-bound main image, `load` consumes the inherited source
instead of opening the diagnostic pathname. It checks that the descriptor is
read-only and refers to a regular file, rejects `O_PATH`, and seeks to offset
zero: XNU's classification read has already advanced the shared open-file
offset. An invalid or unreadable source terminates loading without a pathname
fallback. The server independently compares the transferred descriptor with
the object retained for the exact attempt before replacement publication and
main-image mapping; the private numeric field is not itself proof of identity.

`load_from_fd` borrows that source for thin-image dispatch and the existing fat
selector. A fat image retains the whole file while selection determines a
slice offset. The source survives both pre-registration retry paths. On normal
return from the outer main load, its stored descriptor slot becomes `-1` and
the source closes once. A fatal loader exit instead releases process-owned
descriptors through native process teardown. The descriptor is never handed
to guest code as a private loader resource.

Initial launches, descriptor-free managed scripts and dyld keep their existing
pathname opens. In particular, a script's classification descriptor is not
substituted for its interpreter, and the main source does not stand for dyld
or subsequent libraries. This work does not expand the XNU caller's existing
recognized image formats or qualify an interpreter/image chain.

`code_signing_gate` and the mapper retain their existing policy. Under enforce,
the actual source is copied to a separately sealed memfd, checked and mapped
from that copy. The original source still reaches replacement check-in and is
owned by the outer load; the mapper owns and closes its distinct snapshot.
The snapshot's native owner or writable open-description mode is not source
ownership evidence. Off/warn continue to use the source directly. An open
source does not freeze bytes, metadata or fat selection, and snapshot creation
does not establish atomic capture of source ownership and contents.

The server's `ReadableObject` retains its required native metadata contract,
including `STATX_MNT_ID`. The first target supplies that capability; unavailable
required metadata remains an explicit error. This increment does not promise
the new descriptor route on older unsupported hosts, weaken metadata evidence,
choose persistence or activate set-ID.

## Actual-source controls

Run from the root checkout:

```sh
python3 -B tests/mldr/run-exec-transition.py
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
    python3 -B tests/mldr/run-exec-transition.py --sanitize
```

For optional upstream sudo argument checks, set `SUDO_SRC` to an absolute
path to the pinned unmodified sudo source. Use a fresh host build directory
outside the checkout. From the Darling root on Linux run

```sh
host_build=$(mktemp -d)
(
    cd "$host_build" &&
    mkdir empty &&
    "$SUDO_SRC/configure" --disable-poll --disable-shared --prefix="$host_build/unused" \
        --sysconfdir="$host_build/empty" &&
    make -C lib/util libsudo_util.la
) &&
python3 -I -B tests/mldr/run-exec-transition.py --sudo-parser "$SUDO_SRC" "$host_build"
```

The optional binary passes the actual loader stack to upstream `parse_args.c`
with the host configuration and static utility library. It checks help,
version mode, option boundaries, directory values, environment assignments
and the exact command arguments. It stops before policy and command execution.
Interface enumeration and tracing are disabled in the fixture. This exercises
host libc and leaves guest libc and the installed CLI for guest validation.

The same command builds `sudo_stream.c` against the upstream utility
library. It runs the six `lib/util/regress/sudo_parseln` inputs as files
and pipes, comparing line numbers and output bytes with each upstream
`.out.ok` file. A separate pipe splits a long continued line across buffers
and ends without a newline. An empty nonblocking pipe with a live writer
must report a read error (exit 5). The probe uses `fdopen` on a close-on-exec
duplicate of stdin and checks that `fclose` retires only the duplicate.
It reads no system configuration.

To check the full Linux programs, use the same fresh build with the empty
configuration directory. Run as an ordinary user inside an offline container
with all capabilities dropped and `no-new-privileges` set. Keep the build
uninstalled and use the pinned source. From the Darling root run

```sh
(
    set -e
    cd "$host_build"
    for d in lib/eventlog lib/iolog lib/protobuf-c lib/logsrv; do
        make -C "$d"
    done
    make -C plugins/sudoers sudoers.la visudo
    make -C src sudo
) &&
python3 -I -B tests/mldr/run-exec-transition.py --sudo-host-cli "$host_build"
```

The optional fixture passes the loader's argument and environment vectors
to the two native executables via Linux `execve`. It checks bare names and
the `/usr` and `/opt/sudo-upstream` invocation paths. Both version flags
must produce sudo's no-new-privileges refusal with exit 1 and empty stdout.
Visudo must return the configured version and grammar version, and its two
help forms must agree. The test requests no command or editor. Linux
supplies a fresh process stack and libc. Guest process startup, Darwin dyld
bindings, installed paths and policy remain outside this check.

The separate `--sudo-parser` test also compiles upstream `env_hooks.c` and `hooks.c` with no hooks
registered. The parser's `getenv` reads the environment on the loader stack.
The fixture renames the environment functions and pointer so the loader
keeps its own libc environment. Fixed synthetic entries exercise named
lookups, empty and missing values, duplicate names, assignment order and
exclusion of a host-only entry. The checks end at the parser's output
vector and make no claim about policy or the final command environment.

The loader moves the Linux argument strings in place, so the host's original
program name pointer can end up inside an unrelated argument. The fixture
compiles upstream `lib/util/progname.c` with a separate, initially empty name
slot for the Linux fallback. It checks that the executable metadata stays
`/guest/sudo` while the first argument retains its exact spelling. Bare and
absolute `sudo` and `sudoedit` names must select the corresponding help and
version modes. Both system and isolated paths are covered. Libtool's
`lt-sudoedit` prefix is stripped and an unknown name defaults to `sudo`.
No editor starts.

To compare with Darling's option and program name routines, initialize the
pinned `src/external/libc` checkout and rerun on x86-64 Linux with glibc.

```sh
python3 -I -B tests/mldr/run-exec-transition.py \
    --sudo-parser "$SUDO_SRC" "$host_build" --darling-getopt
```

This builds the checkout's `getopt.c`, `getopt_long.c`, `err.c`,
`getprogname.c` and `setprogname.c` with host declarations and private include shims. Use a
matching checkout even when testing a historical loader. The test renames
the option functions and globals in the parser and its providers so missing
objects cause link errors.

The fixture also builds the dynamic path of libc's `sys/crt_externs.c`.
It supplies the loader's argument count, argument vector, environment
and a private name slot through that unit's `ProgramVars` type. The four
accessors must return the original slots. In particular, the environment
must start immediately after the argument terminator and share the slot
read by sudo's environment hooks. The fixture supplies no Mach-O header.
It checks the basename before sudo's `initprogname2` selects an allowed name. A
test stub returns `ENOENT` for the modeled `KERN_PROCNAME` notification
without calling the host kernel. Darling's `warnx` and sudo's usage line
must agree on the program name for unknown options, missing arguments
and unexpected values. The checks also require visible escapes for a
carriage return and byte 0x01 in long option names. Formatting uses host
stdio. Guest startup and kernel behavior still require separate checks.

For a separate Darwin link check, keep the unstripped x86-64 sudo build
and export the same absolute `SUDO_SRC`, `BUILD_DIR`, `DARLING_SRC` and
`DARLING_PREFIX` used for the build. Keep the generated `libsudo_util.la`
and put Clang, llvm-nm and llvm-objdump on PATH. For the normal system
paths run

```sh
SUDO_LAYOUT=system python3 -I -B tests/mldr/check-sudo-parser-link.py
```

Use `SUDO_LAYOUT=isolated` for the `/opt/sudo-upstream` build. Swapping
the two values must fail even when every input comes from the same build.
Without `SUDO_LAYOUT` the check accepts either consistent layout.

To check the files copied by libtool, point `--stage` at the sudo staging
root (the build's `DESTDIR`). Set `SUDO_LAYOUT` explicitly. Keep the matching
build for the Darwin linker in `toolchain`, headers, object files and
libtool metadata.

```sh
SUDO_LAYOUT=system python3 -I -B tests/mldr/check-sudo-parser-link.py \
    --stage "$STAGE_DIR" --pty --events --closefrom
```

This selects `bin/sudo`, `sbin/visudo`, `libexec/sudo/sudoers.so` and
`libexec/sudo/libsudo_util.0.dylib` under the staged `/usr` or
`/opt/sudo-upstream` prefix. All four must be regular files at those
paths. The probes link against the staged utility. Missing files and
symlinks below the staging root fail the check. The guest library walk
still uses `DARLING_PREFIX`. This is a static link diagnostic only.
Signing receipts, file modes, runtime library selection and guest
execution require separate checks.

For a stage containing all six executables from the pinned build, add
`--all-programs` to the `--stage` command. This also requires the relative
`bin/sudoedit -> sudo` link produced by upstream's install rule. The four
additional programs must have the expected unstripped symbols, two-level
Mach-O headers, direct libraries and utility version. The checker compares
each bind record with the named provider's exports.

| Additional path under the prefix | Bind providers beyond libSystem and libsudo_util |
| --- | --- |
| `bin/cvtsudoers` | None |
| `bin/sudoreplay` | libz |
| `sbin/sudo_logsrvd` and `sbin/sudo_sendlog` | libz, libssl and libcrypto |

All four load libcrypto. The diagnostic does not start the programs or
inspect any session data. Package contents beyond these executables, the
link, the utility library and the sudoers bundle still need their own checks.

Use `--visudo` to include the unstripped `plugins/sudoers/.libs/visudo`
from the same build. The check requires an x86-64 two-level executable,
the syntax and signal handler symbols, and matching utility versions.
It verifies imports against libSystem and libsudo_util and checks the
load-only reference to libcrypto. In particular, the signal diagnostic
uses libc's `strsignal` and the kernel interface's `writev`. Combine the
two checks to include all three delivery images in the library walk.

```sh
SUDO_LAYOUT=system python3 -I -B tests/mldr/check-sudo-parser-link.py --visudo --sudoers
```

The diagnostic reads Mach-O metadata. It does not launch visudo, open
a policy file or run an editor.

Add `--sudoers` to inspect the uninstalled x86-64 Mach-O bundle. Keep
`plugins/sudoers/sudoers.la` and `plugins/sudoers/.libs/sudoers.so` from
the same build. The check compares the libtool directory and utility
version with the CLI, and requires the three named entry points used by
`src/load_plugins.c`. It checks all seven direct library paths, including
the load-only libutil dependency. The bundle's two-level bindings must
match exports from libSystem, libsudo_util, libcrypto, libssl, libpam and
libz. Keep the staged dylibs, including libsystem_asl, in the prefix.
The check follows load commands from the selected binaries through the staged
guest libraries and compares their install names with the required list in
[`manifest.py`](../../tools/upstream-sudo/manifest.py). A missing image,
an unexpected install name or an unreachable entry fails the comparison.

Add `--guest-shell` to `--sudoers` or `--stage` to inspect the pinned
`/bin/sh` in the Darling prefix as well. Its resolved file must stay in
the guest tree. The shell loads libSystem and libncurses.5.4, and the
check requires its bindings to both providers. This extends the walk
from 45 to 46 guest libraries. A library-only build can still check
sudo without this option. Use `--guest-startup` with `--sudoers` or
`--stage` for `/sbin/launchd`, `/bin/launchctl`, `/usr/libexec/shellspawn`, the
shell, `/usr/bin/id`, `/bin/cat` and `/usr/bin/stat`. Launchd also binds to
libbsm.0. Launchctl adds libedit.3 and CoreFoundation, which loads ICU,
bringing the total to 50 guest libraries. Shellspawn and the three
utilities must bind their imports through libSystem.

For these guest dylibs the check compares the classic bind and lazy bind
tables with undefined symbols and exported definitions. Two-level bindings
need a matching loaded provider or a definition visible through the image
itself. The check follows whole-library reexports in this build and checks
the targets of libc and libxpc forwarding records. It recognizes weak C++
definitions used by libutil. For flat namespace images it checks only for
a candidate in the image's dependency graph. Multiple possible providers
can still exist at run time.

This reads the bundle without loading it. It cannot establish runtime
provider selection, plugin behavior, authorization or qualification.

This links the fixture with sudo's actual parser, environment hooks,
hook dispatcher and utility dylib in a temporary directory. It compares
the local and imported symbols needed by those three objects with the
unstripped CLI. Omitting the hooks can silently import libc's `getenv`.
It also checks the utility dylib's install name against libtool's build
metadata. The CLI and probe must each reference that exact path and the
same compatibility and current versions as the build's dylib. The check
also follows the build prefix's `libSystem.B.dylib` reexports to `libdyld`
and `libsystem_c`. It checks their install names and export tries for
the argument, environment and program name slots, the corresponding
accessors, the name routines and `getopt_long`. All parser imports must
also have an export in the utility dylib or the relevant libSystem providers.
These include `libsystem_malloc` and `libsystem_kernel`. For libc string
aliases the checker follows the renamed symbol to `libsystem_platform`.
The parser skips user information collection, so the checker also inspects
the CLI and utility directly. It requires the CLI's `sudo_gethostname_v1`
import and matching utility export, the utility's `gethostname` import,
and libc's `__sysctl` import from the kernel interface. It checks the
staged exports for those symbols, `sysctl`, `sysconf`, `getcwd`,
`getrlimit` and the 64-bit inode variants of `stat` and `fstat`.

Keep those libraries, `libsystem_info.dylib`, `libutil1.0.dylib` and
`libcrypto.46.dylib` in the build prefix. The checker compares distinct
symbols from the classic eager and lazy Mach-O bind tables with
`llvm-nm -ju` for each binary. It checks each record, including weak
imports in this build. The utility must find each symbol through its
named library. For example, its `getenv` reference must have a libSystem
provider even though the CLI also exports `getenv`. CLI imports need at
least one matching export among the staged dependencies. Counts cover
unique symbols per binary, so repeated binding sites count once.

The Darwin build also links the stream probe. Its bindings must cover
`sudo_parseln_v2` and `fdopen$DARWIN_EXTSN` with the same utility and
system libraries. The checker verifies the utility's `getdelim` import
and libc's noncancelable read, descriptor control and close imports.

The four fixture functions for interfaces, tracing and garbage collection
stand in for CLI definitions. The probe uses normal two-level linking.
Both pinned sudo builds selected `-force_flat_namespace`. An executable
linked with the plain `-flat_namespace` fallback can have identical imports.
Darling's dyld reads `MH_FORCE_FLAT` separately after linking the main image,
so the diagnostic requires that flag on the CLI for this build profile.
The utility, visudo and sudoers use two-level linking.

The checker requires direct CLI exports of `getenv`, `putenv`, `setenv`
and `unsetenv`. It checks the matching hook dispatchers in the parser
inputs, the CLI and the probe. These static checks cannot establish which
providers dyld will select. Nothing is installed or executed in the guest.

To include sudo's unmodified descriptor cleanup regression, keep
`src/preserve_fds.o` and `lib/util/.libs/closefrom.o` from the same build.

```sh
SUDO_LAYOUT=system python3 -I -B tests/mldr/check-sudo-parser-link.py --closefrom
```

This also links upstream `lib/util/regress/closefrom/closefrom_test.c`
against the utility dylib. The check compares the preservation and
cleanup objects with the CLI and utility imports. It requires the
`proc_pidinfo` path, the utility's `sudo_closefrom` export and the
descriptor functions in the staged libSystem kernel provider. The probe
must reference the CLI's utility layout and versions. Its regular and
lazy bind records must cover its own imports and name the correct
providers in libSystem and libsudo_util. Guest enumeration, flag changes
and inheritance still need runtime validation.

To check terminal allocation, copying and controlling terminal lookup, add `--pty`.

```sh
SUDO_LAYOUT=system python3 -I -B tests/mldr/check-sudo-parser-link.py --pty
```

The checker requires `get_pty.o` and the CLI to import `openpty` and
checks the staged libc exports for PTY allocation and terminal settings.
It verifies libc's kernel bindings for noncancelable open and close,
stat and ioctl, then checks the bindings of [sudo_pty.c](sudo_pty.c)
against the same utility and system libraries as the other probes.
This option also works with `--events` and `--closefrom`.

The probe uses two private PTY pairs. It copies the first slave's
settings and window size through the second master with `sudo_term_copy`,
then reads the second slave. Where `TCSASOFT` is available it checks that
the destination speeds are preserved.

With `--pty` the checker links the CLI's `ttyname.o` into the probe and
checks the process lookup and utility device name imports. At runtime a
child starts a new session, attaches and detaches each slave in turn,
and leaves standard descriptors unchanged. It compares the device number
and path from sudo's `get_process_ttyname` with `fstat` and `openpty`,
and expects `ENOENT` whenever detached. The probe does no account lookup
or ownership change. The Darwin check only links this probe.

To include the command alarm, child status and monitor probes, add `--events`.
It works with either layout and can run alongside `--closefrom`.

```sh
SUDO_LAYOUT=system python3 -I -B tests/mldr/check-sudo-parser-link.py --events --closefrom
```

The checker links `event-timers.c`, `event-children.c` and
[`event-monitor.c`](../../tools/upstream-sudo/event-monitor.c) against the same
utility as the CLI and checks every probe binding. It verifies the utility's
Darwin `pselect` import and checks that the staged libc imports `___wait4`
and `_setitimer` from the kernel library for this build's `waitpid` and
`alarm` paths. It also checks the `send` and `recv` wrappers' kernel
bindings and the status channel imports in both CLI objects. The monitor
probe requires `killpg`, `setpgid`, `getpgid` and `sigwait`. The checker
verifies libc's `___kill` and libsystem_pthread's `___sigwait` kernel bindings.

The monitor probe compiles the private callbacks from the configured
sudo source. The checker verifies that the monitor's error, signal and
backchannel callbacks and the PTY parent's status, signal and forwarding
callbacks survive dead stripping while the command entry points are absent.
The probe and the CLI's `exec_pty.o` must both import `alarm`.
The Darwin probe uses
`_NSGetExecutablePath` for self-exec and requires an absolute path.
In two direct self-execs the standalone monitor child ignores one of
`SIGTTIN` and `SIGTTOU` and defaults the other. Each replacement checks
both dispositions before changing either. The monitor must report exit
37 for both combinations. This tests inheritance independently of the
PTY reader, which explicitly resets its own signal disposition.
The checker only links and inspects the probe. Signal delivery, retry
and child retirement still require guest execution.

For interpreter launches the fixture supplies a controlled root through
the existing RPC stub and links the real interpreter path helper. It checks
both the guest argument vector and `executable_path` on the stack for
a child directory, a root ending in a slash, a sibling with the same text
prefix and the filesystem root. No interpreter is executed.

The driver extracts complete production definitions of main, environment
handling, setup/registration, both retry functions and native thread teardown.
It compiles them with the actual `loader.h`, the real 64-bit `stack.c`, the
shared transition parser and freshly generated RPC declarations. Extraction
masks comments and literals only to locate complete definitions; the compiled
bodies are unchanged. Test boundaries control memory mapping, image loading,
RPC endpoints, process exit and final guest transfer. They do not implement a
credential state machine or provide an alternate loader protocol. A second
fixture executes the actual complete `load`, `load_from_fd`, `load_fat` and
code-signing gate definitions with the actual `fat_slice.c` and
`image_protection.c`. Its architecture mapper and signature RPC are controlled
boundaries; regular-file descriptors, alias/unlink/path replacement, offset
selection and sealed memfd copies are real. The controlled mapper releases its
snapshot as the unchanged production mapper does; this is not an execution of
the complete production Mach-O mapper or signature verifier.

The real stack builder writes into bounded test-owned storage; controls inspect
the resulting guest environment vector. Native environment operations remain
real, covering original/native arrays that alias and arrays that differ.
Registration controls distinguish initial lifetime delivery from managed
version negotiation, and reject transport/version/begin failures without a
fallback. Startup controls reject malformed/duplicate carriers and preserve
maximum-width identities, exercise load/stack/metadata/completion failures,
and require completion after all successful preparation stages.

Layout and architecture retry controls inspect the actual handoff before
registration. Two bounded children each perform a **real native exec** through
the layout-retry function, confirm both unchanged carriers, read the inherited
unlinked source and reach the retry limit. With the simulated mapping conflict
cleared, each passes the Linux argument strings through the ordinary loader
main and stack builder. One uses the original environment array. The other
adds a native-only entry with setenv. Both check the argument move, cleared
suffix, empty and UTF-8 strings, repeated environment names and both vector
terminators at the controlled guest entry point. The parent reaps both.
The architecture re-exec control intercepts its native exec call without
running an i386 loader. Mapping and image-validation boundaries are controlled, so these tests
do not establish Mach-O acceptance or code-signing enforcement themselves.

The descriptor-handoff revision recorded **88 passing checks** (60
startup/protocol and 28 native image checks), normally and with ASan/UBSan on
native x86_64 GCC 14.2.0. The protocol-3 continuation passes **89 checks** (61
startup/protocol and 28 native image checks) in the ordinary local build; its
additional check explicitly rejects an older version-2 carrier. No loader
production body changed for this version increment; the shared matched-runtime
header selects the new version. New controls include canonical
descriptor bounds, duplicate/unbound carriers, actual source FD zero, closed,
writable, `O_PATH` and nonregular inputs, descriptor reuse, the distinct dyld
route, and mutable source versus sealed snapshot observations. Fatal-exit
controls intercept exit to inspect the boundary, then the fixture closes its
own remaining references; they do not claim that an intercepted exit performed
native process teardown.

LeakSanitizer is disabled in this executor. The exact CMake registration,
`mldr_exec_transition`, passes **1/1** in a focused host configuration. It has a
30-second timeout and rejects `FAIL` or `BLOCKED`; the native retry's pipe wait
is independently bounded and kills/reaps its own child on failure.

The strict fixture compile scopes warning exceptions to existing unused
locals/parameters, signed loop comparisons in the old stack builder, and the
unused generated call-name helper. The new protocol functions and fixture keep
`-Wall -Wextra -Werror`; no production warning setting is changed.

## Post-exec ordinary preservation

Matched protocol 6 and startup contract 3 add an optional ordinary standard-slot
plan to the existing `exec_startup` reply. The trusted startup configuration
enables this operation; a caller cannot request privileged disposition through
the slot fields. Default startup still receives `plan_none` and uses its
existing admission behavior.

| Phase | Native behavior |
|---|---|
| Bind | The predecessor reports its current slots. It rejects and closes any returned plan rights. Its fixed slots are never changed. |
| Admit | After replacement check-in, the loader receives either no plan or an ordinary preservation plan with an exact open mask and one owned right for each open slot. |
| Confirm | After applying the complete plan, the loader sends all three current slots and flags. It requires the same runtime root and a reply without another plan or rights. |

The plan is applied in `admit_selected_startup`, after the actual native exec
has entered the selected loader and after `checkin_process`, before the sealed
guest environment is restored or guest code runs. Linux successful exec
unshares the descriptor table and removes the predecessor's other threads.
The loader additionally saves its native signal mask and blocks all blockable
native signals across observation, Admit, plan validation, installation and
Confirm. It checks both native mask operations and restores the saved mask.
These guarantees describe this loader path; the operation does not independently
attest native exec or grant restricted-startup authority.
See the public [Linux exec contract](https://man7.org/linux/man-pages/man2/execve.2.html)
and [native signal-mask contract](https://man7.org/linux/man-pages/man2/sigprocmask.2.html).

Open-mask bits must match the loader's complete pre-request fixed-slot sample,
and preserved post-exec aliases must have CLOEXEC clear. The returned rights
refer to the same open descriptions retained by the exact Server attempt.
They preserve offsets and file-status flags without reopening a pathname.
Native metadata and status comparisons reject mismatched objects; those
comparisons do not by themselves prove open-description identity.

The shared `dserver_native_standard_install_owned` helper consumes all incoming
owners, relocates them above slot 2, and validates every input before the first
`dup2`. This matters when SCM_RIGHTS initially lands in a closed standard slot.
All incoming aliases close before any destination is replaced. The loader then
checks every open and closed slot, including the complement of the plan mask,
and requests Confirm. The independent supervisor's second observation remains
distinct from Admit and does not increment memory capture counts.

Any preparation, installation, confirmation or mask-restoration error returns
to the existing terminal startup failure path. A partially applied multi-slot
plan never resumes the predecessor or enters the guest. The environment remains
sealed until the complete operation succeeds. Server completion separately
requires the immutable plan and its accepted confirmation; temporary endpoint
references retire with the attempt before successful completion returns.

The current local actual-body runner passes **65 startup checks, 32 image
checks and 44 standard-descriptor checks**. The descriptor controls use real
native pipes, regular files, SCM_RIGHTS and the shared production installer.
They cover all eight open/closed layouts, low-number incoming rights, complete
validation before installation, preserved file offset/status, pipe EOF after
success and refusal, negative/malformed confirmation, and saved signal-mask
restoration. RPC/observer responses are controlled boundaries. A separate
actual setup control verifies that a negative admission result terminates
before completion or guest entry. These are host controls, not a VM run,
restricted credential transition, selected fork or sudo qualification.

### Descriptor-handoff baseline

Baseline root `9bddae118f8ec2d9c0a688dcd55ff19117bd591a` runs **87 controls with
37 failures**: 60 startup/protocol controls with 14 failures and 27 native image
controls with 23 failures. One direct assertion of the newly added source slot
is unavailable on that original `loader.h`. The historical source still
reopens the pathname, ignores the image carrier and does not send the image
descriptor to check-in. This comparison compiles unchanged historical bodies
against the proposed shared version-2 contract, with signature-only adapters
adding `-1` image inputs to the old RPC calls; it is not an old complete runtime.

```sh
baseline_status=0
python3 -B tests/mldr/run-exec-transition.py \
    --baseline 9bddae118f8ec2d9c0a688dcd55ff19117bd591a || baseline_status=$?
test "$baseline_status" -ne 0
```

### Preserved protocol-1 evidence

The original protocol-1 fixture passed **43 checks**. Its baseline root
`a7d32c74d7b7aa046b1eb95e134cb9395af7edb9` executed **36 controls with 20
failures**. That loader does not parse/negotiate the carrier,
identify replacement check-in or call completion, and the independent native
environment array exposes the old string-compaction problem. The seven direct
tests of the new registration helper cannot run on that baseline because the
helper does not exist. The baseline retains its original `loader.h` and all
function bodies; only its old two-argument Checkout calls receive a signature
adapter supplying the newly appended null output pointers.

Reproduce that original comparison with the pinned original fixture and shared
protocol, without moving either checkout. The selected files are staged in a
private temporary directory; `GIT_DIR` is used only for the final read-only
historical source reads:

```sh
loader_history_root=$(mktemp -d)
loader_current_git_dir=$(git rev-parse --absolute-git-dir)
git archive 9bddae118f8ec2d9c0a688dcd55ff19117bd591a \
    tests/mldr/exec_transition.c tests/mldr/run-exec-transition.py \
    src/startup/mldr/mldr.c src/startup/mldr/loader.h src/startup/mldr/stack.c \
    src/startup/mldr/elfcalls/threads.c src/startup/mldr/elfcalls/elfcalls.h \
    src/include/darling-config.h.in | tar -x -C "$loader_history_root"
mkdir -p "$loader_history_root/src/external/darlingserver"
git -C src/external/darlingserver archive 041e85eda5c74ab7b118fa02dff29ac53eaa8e84 \
    include/darlingserver scripts/generate-rpc-wrappers.py | \
    tar -x -C "$loader_history_root/src/external/darlingserver"
python3 -B "$loader_history_root/tests/mldr/run-exec-transition.py" \
    --source-root "$loader_history_root"
baseline_status=0
GIT_DIR="$loader_current_git_dir" \
python3 -B "$loader_history_root/tests/mldr/run-exec-transition.py" \
    --source-root "$loader_history_root" \
    --baseline a7d32c74d7b7aa046b1eb95e134cb9395af7edb9 || baseline_status=$?
test "$baseline_status" -ne 0
rm -rf -- "$loader_history_root"
```

These are native component controls. They do not supply the full guest exec
transaction witness, complete privileged-entry qualification, source-image
ownership authority, actual fork-boundary inheritance or the unresolved paired
setter contract. Full source/install and exact composed runtime evidence remain
required.

## Provenance

The implementation uses the existing Darling loader and the reviewed internal
server protocol, with ordinary native environment, descriptor and exec
interfaces. The fixture executes this project's own complete source bodies and
uses original inert input strings. No external implementation, restricted Apple
material, binary inspection, application-specific branch or undocumented
credential rule was used.
