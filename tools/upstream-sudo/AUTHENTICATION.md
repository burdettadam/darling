# Guest PAM acceptance

`pam-contracts/pam-contract.c` is an opt-in regression for a disposable guest
account. It calls public PAM APIs directly, without using Darling's existing
sudo shim. It adds no authentication implementation, service profile or account.
The separate [account preparation fixture](pam-contracts/ACCOUNT-FIXTURE.md)
can stage disposable account files and an explicit real PAM service for later
installation. No successful guest execution is claimed by either fixture.

## Current source evidence

The reviewed inputs are Darling
`285b513a8c7650d8d665d2f9b29ac850c92f36cc`, OpenPAM
`8362545bac04032fcf59287cd66e6f4662a3692b` and its nested pam_modules
`241bbee0da845d1dfebc747b16a62aaed22f165b`.

- OpenPAM's [build and installation rules][openpam-build] install the base
  `pam.d` directory. Its only service file is [other][other], whose auth,
  account, password and session stacks deny access. The nested module build
  installs some other service profiles, but [its installation rules][modules-build]
  do not install a `sudo` profile. Installing libpam alone therefore does not
  supply a working sudo authentication policy.
- The existing [pam_opendirectory module][od-module] already obtains a password
  through PAM's conversation and calls `ODRecordVerifyPassword`. Its account
  operation also depends on account lookup, home/shell checks and directory
  account information. Its build links Foundation, OpenDirectory,
  ConfigurationProfiles and Objective-C support. Those dependencies must load
  in the matched guest runtime.
- Darling's existing [local OpenDirectory backend][od-local] implements
  `ODRecordVerifyPassword` through Libinfo's `getpwnam_r` and the existing
  `crypt` interface. It needs an accessible, usable account hash; a missing,
  locked-marker or unavailable hash cannot authenticate. Reuse this path rather
  than adding a second password verifier to PAM. The same backend does not
  implement stored account policies: its `ODRecordAuthenticationAllowed`
  currently accepts a valid user record. This is not proof that locked or
  expired account policy is supported.
- The selected Libinfo file backend reads `master.passwd` for an effective-root
  caller. `pam-contracts/prepare-account.py` now prepares private guest-only
  account files and a compatible hash through the existing `crypt` API. It
  preserves the original files for restoration and does not install them.
  Installing that stage with correct guest ownership and entering through a
  validated privilege path remain prerequisites. A source implementation of
  password verification does not establish that the guest can obtain its data.

The module can translate failures obtaining a password into `PAM_AUTH_ERR`, and
some directory failures can also become authentication errors. The regression
therefore requires a successful transaction and a wrong-password transaction
for the same account, and independently tracks conversation errors. A denied
request by itself is insufficient evidence of a working password backend.

## Required fixture and runtime

Use a clean disposable prefix and matching source-built Darling installation,
including libpam, the selected PAM modules and their complete dependencies.
Record the source pins and installed images with the integration build receipt.
Do not run this test concurrently with another prefix owner.

Before registering the test, provide all of the following:

1. A guest-only, ordinary non-root account named `darling-sudo-test-NAME`, with
   valid UID/GID, home, shell and a disposable password available to the selected
   authentication backend through its normal interface. Never use a real host
   account, host password, host shadow database or reused personal password.
2. An explicitly installed and reviewed guest PAM service, normally `sudo`,
   with working auth, account, credential and session operations. This patch
   provides a separate opt-in `darling-sudo-test` profile for the extended PTY
   fixture; that profile is not a normal sudo service policy. Do not use `pam_permit`, `nullok`,
   skip account checks, or edit `other` to make the regression pass. Record the
   exact service profile and module hashes with the runtime results.
3. A normal guest execution path with the privileges required by that service.
   Do not use the fake sudo bootstrap to establish success, and do not run
   Darling as native root. Credential/exec activation is a separate dependency;
   this test neither supplies nor validates that privilege transition.
4. Two distinct, nonempty password fixture files inside the disposable guest
   filesystem, one correct and one incorrect. Both must be regular files with
   no group/other access, such as mode `0600`. Each contains one password of at
   most `PAM_MAX_RESP_SIZE - 1` bytes, optionally followed by one newline, with no
   embedded NUL, CR or newline. The program refuses final-component symlinks.
   Password contents stay out of command arguments, environment and logs.

