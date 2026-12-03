# Native image-generation publication control

This is a bounded control for the real production publisher. It does not build
Darling, mount a filesystem, select a generation, replace an installation,
activate guest metadata, or alter a user's prefix. The two stages and generation
store are newly created below one root-owned private `/root` fixture.

The ordinary controller binds every implementation/control/workflow file to the
exact Git commit, records interpreter/tool hashes, and accepts only the fixed
public fork, branch and `ci-approval` workflow. A root-owned native timeout bounds
the helper. The helper copies the real publisher, envelope producer and parser
into their matching protected relative layout, verifies their hashes, and
invokes their actual CLIs with `python3 -I -B`. No native-root observation is
mocked and neither CLI receives a trust override.

The stage uses explicit fixed test declarations with guest owners and modes
that differ from native backing metadata. The real complete-envelope producer
must verify that stage before the production publisher consumes it. These are
complete fixture inputs, not a complete Darling installation or a package proof.

The fixed observations cover native-root entry, code protection, writable-input
refusal, authored metadata, private native projection without native set-ID,
fresh inodes, declared hardlink groups, literal symlinks, and two distinct
published generations. Changing the mutable source must leave the first
generation unchanged; publishing the second must retain the first.

A child drops real/effective/saved UID and GID and supplementary groups, enables
no-new-privileges, closes inherited non-standard descriptors, and installs its
parent-death signal after changing credentials. The parent reads its actual
native credentials/capabilities before releasing its fixed read/write controls.
The actor must receive `EACCES` for both source and published payload paths. The
ordinary production CLI must separately refuse its actual nonzero IDs.

Every CLI child and actor has a bounded protocol and terminal wait. Cleanup
checks the retained root identity and private ownership, inventories only the
bounded fixture, traverses with no-follow descriptors, and verifies removal.
Uncertain cleanup is a failed observation. This routine is a test-fixture cleanup
operation, never a generation garbage collector or migration mechanism.

The single-threaded helper binds each CLI child to its creating process with
`PR_SET_PDEATHSIG` before normal exec, checks that parent identity again, and uses
a separate bounded process group for an ordinary CLI timeout. The ordinary
actor installs the same binding after its credential changes, and binds its own
CLI child before exec. The parent observes actor termination through a Linux
pidfd before its terminal wait. A real ordinary-process regression control kills
the CLI's parent, observes termination through a pidfd, and reaps the child;
the exact first unpublished draft fails that control and the corrected helper
passes. Neither side of that comparison is native-root publication evidence.

Run ordinary controls with:

```sh
python3 -I -B tools/upstream-sudo/image-generation-native/tests.py
```

Their synthetic receipts test refusal logic only. The actual ordinary fixture
check uses the explicitly untrusted publisher entry, keeps its untrusted marker,
and supplies no production-positive observation. The hosted controller separately
requires actual native execution, source/tool stability, every fixed observation,
and cleanup. All runtime, guest, native backing, indexed-overlay, package,
migration and power-loss qualification fields remain false even on success.

The combined workflow runs the FID discriminator as a separate job on a separate
standard runner. The two jobs share only the candidate commit; no publication or
lower/upper backing objects are shared, and one job's success cannot mask the
other's failure. There are no caches, artifact uploads, package installations,
paid resources or upstream communication.

## Provenance

This control follows this repository's existing explicit image-publication
contract and public Python/POSIX/Linux interfaces. The native identity and
filesystem protection decisions remain in the actual publisher. Parent-death
handling follows the public [Linux manual](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html),
including its reset on credential changes. Descriptor-relative file operations,
credential setters and process observation use the public
[Python OS interface](https://docs.python.org/3/library/os.html).
No external implementation code, restricted Apple material or binary inspection
informed this control.
