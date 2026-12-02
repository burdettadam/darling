# Ordinary account and account-only PAM contracts

This suite observes the existing Libinfo → OpenDirectory → PAM account path
from an ordinary guest process. It does not change an account provider, install
process groups, authenticate a password, acquire credentials, or open a session.
It is separate from the privileged PAM and unchanged-sudo suites.

## Cases and boundaries

Every case first requires the four real/effective user/group IDs to match the
expected nonzero caller IDs. It captures the installed process group list before
the operation and requires all four IDs and that complete group list to remain
unchanged afterward. `installed-groups.c` deliberately compiles without Darwin's
unlimited-getgroups extension: directory membership discovery and the installed
process group list are different observations.

| CTest case | Actual interfaces and assertions |
| --- | --- |
| `guest-accounts.lookup` | Reentrant passwd lookups by name and UID plus bounded enumeration agree on the three staged users' public names, IDs, homes and shells. The reserved absent name and UID return no record. |
| `guest-accounts.groups` | Reentrant group lookups and bounded enumeration agree on the staged group and its three explicit members. `getgrouplist` de-duplicates the same supplied base group, then independently discovers fixture membership in addition to a distinct supplied base group. |
| `guest-accounts.opendirectory` | Real local and search nodes resolve the same users, numeric UID queries and group membership, with public attributes consistent with Libinfo. The reserved absent user has no directory record. |
| `guest-accounts.pam-same-user` | Resolve the actual current UID, round-trip its name, then run `pam_start`, `pam_set_item(PAM_RUSER)`, `pam_acct_mgmt` and `pam_end` for that exact established caller. Require `PAM_SUCCESS`. |
| `guest-accounts.pam-denied-shell` | First complete a successful account-only transaction for the valid fixture user; then require `PAM_PERM_DENIED` for its `/usr/bin/false` sibling. |
| `guest-accounts.pam-unknown` | First complete the same successful positive control; then require `PAM_USER_UNKNOWN` for the reserved absent fixture account. |

The account cases use the installed real service and its real
`pam_opendirectory` account module. The conversation refuses every authentication
prompt; setup, backend, conversation, identity or teardown errors fail the case.
Callback failures are counted through teardown even if a module ignores the
callback return value and produces an otherwise expected account status.
Negative cases cannot pass because a module or service is unavailable. The
fixture never reads or prints the passwd password field. This lane does not
claim lockout, expiry, password acceptance, credential installation, session
accounting, privileged execution, or the complete `login -f` application path.
It does not claim cache freshness after a database change during a running
prefix; provisioning precedes the tested startup.

`getgrouplist` includes its supplied base GID even when membership discovery
returns no groups. That inclusion alone is not directory evidence. The second
query supplies GID 1 (or 2 if the fixture GID were 1), which cannot equal the
fixture GID or overflow, and requires both IDs exactly once in either order.
It does not install the supplied base group or change process credentials.

## Build and integration

`run-direct-contracts.sh` compiles all three real source units using the matching
source SDK, links `CoreFoundation`, `OpenDirectory` and `pam`, signs the image,
and installs it as mode `0755` at:

```
/opt/darling-account-contracts/account-contract
```

The existing stopped-prefix account transaction provisions the disposable
records and real service. The new lane requires that transaction and its own
compilation to succeed. It needs no set-ID fixture entry. Its evidence still
requires the unchanged before/after PAM input closure, including this exact
entry image, and successful direct-phase cleanup. Guest ownership qualification
remains a separate gate; this suite cannot satisfy it.

The runner writes `results/account-fixture-build.status`,
`results/account-contracts.status`, and
`account-contracts/results/ctest.xml` under the candidate work directory.
Its six cases are independently recorded even when privileged entry fails.

Standalone CMake registration requires `GUEST_RUNNER`, `ACCOUNT_GUEST_BINARY`,
`ACCOUNT_CALLER_UID`, `ACCOUNT_CALLER_GID`, `ACCOUNT_FIXTURE_USER`,
`ACCOUNT_FIXTURE_UID`, `ACCOUNT_FIXTURE_GID`, `ACCOUNT_UNKNOWN_UID`, and
`PAM_SERVICE`. The binary accepts those values in this order:

```
account-contract CASE SERVICE FIXTURE_USER UID GID UNKNOWN_UID CALLER_UID CALLER_GID
```

The direct integration uses `darling-sudo-test-auth`, UIDs 60010–60012, group
60020 and reserved absent UID 60013. It obtains expected caller IDs from the
ordinary host launcher user and validates them inside every guest case. Caller
and fixture IDs must be nonzero. No caller credential mutation is attempted.

## Recorded guest execution

The [seventh candidate](../SEVENTH-CANDIDATE-RESULTS.md),
`66609f4fc45a792dd277f3e18e2d0a2d782f012e`, compiled and signed the real three-source
fixture and passed all six cases with **150 checks and zero failures**. Its
ordinary-account acceptance gate passed with unchanged before/after input
receipts and completed cleanup. The report records the exact image/receipt
hashes and account-only PAM results. Existing privileged ownership, password,
session and sudo-command gates remain independently failed or unqualified.

## Host controls and their limits

```
python3 account-contracts/tests.py /path/to/cmake /path/to/ctest
```

These native controls compile the real account driver and installed-group
observer with a synthetic libc/PAM backend and a control-only directory hook.
They exercise positive and failing result paths, exact status handling,
unchanged credentials/groups, positive prerequisites for rejection cases, and
actual CTest registration/execution. Sentinel password strings must never be
printed. The control backend cannot be selected by the production sources and
is never installed or used as guest evidence.

The controls do **not** compile `account-directory.c` or prove real Libinfo,
OpenDirectory, PAM, source-SDK linking or guest behavior. Those require the real
source-SDK build and the sealed guest results described above.

## Provenance

The fixtures were independently written against public API contracts and the
selected existing project interfaces. No restricted material or copied external
implementation was used, and no backend behavior is changed.

- [Apple's public getgrouplist manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/getgrouplist.3.html)
  describes discovery from group records, distinct from installing process groups.
- [Selected Libinfo](https://github.com/darlinghq/darling-Libinfo/tree/7e923de22d29cc300302a2ec8b6a1c64b8a76014/lookup.subproj)
  provides the existing passwd/group interfaces and their selected return values.
- [The project's local OpenDirectory facade](../../../src/frameworks/OpenDirectory/CFOpenDirectory/src/CFOpenDirectoryLocal.c)
  supplies records through those Libinfo interfaces; its public headers define
  the node, record and query APIs used here.
- [Selected OpenPAM account manual](https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam_acct_mgmt.3)
  defines the account facility separately from authentication.
- [Selected pam_modules](https://github.com/darlinghq/darling-pam_modules/tree/241bbee0da845d1dfebc747b16a62aaed22f165b)
  supplies the existing `pam_opendirectory` account path and its absent-user and
  denied-shell results. Existing `ODRecordAuthenticationAllowed` behavior does
  not establish a general account-policy or expiry implementation.