The current deny-all fallback must fail this regression. Missing prerequisites
are blockers to running it, not expected-success skips. Remove fixture secrets
and the disposable prefix from the host after the owned runtime is stopped.

## Covered contract

| Transaction | Required result |
|---|---|
| Correct password | Start, set requesting user, authenticate, confirm `PAM_USER`, check account, establish credentials, open session, close session, delete credentials and end all succeed. |
| Wrong password, same account/service | Password conversation runs without error, authentication returns exactly `PAM_AUTH_ERR`, and transaction teardown succeeds. No credentials or session are established. |
| Missing module, broken backend, bad conversation or cleanup error | Test fails; these are never counted as a successful password denial. |
| Success without requesting a password, or changing the authenticated account | Test fails. |
| `--fixture-accounts`: locked password and unknown name | Authentication returns exactly `PAM_AUTH_ERR` and `PAM_USER_UNKNOWN`, respectively, after a successful password conversation. Neither establishes credentials. |
| `--fixture-accounts`: denied shell | Correct-password authentication succeeds, then the existing account check returns `PAM_PERM_DENIED`. No credentials or session are established. |
| `--utmpx-session`: real session accounting | A real PTY supplies `PAM_TTY`; the opened session must record this user and process. Cleanup restores any previous active entry or leaves a corresponding dead-process record. |

Authentication uses `PAM_DISALLOW_NULL_AUTHTOK`. The conversation allocates the
response array and strings as specified by [pam_conv][conv], leaves informational
responses empty and releases its allocations on failure. PAM owns successful
responses. The fixture callback answers echo-off prompts with the password and
echo-on prompts with the username; it is a bounded password-authentication test,
not an interactive or multi-factor conversation. Module-supplied message text is
not echoed into logs. Original password buffers and failed callback replies are
cleared before release; PAM manages the lifetime of successful replies.

The ordering follows the public [authentication][authenticate], [account][account],
[credential][credentials], [session][session] and [teardown][end] contracts.
Cleanup is attempted even after partial credential/session setup. Every API
failure remains a failed assertion, including when later cleanup succeeds.
The status passed to `pam_end` retains the operation that ended the transaction;
successful credential or session cleanup does not replace it.

This is necessary coverage for replacing sudo, but it does not demonstrate sudo
policy decisions, command execution, supplementary groups, host isolation,
expired/disabled directory policies, password changes, or interactive and
multi-factor authentication. Those require separate cases and real guest runs.
Unchanged upstream sudo must still pass its authenticated allowed-command and
forbidden-command integration tests.

The optional account matrix and utmpx checks require real UID nonzero and
effective UID zero at entry. They reject ordinary unprivileged entry and a
root-to-root bootstrap. This prerequisite assertion is not qualification of the
underlying guest set-ID implementation. A marker identifies which optional
checks were requested; the default two-transaction invocation does not claim
the extended coverage.

## Build and CTest

Build the program with the integration recipe's existing Darling cross compiler
against the matching SDK and installed guest libraries, then ad-hoc-sign it
using that build's native signer. For example, with `DARLING_SRC`,
`DARLING_PREFIX`, `BUILD_DIR` and `SIGNER` already prepared by the integration
recipe, and `pam_work` an existing out-of-source output directory:

```sh
"$DARLING_SRC/tools/upstream-sudo/darling-clang" \
  -std=c11 -Wall -Wextra -Werror \
  "$DARLING_SRC/tools/upstream-sudo/pam-contracts/pam-contract.c" \
  -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" \
  -lpam -lutil -o "$pam_work/pam-contract"
"$SIGNER" "$pam_work/pam-contract"
```

The integration recipe supplies the linker wrapper in `BUILD_DIR/toolchain`;
do not substitute host libpam. Stage the signed image at a guest path such as
`/opt/darling-pam-contracts/pam-contract` through the normal installation path.
This standalone CMake project registers already-built programs and supplied
fixtures. It does not modify the main Darling build or provision a service:

