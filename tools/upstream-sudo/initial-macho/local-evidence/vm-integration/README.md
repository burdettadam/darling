# Optional initial Mach-O VM integration: focused local evidence

This stream changes only the four Composefs VM/authority modules, their focused
contract suite, and the minimal optional observation timeout in the shared native
namespace wrapper. The source manifest names those six files. No commit, push,
VM launch or broad historical audit was performed by this agent.

## Local results

- Existing profile controls after integration: 27 tests, 26 passed, one existing
  skip for the local host's non-root-owned runtime loader mapping.
- Initial schema/result/runtime controls: 34 tests, 33 passed, the same skip.
- Added optional built-fixture/receipt mutation and timeout controls: final
  36 tests, 35 passed, the same skip, zero failures.
- All six owned Python files parse; the scoped diff check exits zero.

The host runtime skip remains visible. A hosted environment with the required
root-owned native libraries should execute all 36 controls. Controlled manifest
and namespace primitives in unit tests are packaging/forwarding evidence only;
no initial Mach-O execution is inferred from them.

## Fixed integration contract

The optional --initial-macho-build profile requires authority and actual Server
startup, uses input format5 and its own workflow/ref guard, and adds deterministic
source membership without altering historical format1/3/4 membership. Its payload
is fixed at /opt/initial-macho. Contract helpers own fresh-tree copies, exact
receipt/member hashes and runtime symlink closure. Host ldd uses the separately
bound unchanged loader returned by contract.runtime_loader; guest execution uses
the patched loader carried in the validated runtime tree.

Both source snapshots select the optional native closure. Before and after the
VM, validation joins the optional receipt to the base native build/inventory and
rehashes both built and packaged initial fixture binaries. The existing two-bin
Server binding is preserved. The actual namespace invokes fixture.run_cases and
retains the complete compact nested result. Native/guest/host promotion requires
validated outcomes, exact binding, unchanged inputs and completed cleanup;
unrequested or contradictory initial-image claims are refused. General guest,
public file, managed-exec, fork/exec, launchd, production and sudo qualification
are not promoted by this integration.

## Explicit investigation ceilings

Historical namespace/native/controller/QEMU/watch values remain
95/180/190/360/370 seconds. The optional profile adds three 240-second case
budgets: actor phases20+35+45+15, six probe calls at20 each, and a5-second
retirement retry window. Its ceilings are815/900/910/1080/1090 seconds.
The shared namespace parameter validates integer1..900 before native resources.
The existing256KiB transport and250KiB authority result cap remain unchanged.
These are bounded failure-path investigation ceilings, not production timing.

The bootstrap workflow owner coordinates its outer job budget and the core
builder/fixture/recovery implementation. Those files are outside this source
manifest and must be joined before executing the profile.

## Focused command

```sh
python3 -B tools/upstream-sudo/composefs-backing/test-vm-contract.py -v
```

Attempt logs and adjacent metadata preserve commands, exits and hashes. The
final metadata also binds all six owned source files.

The final authoritative run is optional-profile-derived-count-final: 36 tests,
35 passed, one existing runtime-owner skip, zero failures. Optional fixture
shared sources are derived from the recorded production source count minus its
main, and the control uses production41/shared40 to reject a historical literal.
Earlier final-named attempts remain preserved without relabeling their bytes.
