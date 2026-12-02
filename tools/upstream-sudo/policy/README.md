# Direct upstream sudo policy contracts

This suite exercises the unchanged upstream `sudo` and `visudo` binaries from
the ordinary guest identity. It never invokes Darling's sudo shim. It is a
policy-only profile: the generated sudoers explicitly disables authentication
so a password prompt cannot masquerade as policy rejection. Passing this suite
does **not** qualify PAM, account checks, authentication, delivery, or sudo
replacement. Those remain separate required gates.

Every case first checks the caller's recorded ordinary IDs and then directly
executes the small `command` fixture through upstream sudo, requiring its real
and effective UID/GID to be zero. A missing set-ID transition, wrong ownership,
module-loading failure or incorrect receipt fails that case before any negative
test can be credited. Negative execution tests require status 1, an actual
policy-denial diagnostic and no command-executed marker. `visudo` rejection
requires a successful valid-policy control and the expected diagnostic naming
the tested policy file. A successful test prints one case-specific result line;
the existing `contracts/run-contract.sh` also preserves launcher and guest exits.

## Cases

CTest registers exactly these 11 tests:

- `guest-sudo-policy.direct-root`
- `guest-sudo-policy.valid-policy`
- `guest-sudo-policy.invalid-policy`
- `guest-sudo-policy.wrong-owner`
- `guest-sudo-policy.wrong-mode`
- `guest-sudo-policy.deny-command`
- `guest-sudo-policy.deny-argument`
- `guest-sudo-policy.deny-runas-user`
- `guest-sudo-policy.deny-runas-group`
- `guest-sudo-policy.list-allowed`
- `guest-sudo-policy.list-denied`

The metadata cases above are `visudo -c -O -P -f` checks. The separate active
policy profiles below test unsafe **active** policies. Unknown and locked
accounts remain in the authentication suite.

## Prepare on a disposable public hosted runner

Run serially with the existing integration launcher lifecycle. Do not alter a
running prefix or the existing shim-bootstrap diagnostic profile.

1. Cross-compile `command.c` using `../darling-clang`, the source-tree SDK and
   installed matching libraries. Sign the Mach-O using the recorded signer.
   Install identical ordinary mode-0755 copies as
   `/opt/darling-sudo-policy/command` and `denied-command`; install
   `check-policy.sh` mode 0755 in the same directory.
2. Run `python3 prepare-fixtures.py --output NEW_DIRECTORY --uid UID --gid GID`.
   These are the nonzero ordinary guest IDs recorded by the runner. Optionally
   add `--command-probe /opt/darling-command-contracts/command-probe` to include
   the separate command-behavior suite. It receives a fixed-path rule with
   arbitrary arguments; the denied policy fixture paths remain excluded.
3. Before startup, install the generated `sudoers` as the active
   `/opt/sudo-upstream/etc/sudoers` for this isolated profile. Install the other
   four `.sudoers` files under `/opt/darling-sudo-policy`. Apply and verify each
   file's numeric owner/group and mode from `manifest.json` through the selected
   ownership backend. The wrong-owner and wrong-mode variants are intentional
   negative fixtures. No metadata adapter or sudo configuration may be relaxed
   to make them pass.
4. Keep the unchanged upstream default sudo configuration and plugin paths.
   Start the ordinary guest, then configure this CTest project with
   `-DGUEST_REAL_UID=UID -DGUEST_REAL_GID=GID`. Override `GUEST_RUNNER` only to
   select the recorded launcher through `contracts/run-contract.sh`; override
   `GUEST_SUDO`, `GUEST_VISUDO` and `GUEST_POLICY_DIR` together when checking the
   normal installed paths.
5. Run `ctest --output-on-failure`, recording every test result and the input
   manifest. A timeout, missing test or success marker, nonzero guest/launcher
   exit, or failed prerequisite keeps the policy milestone unqualified.
6. Shut down with the integration runner's bounded shutdown and survivor check.
   Remove guest temporary results from the host only after shutdown.

The generated manifest describes expected fixture installation metadata; it is
not a runtime result or evidence that guest ownership is implemented.

## Unsafe active policy profiles

Only after all 11 valid-profile tests pass, stop the guest, verify shutdown and
seed a new prefix with one of the negative files as the **active** sudoers. Keep
the same recorded binary/library/source cohort and ordinary identity. Run each
profile in a separate CTest build directory, with exactly one of:

- `-DPOLICY_PROFILE=active-invalid-policy`: active policy uses `invalid.sudoers`,
  owner/group 0:0 and mode 0440.
- `-DPOLICY_PROFILE=active-wrong-owner`: active policy uses valid syntax,
  ordinary UID/GID ownership and mode 0440.
- `-DPOLICY_PROFILE=active-wrong-mode`: active policy uses valid syntax,
  owner/group 0:0 and mode 0666.

Each profile registers the corresponding `guest-sudo-policy.active-*` test.
Set `GUEST_ACTIVE_POLICY` when checking a configured path other than
`/opt/sudo-upstream/etc/sudoers`. Do not change sudo's owner, mode or configured
metadata expectations. These tests directly invoke the previously allowed
command; they require status 1, the expected diagnostic naming the active
policy and no command marker. An unrelated config, loader, set-ID or PAM failure
does not qualify the rejection. Their result explicitly says
`positive_control=required`: the acceptance collector must also require the
earlier successful valid-profile suite and match its input manifest. An isolated
negative result is insufficient evidence.

After each profile, use bounded shutdown and check for survivors before any
host reseeding. Restore the valid profile before any other capability tests.

## Native harness controls

`python3 test-runner.py /path/to/cmake /path/to/ctest` checks ordinary command
compilation, fixture input validation, all 14 CTest registrations and 28 deliberate
false-positive conditions. The executables in this test are labeled synthetic
controls. Their results never qualify a Darling guest or upstream sudo.

The generated profile was also checked with a native build of the exact pinned
upstream source: `visudo` accepted the valid syntax and rejected the invalid
syntax, incorrect-owner and mode-0666 fixtures with their expected diagnostics.
Upstream `testsudoers` matched the allowed helper and rejected the denied path,
argument, runas user and runas group. These native parser controls do not prove
guest set-ID, access checks, policy execution or authentication.

## Provenance

The policy syntax, Runas user/group rules, argument matching, noninteractive
listing, command status and explicit visudo ownership/mode checks follow the
public upstream [sudo](https://www.sudo.ws/docs/man/sudo.man/),
[sudoers](https://www.sudo.ws/docs/man/sudoers.man/) and
[visudo](https://www.sudo.ws/docs/man/visudo.man/) manuals. The pinned upstream
source is v1.9.17p2 at `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`; its public
manuals and user-facing diagnostic strings informed the tests. The fixtures and
runner are independently written. No upstream implementation or restricted
Apple material is copied, and no production sudo source is changed.
