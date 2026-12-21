# Published generation and installation policy — 3 December 2026

This composition joins the actual development image publisher to a retained,
read-only filesystem authority and adds explicit installation policy for shared
libraries and shared framework objects. **The unchanged-sudo replacement remains
NOT_QUALIFIED.**

## Published generation consumer

Server commit
[`72313679a4577ad48d40ca9fcd19a45e1035b99c`](https://github.com/burdettadam/darlingserver/commit/72313679a4577ad48d40ca9fcd19a45e1035b99c)
adds `PublishedGeneration::readDevelopmentAt()` and
`FilesystemAuthority::seedDevelopmentGeneration()`. The reader consumes the
existing Python publisher's exact format-1 output, including the complete
container, input envelope, declaration catalogs, payload hashes, physical
namespace, literal symlinks and explicit regular alias groups. Unknown or
duplicate fields, incomplete ancestry, extra objects, conflicting aliases and
out-of-bound inputs refuse. The declaration parser is shared with the existing
metadata reader without weakening its schema.

The reader retains the actual input objects and verifies their named identities,
mount, native owners, private backing modes and content. Its expected generation
identifier is explicit. The publisher's 32 lowercase hexadecimal characters
become the existing record format's 32 ASCII generation bytes; volume identity,
native handle profile and the exact manifest digest remain separate inputs or
bindings. Production marker strings cannot enter the development route. Actual
equal, nonzero native real/effective/saved UID and GID are required.

The fresh constructor has no alternate tree parameter. It uses the input's
retained root, compares the complete captured object graph, fixes authority
policy to read-only, and retains the input through close. Export and IdentityOnly
remain explicit native key domains. The authority's tighter 1,024-object and
4,096-edge bounds are checked before admission; the publisher's larger bounds
do not silently produce a partial authority.

Revalidation occurs at capture, explicit revalidation, construction, and before
and after record publication and close. An initial post-publication failure
returns no authority and retains an active checkpoint. After clean record
replacement, a failure poisons the instance and reports
`IndeterminateAfterRename`, retaining the replaced record.

Independent review found that an allocation exception in the new post-close
verification could previously leave the status at `FailedBeforeRename`. The
correction records the completed replacement before entering that allocating
verification. The preserved old candidate passes five of the new control's six
assertions and fails precisely the close-status assertion. The corrected control
observes actual replacement, injects the next allocation failure, and confirms
`ENOMEM`, poisoning, truthful status, the retained clean snapshot, and unchanged
generation input. Both the initial changes-required review and final approval
remain in the evidence.

The actual registered CTest passed **1/1**, executing **44 Python cases and 73
compiled assertions**. The same joined publisher/reader/authority controls
passed under **ASan/UBSan**, with leak scanning disabled. The earlier frozen
candidate's 43/67 results are preserved as earlier observations. Shared parser,
authority, pathname, profile and mutation regressions also passed; the combined
run below binds the final composition.

This is an internal, fresh-only development interface. Production activation
still returns `EOPNOTSUPP`. The server target now compiles the required reader,
record, authority and pathname sources, but ordinary startup does not select or
call this constructor. There is no new runtime flag, RPC, native privilege
transition or legacy-prefix admission.

Read-only describes the routes granted by this authority. An ordinary native
owner can still rewrite backing files through another path or open descriptor,
and reads do not continuously hash every payload. Cooperative quiescence is
required; these observations do not establish immutable production backing.
There is no typed generation resume because the persistent records do not yet
store the exact image-manifest binding. The old generic development resume is
not a substitute for that contract. See the
[server interface and limitations](https://github.com/burdettadam/darlingserver/blob/72313679a4577ad48d40ca9fcd19a45e1035b99c/tests/image-generation-authority.md).

## Explicit installed library policy

`darling_install_guest_dylib()` authors one real installed shared-library output
at its actual producer callsite. It requires an explicit target, filename,
physical directory and component. It refuses target kinds or properties that
would imply unmodeled output chains, resources or aliases. A target's existence
or a circular-link first-pass build alone creates no declaration.

The migrated CLI family contains **26 root dylibs from 25 producer files**, the
generated `libdbus.dylib` wrapper, two literal library aliases and four shared
directories: **33 newly authored entries**. `wrap_elf` uses the same helper for
its other selected callers. The directory owners are explicit:

| Physical directory | Component |
| --- | --- |
| `usr/lib` | `core` |
| `usr/lib/system` | `core` |
| `usr/lib/darling` | `core`, including the parent needed by core MIG outputs |
| `usr/lib/native` | `cli_gui_common`, under the existing wrapper selection |

Libraries and directories have guest policy 0:0/0755; literal aliases have
0:0/0777. The native installation mode for the migrated libraries deliberately
changes from the predecessor fixture's observed 0644 to explicit 0755. Native
ownership stays that of the ordinary installer and supplies no guest identity.
Payload bytes, installed names, component selection and literal alias targets
are checked independently.

Final target properties are checked before copying. Generated, fixed-path guard
scripts handle producers retaining a CMake 3.13 policy baseline, including a
policy reset after the declaration. This fixes the actual directory-end
`CMP0087` behavior found during testing. Installation configuration input never
supplies an include pathname; unknown configurations refuse. Global duplicate
and ancestry checks remain strict.

The dedicated installation driver passed **17/17 methods**, with **44 frozen
inputs unchanged**. Three controls against the exact `8abd51e0` predecessor
produce seven assertion failures for missing declaration/component coverage and
the prior native mode. A private **75-entry** composition containing 27 regular
files passes the complete-image envelope; extra files and altered alias text
refuse. Earlier fixture failures and the real CMake policy failure are retained
with their exact candidate sources. See the
[installed-library contract](../install/installed-library-metadata.md).

## Shared framework ownership and manual framework objects

The parent framework explicitly owns its shared `Versions/<version>/Frameworks`
directory and, for the current version, the literal top-level `Frameworks`
alias. `PARENT_MANAGED` children must match that exact owner, version, physical
root and component. They do not install or declare that parent alias again.
Missing or mismatched owners refuse; global duplicates remain errors.

The nine CoreServices children now use that ownership contract. Core explicitly
owns the normal Frameworks and PrivateFrameworks roots. The manually installed
System framework has explicit directory, Info.plist and literal-alias policy.
CoreServices also owns its system-version directory and two generated plist
outputs. These entries retain their actual installation components and paths.

The dedicated driver passed **14/14 methods**. Its instrumented run executed
**64 actual configure/build/install commands**, with **30 inputs unchanged**.
The actual System installation produced its 11 expected core entries. The
bounded composition using the exact CoreServices producer calls completed a
**93-entry envelope with 18 regular files**, including one shared parent alias.
Its native library stand-ins replace the Mach-O compile/link graph; they do not
claim a normal framework build. The exact predecessor has the expected owner
validation failures and installs the shared alias repeatedly. The predecessor
System graph lacks the required catalog. See the
[framework ownership contract](../install/framework-install-ownership.md).

## Combined verification and source identity

The final focused composition passed **51/51 drivers in 82.199 seconds**, using
four workers. All **1,179 scoped source files** were unchanged throughout:
298 root files, 323 server files and 558 XNU files.
The separate acceptance suite passed **76/76 controls**, including the new
profile, compiler-path and sanitizer-selection integration control; all four
integration files remained unchanged during that run.

At execution, root HEAD was
`8abd51e0f474023d78476c03df3f203709f35a96` with the recorded root edits. Server
HEAD was the already-published `72313679a4577ad48d40ca9fcd19a45e1035b99c`; XNU
remained `59c72a5cbc6a9e666aa321ad0177ed15878c06eb`. The subsequent root commit
composes those tested source bytes and the published server pin. It was not
the root HEAD during that run.

The two new root CTest names and the server-owned generation CTest have one
registration each. The focused runner now includes 51 unique driver names;
future complete configurations require **181 unique host test names**, including
53 component names. The existing **35 sudo recipe names per layout** remain
required, with 33 listed when the two opt-in recipe cases are disabled.

The [evidence index](local-evidence/generation-and-installation-2026-12-03/index.json)
binds the raw logs, initial and corrected candidates, exact predecessor
comparisons, source manifests, registration proof and independent reviews.
No new hosted CI or guest execution is claimed by this composition.

## Normal build recovery and remaining integration

The initial missing-source/toolchain assessment in the evidence is historical.
The separate isolated source lane subsequently hydrated **141 exact, clean
repository pins**, supplied the remaining selected SDK header providers, and
successfully configured the real normal CLI graph at `8abd51e0`. Isolated
compiler checks produced native executable code and an x86_64 Mach-O object.
The actual normal graph built `ld64`, `ar`, `ranlib`, `lipo` and `adhoc-sign`.
Those observations belong to the preceding root/server tuple, not this new
composition, and do not constitute a full build or an installed image. The
bounded full CLI build is the next source-specific validation step.

Complete normal installation still needs authoring at remaining root and
external producers, exact namespace completion and the real staged installation
observations. Neither the 75-entry library fixture nor the 93-entry framework
fixture establishes whole-image coverage.

Runtime admission still needs protected generation selection, a bound native
backing arrangement, managed volume lifetime, and authenticated public operation
routes. Process cwd/umask, Thread cwd overrides and retained descriptor identity
must participate in fork, exec and teardown. Writable descriptors and mmap need
coherent content/set-ID handling; host, proc and device mounts need explicit
treatment. A supplied internal credential snapshot does not authenticate those
public operations.

The last complete guest ledger remains candidate 18: **9 passed / 10 failed /
5 not run**. Independent saved-ID execution, unchanged sudo, policy/PAM,
command/terminal behavior, normal delivery and real package lifecycle remain
unqualified. The earlier publisher 18/18 and IdentityOnly FID 27/27 native
results remain bound to `2ca800ab` and separate workers; this development join
does not turn those jobs into a protected mounted guest runtime.

The libkqueue receipt-repair and native StackPool failure-handling drafts remain
held outside this composition after the recorded automatic-review rejections.
The existing cache-capacity fix remains published. Publication is confined to
the user's forks, with no upstream communication or protected-ref changes.
