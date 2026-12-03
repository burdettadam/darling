# Native build dependencies and staged installation — 3 December 2026

This continuation fixes the first failure in the recovered normal CLI build,
makes capability assignment explicitly belong to the final installation, and
authors the eight files in four selected daemon/resource pairs.
**The unchanged-sudo replacement remains NOT_QUALIFIED.**

## Actual normal CLI build and first correction

The isolated source was advanced to root
[`a42a3ddc9310b538eb83234e76d61830bbd91387`](https://github.com/burdettadam/darling/commit/a42a3ddc9310b538eb83234e76d61830bbd91387),
server `72313679a4577ad48d40ca9fcd19a45e1035b99c`, and the unchanged XNU pin
`59c72a5cbc6a9e666aa321ad0177ed15878c06eb`. All 141 hydrated repositories were
checked against their exact pins and clean state. The sparse header providers'
54 retained symlinks were revalidated. This preserves the earlier source/tool
recovery evidence while giving the new build its own source identity.

The actual normal configuration passed in **13.351 seconds**, using CLI, its
system/core dependencies, x86_64, Release, and the isolated Clang 19/CMake 3.31
toolchain. Swift and Metal remained disabled. The first bounded default build
used two jobs and a 3 GiB free-disk reserve. It stopped after **2.828 seconds**
at the first compiler error: the native `bsdln` target could not find
`bsd/string.h`. Its source tuple was unchanged throughout the failed attempt.
No installation or guest execution occurred.

The header was already present in the private libbsd development package. The
target used bare `-lbsd` without the package's include path. Its CMake producer
now links a private `PkgConfig::BSDLN_LIBBSD` imported target inside the existing
non-Android branch. This obtains the native dependency's include and library
usage requirements for `bsdln` only; it adds no global compiler flags or native
headers to guest compilation. This follows CMake's
[imported pkg-config target contract](https://cmake.org/cmake/help/v3.31/module/FindPkgConfig.html).

The exact predecessor verbose target command reproduced the failure. The
corrected **actual normal-build target compiled and linked in 0.869 seconds**.
Its native executable then passed private hard-link and symbolic-link checks.
A before/after semantic comparison of **all 1,210 configured targets** found
only `bsdln` changed. The C source and Android branch condition are unchanged.
No actual Android build is claimed. Independent review verified the source,
predecessor blobs, logs and scope receipts.

This target success is the correction for the first observed failure. It is not
a successful complete CLI build. A subsequent full attempt must bind its own
exact source, configuration, tool and resource observations.

## Capability assignment and packaging stages

The generated installation audit found that the existing shutdown callback
already skips nonempty `DESTDIR`, but FSEvents' capability callback still
requested native capabilities against a staged file. `cmake/setcap.cmake` now
checks the environment at installation time. **Every nonempty `DESTDIR` skips
only that capability invocation.** Later file installations and callbacks still
run. No `return()` exits the enclosing installer.

Empty or unset `DESTDIR` retains the existing final-path invocation, inherited
component selection, and warning-only failure behavior. The configured
executable, capability string and destination are separately quoted literal
arguments. This changes native packaging-stage behavior; it does not supply
guest metadata or qualify capability activation.

The dedicated driver passed **9/9 methods** both in isolation and after
integration. Its instrumented run performed **9 configurations, 2 native
stand-in builds and 20 actual install-script executions**. It uses the exact
FSEvents producer's install/include/capability tail. A recording executable
replaces `setcap`; no real capability change is requested and no installed
daemon runs. The staged control verifies the executable, a later data file and
a later callback marker, while the final prefix remains absent.

The controls cover empty/unset versus false-like nonempty staging paths,
literal arguments, component exclusion, install-time selection, missing tools
and warning-only errors. The exact old helper passes the unstaged control and
fails the staged control by recording a capability request. A first fixture
failure involving CMake's global quoted-prefix handling is preserved; the
corrected fixture separates that generator limitation from the helper's literal
argument contract. Independent review approved the bounded change.

## Four daemon/resource pairs

The actual selected producer sites now declare these eight intended guest
files and state matching native install permissions/components explicitly:

| Component | Executable under `usr/libexec` | Plist under `System/Library/LaunchDaemons` |
| --- | --- | --- |
| `core` | `darling-prefsd` | `org.darlinghq.prefsd.plist` |
| `cli_gui_common` | `runningboardd` | `com.apple.runningboard.plist` |
| `cli_gui_common` | `usernoted` | `com.apple.usernoted.plist` |
| `cli_gui_common` | `mediaremoted` | `com.apple.mediaremoted.plist` |

Intended guest ownership is **0:0**; executable mode is **0755** and plist mode
is **0644**. Existing core declarations remain the sole owners of the shared
ancestors. Native installation modes are unchanged. A separate exact-predecessor
installation observes the same modes even after fixture source modes were
changed to 0600; the ordinary installer remains native owner 1000:1000.

The expanded declaration driver passed **55/55 methods**, with all 50 previous
methods unchanged and all 45 recorded inputs stable. The five additions check
actual private full/component installs, exact executable/plist bytes, plist
program paths, component selection, duplicate refusal, and a complete bounded
50-entry fixture with eight regular files. Unknown files and altered plist bytes
refuse; child-only selection lacks the required core ancestors.

All three discriminating controls fail against exact `a42a3dd` production
inputs. The predecessor's actual fixture has 50 physical entries but only 42
declarations, with precisely these eight files missing. The reviewed
[daemon/resource policy](../install/daemon-resource-metadata.md) documents the
scope. Native stand-ins replace daemon compilation; none is executed.

## Affected composition and evidence

The affected metadata profile passed **12/12 drivers in 34.395 seconds**, with
all **184 scoped root inputs unchanged**. The acceptance suite passed
**76/76 controls**. Native CMake configured and enumerated the new
`setcap_installation_staging` registration with the actual CMake environment,
isolated Python, timeout and failure expression; driver execution is provided
by the separate affected-profile run.

Root HEAD during these runs was `a42a3dd` with the recorded edits. The new root
commit composes those exact tested bytes; it was not HEAD during execution.
The unchanged server/XNU components retain the earlier source-bound **51/51**
combined result in the
[generation/installation report](GENERATION-AND-INSTALLATION-RESULTS-2026-12-03.md).
No new 52-driver complete rerun is claimed for this installation-focused update.

The focused registry now contains **52 names**, and future complete acceptance
requires **182 unique host names**, including 54 component names. The existing
35 sudo recipe names per layout remain unchanged. These inventories are
requirements, not evidence that every full configuration has run.

The [evidence index](local-evidence/normal-cli-build-and-staging-2026-12-03/index.json)
binds the failed full build, source switch, native target correction, private
install controls, exact predecessors, independent reviews and affected-profile
source manifests. The source-bound saved-ID decision for published `a42a3dd`
still records development approval and false runtime/native qualification.

## Remaining work

The next full CLI attempt must establish selected artifact availability before
an ordinary private staged installation can be observed. The generated install
audit is preparatory and explicitly excludes held/restricted unit scripts; it
is not a blanket installation certification. Source-directory install rules and
generated resources still need their actual final namespace measured.

Explicit metadata coverage remains partial, including other root tools and
external producers. An installed tree must meet complete namespace, ancestor,
payload and alias contracts; a native mode or a system-looking pathname cannot
fill an unauthored guest declaration. Image/object bounds also need comparison
with the actual selected namespace. Bounded 50-, 75- and 93-entry fixtures do
not establish whole-image closure.

Protected generation selection, the native backing arrangement, authenticated
public filesystem routes, Process/Thread cwd state, descriptor lifecycle and
exec integration remain requirements for activation. The last complete guest
result is still candidate 18: **9 passed / 10 failed / 5 not run**. Unchanged
sudo, saved-ID guest execution, policy/PAM, terminal behavior, delivery and real
package lifecycle remain unqualified.

The libkqueue receipt repair and native StackPool failure-handling drafts remain
held outside the composition after their recorded automatic-review rejections.
Protected refs and component pins remain preserved. All publication is on the
user's forks, without upstream communication or new hosted CI.
