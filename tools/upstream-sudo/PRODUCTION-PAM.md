# Production sudo PAM policy

The system-layout recipe now owns a production `/etc/pam.d/sudo` configuration.
It stages [pam.d/sudo](pam.d/sudo) after upstream installation, without changing
the pinned sudo source or modifying the installed runtime. The isolated build
keeps its existing behavior. This supplies a real service configuration;
authentication, account decisions, guest ownership and session cleanup still
require actual guest qualification.

## Selected contract

| PAM facility | Required module | Behavior selected by the service |
|---|---|---|
| Authentication | `/usr/lib/pam/pam_opendirectory.so.2` | Verify the caller through the existing OpenDirectory authentication backend. No `nullok` or alternate successful path is configured. |
| Account | `/usr/lib/pam/pam_opendirectory.so.2` | Run the existing account checks without bypassing shell or home validation. |
| Password | `/usr/lib/pam/pam_deny.so.2` | Reject password changes through sudo; no password-management implementation is claimed. |
| Session | `/usr/lib/pam/pam_uwtmp.so.2` | Open and close the existing terminal accounting record through the ordinary utmpx implementation. |

The selected backend uses existing guest account data. The production payload
contains no account, password, hash, special user, fixture name or policy rule
granting sudo access. The disposable account producer remains separate from
this service. The fallback `other` service is not changed. A missing module or
an authentication/account failure is not converted into success by this stack.

The selected `pam_uwtmp` implementation returns `PAM_IGNORE` when `PAM_TTY` is
absent. It then creates no terminal accounting record; OpenPAM ignoring that
module return is not evidence of substantive nonterminal session setup.
For a real terminal, the module updates accounting and closes/restores it.
The ordinary PTY fixture opens a session, then starts a second PAM caller on
the same terminal. A separate observer checks the child PID while the nested
session is active. Closing it must restore the parent's record type, PID, ID,
user and terminal. Closing the outer session must retire its fresh record or
restore any earlier one. This checks accounting without authenticating a user
or changing credentials. This policy does not establish launchd
session switching, resource-limit setup, directory lockout or account-expiration
semantics that the selected backend has not demonstrated.

## Service names follow the generated build

Pinned sudo uses `sudo` for ordinary commands and, by default, login commands.
Only its documented `--with-pam-login` option defines `HAVE_PAM_LOGIN` and selects
`sudo-i`. The current recipe does not enable that option. `pam_policy.py` reads
the generated `config.h`, stages `sudo`, and stages the same reviewed policy as
`sudo-i` only when that macro is enabled. Disabled PAM/session support,
unsupported definitions and occupied destinations fail the staging operation.
Additional administrator-selected service names still require separate review.

No runtime behavior is inferred merely because both files could be supplied.
The system inspector always includes the generated build's selected services;
`--pam-service` can add inspection requirements, but cannot remove them.

## Receipt and dependency binding

The new `pam-policy.json` records the generated configuration digest, the
repository policy source path/digest, selected service names, exact service
bytes and mode `0644`, and the real module paths. `build-configuration.json`
binds that receipt through `pam_policy_sha256`. These receipts explicitly leave
guest execution and authentication unqualified.

`delivery.py inspect` requires that same production policy in the system stage.
It verifies the receipt against the current repository policy and build
configuration, then checks the staged bytes and modes. A service found only in
the installed runtime or a rewritten disposable policy does not satisfy the
production stage requirement. The inspection records `production_pam` along
with the existing `pam_services` and full dependency closure. Module and
framework hashes cover complete files, including universal images.

The source/runtime receipt continues to bind the selected recursive component
revisions, and the system phase seals the resulting inventory. This identifies
the policy and its actual selected libraries; it does not attest successful
loading, account lookup, authentication or utmpx operations. Those remain
separate runtime gates, including unchanged sudo execution at normal paths.

## Provenance and host controls

This configuration was written for Darling from the ordinary PAM facilities and
the existing selected modules. Public references used were:

- Pinned sudo [installation options](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/INSTALL.md)
  and [configure definitions](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/configure.ac).
- Selected OpenPAM [policy format manual](https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/openpam/doc/man/pam.conf.5)
  and [module/build paths](https://github.com/darlinghq/darling-openpam/blob/8362545bac04032fcf59287cd66e6f4662a3692b/CMakeLists.txt).
- Selected module manuals for [OpenDirectory](https://github.com/darlinghq/darling-pam_modules/blob/241bbee0da845d1dfebc747b16a62aaed22f165b/modules/pam_opendirectory/pam_opendirectory.8)
  and [utmpx accounting](https://github.com/darlinghq/darling-pam_modules/blob/241bbee0da845d1dfebc747b16a62aaed22f165b/modules/pam_uwtmp/pam_uwtmp.8),
  plus the existing selected-module API behavior already reviewed for the PAM
  fixtures. The manuals describe the upstream interfaces; the limitations above
  constrain what this selected Darling backend has established.

No module implementation, proprietary binary, restricted source or external
code was copied. No new library dependency or component revision is introduced.
The existing OpenPAM and module licenses remain with those components.

`python3 tools/upstream-sudo/tests/pam-policy.py` runs ten host controls for
configured service selection, disabled/ambiguous builds, occupied destinations,
symlink redirection, policy/receipt/mode drift, and rejection of weakened or
fixture stacks. The registered CTest is `upstream_sudo_production_pam`.
The delivery controls additionally check production-stage presence and existing
source, image and transitive-dependency binding. Synthetic images in these
controls are never guest execution or real PAM acceptance evidence.
