# Guest paired-ID contracts

This project runs the existing [native fixture](../../darwin-credential-contracts/README.md)
inside Darling through the same guest status-preserving runner as the other
privilege contracts. The source and native observations are recovered unchanged
from fork commit `77c8978a4b657b52b3c5ff4c972e9e1f70461d5f`.

The ordinary launcher must execute the root-owned, mode-6755 image directly.
There is no sudo-shim bootstrap. Missing ownership, set-ID transitions, fixture
setup, any of the 30 cases, the final marker or either process status fails the
CTest. A failure is recorded independently of the other privilege suites.

The fixture asserts the documented real/effective UID and GID operations. Its
saved-ID challenges remain observations, labelled `unreviewed` in every run.
Running the fixture in Darling does not approve an undocumented transition or
qualify the still-separate saved-ID, concurrent mutation and exec contracts.

`run-privilege-contracts.sh` compiles and signs the unchanged fixture, verifies
the staged image and mode, and configures this project with explicit guest paths
and the invoking ordinary UID/GID. See the native README for the public manual
sources and the distinction between assertions and observations.

The [saved-ID contract review](SAVED-ID-REVIEW.md) verifies the existing public
native log against this exact fixture, distinguishes SUSv3 from later POSIX
rules, and records the remaining permission/saved-ID questions. Its optional
source-bound receipt remains unresolved and cannot supply a passing guest gate.
