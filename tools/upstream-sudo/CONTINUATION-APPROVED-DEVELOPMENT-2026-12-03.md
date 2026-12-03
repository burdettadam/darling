# Approved development continuation — 3 December 2026

**Replacement remains NOT_QUALIFIED.** This is the current continuation after
the user's explicit approval of saved-ID development and delegation of
architecture choice. The [earlier recovered checkpoint](CONTINUATION-2026-12-03.md)
and its historical observations remain available.

## Authorization and published work

The user instructed: “Yes, I approve; continue development. I also approve
saved-id development and delegate architecture choice to your best judgement.
proceed with all remaining work.” Development approval is therefore established.
It is not a passing runtime observation.

| Unit | Published source | Result and scope |
| --- | --- | --- |
| Paired credential and saved-ID rule | Server `f438fce97030a159570f04374c728dbf2ecfd498` | 945 checks across nine sanitizer drivers; independent saved-ID guest gate still required |
| Held ancestor resolution | XNU `5f2258d27228a8e447c15b16fc89395b20019627` | 45 new controls passed; exact baseline has 20 failing assertions; existing path/metadata regressions passed |
| Public paired-ID adapters | XNU `59c72a5cbc6a9e666aa321ad0177ed15878c06eb` | 51 new client checks, 47 existing credential checks, 25 group checks, and three CTests passed |
| Normal package metadata finalization | Root `4f0074c4e1dd1c509c03082c7512d609f0c4ab3d` | 25 finalizer checks, five real temporary-root dpkg trigger controls, and 31 payload regressions passed |
| General kernel work ownership and retirement | Server `b8384ae6cbc60706966b5862264fa66e253b8901` | 16/16 controls in each worker mode; exact baseline has 12 failures; seven focused CTests passed |
| Source-bound development decision and independent guest fixture | Root checkpoint containing this document | 15 decision/input tests, 26 host fixture tests and 75 acceptance tests passed; no guest result supplied |

The matching component branches are `work/sudo-runtime-foundations` in
`burdettadam/darlingserver` and `work/sudo-owner-denial` in
`burdettadam/darling-xnu`. Root composition remains on
`burdettadam/darling:work/sudo-metadata-exec-batch`. All publication remains on
the user's forks. No upstream communication or new full CI run was performed
for these units.

## Saved-ID rule and runtime evidence

The [saved-ID development report](SAVED-ID-DEVELOPMENT-RESULTS-2026-12-03.md)
contains the selected general rule and target limits. Both pair operands use
one server operation and a complete pre-call authorization check. Every
successful pair updates its saved ID to the resulting effective ID. Saved-only
real requests remain conservatively denied. The original native observations
and unresolved review are unchanged; a separate approved decision binds the
new implementation and fixture.

The independent public guest fixture has 18 child cases, strict privileged
entry and image preconditions, deadlines, actual wait-status checks and
case-specific receipts. Its synthetic host model cannot pass the guest CTest.
Acceptance also requires unchanged signed probe bytes and identities before
and after execution, exact component/source inputs, and the separate guest
status/XML. A development approval cannot fill that gate.

## Path and package progress

The resolver now holds each existing ancestor, symlink and final object during
walking. Relative cwd/dirfd inputs are duplicated before obtaining a display
name. Case lookup and link reads operate through held objects. The returned
final object is transferred without reopening its path. This is object-lifetime
and race behavior, not atomic namespace traversal or a complete filesystem
authority. Path-only creation remains separate.

The [package report](PACKAGE-METADATA-RESULTS-2026-12-03.md) closes the earlier
normal-install metadata production gap. Ordinary Debian configuration and
triggers finalize the exact installed declaration set and payload bytes.
Non-await triggers settle native-only updates without leaving core pending;
the earlier awaiting-trigger failure is retained. Failure invalidation and
remove/purge cleanup remain bounded to known owned records. The finalizer
does not manufacture undeclared UID/GID/mode authority.