```sh
cmake -S tools/upstream-sudo/pam-contracts -B "$pam_work/ctest" \
  -DGUEST_RUNNER="$DARLING_SRC/tools/upstream-sudo/contracts/run-contract.sh;darling" \
  -DPAM_GUEST_BINARY=/opt/darling-pam-contracts/pam-contract \
  -DPAM_SERVICE=sudo \
  -DPAM_FIXTURE_USER=darling-sudo-test-password \
  -DPAM_CORRECT_PASSWORD_FILE=/opt/darling-pam-contracts/correct-password \
  -DPAM_WRONG_PASSWORD_FILE=/opt/darling-pam-contracts/wrong-password
(cd "$pam_work/ctest" && ctest -N)
(cd "$pam_work/ctest" && ctest --output-on-failure)
```

`GUEST_RUNNER` is mandatory and is a semicolon-separated command prefix. In the
combined integration branch, reuse `contracts/run-contract.sh`: it applies a
bounded guest timeout, disconnects stdin and checks both launcher and guest exit
status. An equivalent explicit runner must preserve those guarantees. Startup,
shutdown, survivor checks and fixture cleanup belong to the caller. CTest runs
the case serially, requires its final zero-failure marker and rejects `FAIL:`
output; there is no `WILL_FAIL` inversion. Host compilation, mock control-flow
tests and CTest discovery do not establish guest PAM functionality.

For the staged `darling-sudo-test` profile, also set
`-DPAM_FIXTURE_ACCOUNTS=ON -DPAM_UTMPX_SESSION=ON` and select that service.
Those switches append the corresponding driver flags and require them in the
final marker. See [ACCOUNT-FIXTURE.md](pam-contracts/ACCOUNT-FIXTURE.md) for
account names, installation prerequisites, actual accounting observations and
restoration. The `pam_uwtmp` profile requires a terminal and does not qualify
nonterminal sudo sessions.

## Fixture-driver controls

`python3 tools/upstream-sudo/pam-contracts/tests.py` compiles the fixture against
an explicitly marked, test-only interface and a deterministic stand-in. It does
not call host PAM, authenticate a user or test a guest backend. The 34 controls
exercise both transactions, missing modules, conversation failures, deny-all
behavior, accepting the wrong password, changed account identity, each lifecycle
failure, cleanup, malformed private password inputs, rejected account cases and
observable session cleanup. The extended controls use real host PTYs with
explicit simulated identity queries and in-memory accounting; they never write
the host utmpx database. They reject missing or incorrect accounting, lost prior
entries, wrong entry privileges and unexpected account access. Negative
transactions never establish credentials.

The same appended controls fail against the original published fixture
`80a3e8cd`: a failed credential-establishment call followed by successful cleanup
passes the cleanup status to `pam_end`. The corrected fixture preserves the
transaction status and passes those original 23 controls. The extended controls
are additional fixture checks. `pam-contracts/test-account.py` separately checks
the stage-only preparer, including actual crypt round trips, source preservation,
private modes and collision rejection. This is host evidence only. Actual guest
password authentication, account restrictions, session accounting, provisioning
and sudo integration still need their own recorded guest results.

## Provenance

This independently written test follows public OpenPAM application interfaces
and their bundled manuals, also documented by
[Apple's public PAM reference][apple-authenticate]. Existing Darling sources
identify the current service-installation gap and the backend to reuse; no
module or password-verification implementation is copied into this test. No
restricted Apple source, Apple binary inspection or third-party test fixture
was used. The fixture uses existing PAM, Libc and libutil interfaces; it adds no
third-party dependency.

[openpam-build]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/CMakeLists.txt
[other]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/pam.d/other
[modules-build]: https://github.com/darlinghq/darling-pam_modules/blob/241bbee0da845d1dfebc747b16a62aaed22f165b/CMakeLists.txt
[od-module]: https://github.com/darlinghq/darling-pam_modules/blob/241bbee0da845d1dfebc747b16a62aaed22f165b/modules/pam_opendirectory/pam_opendirectory.m
[od-local]: https://github.com/burdettadam/darling/blob/285b513a8c7650d8d665d2f9b29ac850c92f36cc/src/frameworks/OpenDirectory/CFOpenDirectory/src/CFOpenDirectoryLocal.c
[conv]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam_conv.3
[authenticate]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam_authenticate.3
[account]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam_acct_mgmt.3
[credentials]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam_setcred.3
[session]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam_open_session.3
[end]: https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam_end.3
[apple-authenticate]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/pam_authenticate.3.html
