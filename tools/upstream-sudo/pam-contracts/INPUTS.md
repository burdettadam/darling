# Installed PAM input receipts

`inputs.py` records the actual files used by the disposable account and PAM
fixture. The integration owner calls it after account installation and verified
runtime shutdown, then calls it again after the tests and verified shutdown,
before restoring the accounts. It reads files and public Mach-O load-command
metadata; it never starts a guest or executes an inspected image.

The command-line interface is:

```sh
sudo -n python3 tools/upstream-sudo/pam-contracts/inputs.py snapshot \
  --work "$SUDO_DARLING_EXPERIMENT" \
  --stage "$SUDO_DARLING_EXPERIMENT/direct-contracts/account-stage" \
  --prefix "$DPREFIX" --runtime-root "$DARLING_ROOT" \
  --source-sha "$GITHUB_SHA" --sudo-build "$BUILD_DIR" \
  --image /opt/darling-pam-contracts/pam-contract \
  --image /opt/darling-sudo-auth/sudo-auth-contract \
  --image /opt/darling-sudo-auth/session-probe > pam-inputs-before.json
```

Use the same arguments with `verify --receipt pam-inputs-before.json` and save
stdout as the after-run receipt. Successful verification prints the same public
JSON. A missing input, changed file, changed selected overlay or unresolved
dependency returns nonzero without printing a partial receipt. Each explicitly
requested `--image` is required and is included in the dependency closure.
The runner may select only successfully built fixtures so a separate build
failure remains independently visible; it must pass the same selection before
and after the run.

The account stage must be private and must belong to exactly the supplied
prefix. It must include the explicit `sudo` service as well as the dedicated
`darling-sudo-test` service. Every declared account, password, service and home
fixture is checked against the staged kind and mode; file contents must match
the private manifest digest. Files are also checked through their actual guest
paths, including the `/etc` alias. These comparisons do not expose password
contents, account-file contents or individual hashes of those private files.
The public receipt contains only the aggregate account-stage manifest digest.
Native metadata checks do not certify guest ownership; that remains a separate
required guest contract.

Both installed service profiles, the three manifest-listed PAM modules, and
their complete transitive Mach-O dependencies are recorded as public paths and
hashes. The resolver selects each guest path component from the prefix before
the installed runtime and merges real directories. Thus the runtime's
`/etc -> private/etc` alias can reach account files installed only in the prefix.
Aliases are resolved within that merged guest namespace, never as native host
paths. An unresolved alias is rejected instead of falling back to an object at
its original name in another layer. `@loader_path`
dependencies are resolved; unresolved contextual paths such as `@rpath` require
a reviewed closure and fail this check.

The required `--sudo-build` directory must contain the isolated build's
configuration, input and signing receipts. Their digests must agree, and its
input manifest must be byte-identical to the recorded runtime manifest. All
signed images, including dynamically loaded sudo plugins, become required
closure roots and must match their installed bytes. The fixed isolated recipe
requires entries for `sudo`, `visudo` and its dynamic `sudoers.so` policy plugin,
even if an incomplete signing receipt omits one. This extends the existing
build receipt; it does not supply a separate source or signing trust mechanism.

The receipt binds the candidate SHA and the source/runtime receipt already
checked by `acceptance.source_receipt`. Live source and installed-runtime
verification remains mandatory in the phase wrapper. The public before/after
receipts and successful input status must be sealed with that same phase.
The receipt itself always leaves guest ownership and authentication unqualified.

Run `python3 tools/upstream-sudo/pam-contracts/test-inputs.py` for the host
controls. They reuse the existing synthetic Mach-O fixture builder and create
private temporary account files, profiles, build receipts and overlay trees.
No control executes an image or fills a guest acceptance gate.