The debhelper staging check could not execute because debhelper is unavailable
locally. The real dpkg controls use temporary roots/databases and the actual
hooks with a shutdown stand-in. They do not establish target dependency
installation, guest startup, native protection, or full package migration and
rollback. The lifecycle plan remains `NOT_EXECUTED` with qualification false.

## Reviewed concurrency corrections

The [server ownership record](https://github.com/burdettadam/darlingserver/blob/b8384ae6cbc60706966b5862264fa66e253b8901/tests/kernel-async-ownership.md)
documents strong async admission: callback ownership and execution resources
are prepared before native acquisition and acceptance. Runners receive direct
preallocated work slots and retain dependent-job progress. Temporary runners
retire through prepared exact-object cleanup, including an extra native retain.

Independent review found and corrected three additional defects: synchronous
completion could notify a destroyed caller condition variable; returning an
excess stack could allocate while retiring a worker; and a self-reposting
prepared queue could starve ordinary work. Diagnostic formatting and implicit
flush failures also cannot interrupt the reviewed cleanup paths. Production
StackPool, logging and queue controls supplement the async fixture's explicit
stand-ins. Historical failures and the first incomplete CMake attempt remain
in the [evidence index](local-evidence/kernel-async-2026-12-03/index.json).

At this checkpoint the next source units are prepared fork-snapshot release
and ordinary Thread/Process primary-resource release. Native StackPool failure
cleanup was subsequently stopped by automatic review as recorded below. Those
are not claimed by the published async result. Kernel bootstrap and broader
channel-notification teardown also remain separate.

## Current qualification and remaining work

Future complete compositions require **162 unique host test names** and
**35 unique sudo recipe names per layout**. The two opt-in recipe input/build
tests are disabled in a standalone configuration, so it lists 33 names.
These requirements do not claim a new complete run.

The last full guest result remains [candidate 18](EIGHTEENTH-CANDIDATE-RESULTS.md),
root `092e31bc8e46d751a4eddfbeb335c1da5c266bf7`, run `47006150795:1`, job
`143911697024`: **9 passed / 10 failed / 5 not run — NOT_QUALIFIED**.
Early registration remains distinct from managed-exec completion.

The complete filesystem authority still needs one coherent implementation
across explicit installed ownership, ancestor search, query, access/open,
mutations, namespace/creation, alias identity, ordinary copy-up and restart.
Native ownership or a stat-only remapping cannot supply that contract.
Actual fork-boundary activation, independent exec completion, unchanged sudo,
policy/PAM, command/terminal controls, normal-path delivery, and real package
fresh install/upgrade/removal/rollback still require their own observations.

## Automatic review boundary and protected refs

After the user's approval, automatic approval review again rejected the
libkqueue process-event receipt repair with the stated reason **“flagged for
possible cybersecurity risk.”** Its isolated draft and rejection receipt are
preserved outside the composition. It was not retried, redirected or published.
The libkqueue component remains at
`472cd5020841035546d6658fb713c6dc8e30811d`.

Automatic approval review also stopped the distinct native StackPool
failure-handling follow-on with the same stated reason. Its partial source and
test changes were preserved outside the composition, and its five affected
files were restored to the verified published `b8384ae` bytes. The already
reviewed cache-capacity fix remains published; native mapping/guard failures,
partial-prefill unwind and pool destruction are not claimed as completed. No
rephrased or redirected retry of the stopped unit was attempted.

The earlier ancestor-resolution pause is superseded by this user's explicit
continuation approval and the now-published reviewed XNU unit. That does not
override the subsequent separate libkqueue automatic-review rejection.

Protected root refs remain unchanged:

| Ref | Required preserved commit |
| --- | --- |
| `integration/sudo-replacement` | `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` |
| `fix/sudo-command-listing-path-iteration` / PR #2831 | `e90c7efd507719a14f83a31f6870991bb04a01ad` |

Continue using coherent commits and short local checks. Any justified hosted
execution must use the existing `ci-approval` environment and standard public
GitHub-hosted runners, without paid resources, caches or artifact uploads.
