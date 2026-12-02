# Prefix lifecycle producer

This milestone 1 producer runs **inside `primitives`**, before its immutable
phase seal. It uses a separate disposable prefix under the same experiment and
the exact installed source/runtime cohort. It writes:

- `results/lifecycle.status` and `results/lifecycle-build.status`;
- `lifecycle/results/ctest.xml`, containing exactly `guest-lifecycle.fresh`,
  `.existing`, `.shutdown` and `.no-survivors`;
- `lifecycle/results/observations.json` and the separately sealed command logs.

The ordinary signed guest fixture creates a new exclusive marker, checks real
and effective guest IDs, ownership, mode and bytes, then checks the same marker
after an orderly shutdown and restart. It never runs through guest sudo or a
native-root launcher invocation. The marker is inside the owned disposable
prefix; no host account or password files are read.

Each successful startup has an independent, read-only native observer. It pins
the server's `/proc/PID` directory, checks the installed server executable and
exact prefix, confirms all native user/group IDs remain the ordinary caller,
and reuses `launcherOpenServerMountNs` from the production launcher. The server
must share the observer's user namespace, have a distinct mount namespace, and
that mount namespace must belong to the same user namespace. This distinguishes
the existing Root startup path from Rootless and NonRoot. It does not infer the
launcher mode from `.darling-fsmode` or from an overlay selection.

The observer records the actual prefix filesystem's numeric `f_type` separately.
This observation is not a claim about a FUSE implementation, its version, or
ownership/access behavior. Rootless and NonRoot remain separate unqualified
targets.

Both starts use the existing bounded guest contract wrapper. Both stops use a
30-second `timeout -s KILL` and the existing installed-runtime no-survivor scan.
An unverified stop prevents the second startup. A bounded cleanup retry may
leave the runner clean, but cannot replace the first failure or turn the
lifecycle gate green. The outer primitives runner independently checks for
survivors again before it starts any other guest prefix.

The acceptance ledger recomputes the four outcomes from the ordered events,
requires both independent mode observations and ordinary guest assertions,
checks every command and argument against the installed runtime, candidate
recipe, compiled observer and bound guest identity, verifies command-log
hashes, and binds the report to the current candidate, workflow run/attempt
and verified runtime receipt. Successful JUnit and status files alone cannot
qualify the lifecycle gate.

`tests.py` exercises producer ordering, false-positive rejection, cleanup
failure retention, exact source/runtime binding, and the native contract
fixture. These are host controls only. A new complete public fork candidate
must build and execute the producer before any guest lifecycle pass can be
claimed.

## Provenance

The user-supplied architecture and integration handoff define the lifecycle
cases and Root-with-ordinary-caller scope. The implementation reuses this
repository's launcher namespace checks, guest wrapper and no-survivor scanner.
The fixture uses public file and identity APIs and independently written test
data. No Apple binary inspection, restricted source, private runtime debug
hooks or application-specific behavior was used.
