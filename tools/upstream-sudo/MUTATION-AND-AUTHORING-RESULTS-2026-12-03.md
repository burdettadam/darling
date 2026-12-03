# Retained mutations and installation authoring — 3 December 2026

This composition adds complete retained-path mutation consumers to the internal
filesystem component and explicit metadata for direct tools and framework
resources. **The unchanged-sudo replacement remains NOT_QUALIFIED.**

## Published server unit

Server commit
[`a85ae965e85aa9d0b51a2e7c94090b11b15803a5`](https://github.com/burdettadam/darlingserver/commit/a85ae965e85aa9d0b51a2e7c94090b11b15803a5)
extends the existing retained pathname resolver with create, chmod, chown,
truncate, link, rename and remove operations. It reuses the existing authority's
mutation, namespace accounting and persistent-record machinery. Existing
whole-ancestry entry points retain their prior behavior.

The selected parent remains a retained object, so a cwd or dirfd operation checks
the current permissions on the directories it actually traverses rather than
reopening inaccessible former ancestors. Namespace operations keep the final
name literal. They validate the selected source, selected destination or explicit
destination absence under the same mutation lock; a stale selection refuses
before native mutation. Read-only and sticky-directory rules, native permission
boundaries, unlinked retained objects, and failure poisoning remain enforced.

The ordinary and ASan/UBSan drivers each passed **143/143 controls**. Leak
scanning was disabled for the sanitizer run. Existing authority, pathname and
identity-profile drivers passed **204/204**, **157/157** and **104/104**. The
actual registered new CTest passed **1/1** and executed the same 143 controls.
An independent source and evidence review approved the bounded component.

The first expanded draft passed 137/139: its shared symlink-prefix expansion
budget omitted reserved literal-leaf bytes in both handle profiles. The exact
failed source and logs remain in the evidence. The correction applies the full
budget to each substitution; the expanded and final drivers now pass. An initial
CMake PATH failure is also retained as a setup failure, separately from code
results.

These are internal native host-component observations. Public authenticated
server adapters, descriptor registration, a production volume and guest
execution are not supplied. Production activation still returns `EOPNOTSUPP`.

## Explicit direct-tool metadata

The startup, PlistBuddy, eventmonitor and launchd producers now author twelve
additional installed entries with matching real installation rules and explicit
component ownership. The guest policy is 0:0, executable mode 0755, manual/plist
mode 0644 and directory mode 0755. Host launcher output is outside this policy.
The five shared directories have one named owner rather than repeated claims.

The combined declaration driver passed **50/50 methods**. A real bounded
54-entry stage with seven regular files completed its envelope. The native
source's 0600 mode and caller UID 1000 did not become guest policy: the declared
data mode remained 0644 and guest owner remained 0. Unknown payload, duplicate
and child-only refusal controls remain passing. All five new methods
discriminate the exact predecessor `b8da1e4`, with ten assertion events and no
errors or skipped cases. The initial baseline observer's subtest grouping issue
and its observer-only correction are preserved.

See [the direct-tool policy](../install/direct-tool-metadata-policy.md) for exact
destinations and components. This fixture does not establish normal-image
completeness.

## Framework resource metadata

The framework helper now declares and installs lexical nested resource
directories once within an explicit resource list. Regular resources use guest
0:0/0644; resource directories use 0:0/0755. Configured source symlinks preserve
their literal targets with guest 0:0/0777, including dangling links. Generated
regular resources keep an explicit regular-file contract; a later type or target
change cannot satisfy the original payload declaration.

Global duplicate and ancestor-conflict checks remain strict. Validation precedes
deriving resource parents, and paths are not normalized through the host
filesystem. Both helper installation loops quote resource paths. Current,
noncurrent, separated, component and NO_INSTALL behavior are covered; shared
parent-framework objects remain an explicit authoring gap.

The dedicated real-install driver passed **13/13 methods**, including literal
links, paths with spaces, generated payloads and negative declarations. Against
the exact predecessor helper, eleven methods were unsuccessful and two passed;
the evidence distinguishes eight assertion events and six missing-entry test
KeyErrors from product failures. The first fixture's diagnostic line-wrapping
failure is preserved; only diagnostic whitespace matching changed. Independent
review verified the exact implementation and all indexed evidence.

See [the framework resource contract](../install/framework-resource-metadata.md).
The actual root CTest registration was configured and enumerated separately;
driver execution is bound to the source manifests, not inferred from registration.

## Combined verification and source identity

The new focused composition passed **48/48 drivers** in 68.620 seconds with four
workers. All **1,118 scoped source files** remained unchanged during execution:
243 root, 317 server and 558 XNU. The separate acceptance suite passed **75/75**.
Future complete configurations now require **178 unique host test names** and
the unchanged **35 sudo recipe names per layout** (33 with the two opt-in recipe
tests disabled).

At execution the root HEAD was `b8da1e428ec46a0588d311445be9c7593b5fba38`
with the manifested edits. The server HEAD was its preceding `b78e149` plus the
exact mutation source bytes subsequently published at `a85ae96`. XNU remained
`59c72a5cbc6a9e666aa321ad0177ed15878c06eb`. The later root commit composes those
tested bytes and published server pin. It was not the HEAD during execution.

The [evidence index](local-evidence/mutation-authoring-2026-12-03/index.json)
binds the raw logs, first candidates, exact baseline comparisons, source
manifests, registration fixture and independent reviews. No full Darling build,
guest run, new native-root mount/publication, or hosted CI was executed for this
batch.

## Remaining integration

Normal installation still requires explicit authoring at the remaining library,
framework, external-project and resource producers. Published complete bundles
still need a server consumer tied to the exact retained generation. A managed
production volume needs authenticated selection, backing presentation and all
public operation routes sharing the same authority.

Process default cwd and umask, optional Thread cwd overrides, and managed
descriptor/open-object registration must participate in fork, exec and teardown.
A coherent credential snapshot alone does not authenticate that state. Native
writable descriptors and mmap need a coherent content/set-ID policy. Startup
objects and host/proc/device mounts need explicit treatment.

The last complete guest ledger remains candidate 18: **9 passed / 10 failed /
5 not run**. Independent saved-ID, unchanged sudo, policy/PAM, terminal behavior,
normal delivery and real package lifecycle remain unqualified. The separate
native publisher 18/18 and identity-only FID 27/27 results remain bound to root
`2ca800ab` and separate workers; this host batch does not join them into a runtime.

The libkqueue receipt repair and native StackPool failure-handling drafts remain
held outside the composition after automatic review's recorded rejection.
Protected root refs and the libkqueue pin are unchanged. All publication is on
the user's forks, with no upstream communication.
