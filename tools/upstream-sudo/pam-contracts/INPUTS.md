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

The isolated build also records its produced
`/opt/sudo-upstream/etc/sudo.conf` bytes and mode `0644` in
`build-configuration.json` under `sudo_configuration`. The input checker requires
that exact configuration through the merged guest namespace. An overlay cannot
select another policy plugin or plugin options while the receipt merely lists an
unused signed default plugin. The public `sudo_configuration` record includes
the selected layer, resolved guest path, SHA-256 and mode; all must remain equal
before and after execution. The direct runner separately requires the guest to
report a regular file owned by UID/GID `0:0` with mode `0644`.
The reason for binding this file is upstream's documented
[plugin and option selection](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/docs/sudo.conf.man.in):
the presence of a signed default plugin does not establish which plugin the
frontend will load.

The build-time configuration digest is authoritative for this fixture. Rewriting
both the current stage and installed configuration leaves a mismatch with that
recorded digest. Rewriting the build receipt as well invalidates the existing
build phase seal. This check deliberately leaves the separately prepared
`sudoers` policies variable so authorization and authentication profiles can be
tested. Older build receipts without the configuration binding cannot qualify;
the next candidate must rebuild unchanged upstream sudo to produce it.

For the disposable native CLI generation, the installer accepts only the
pinned isolated `sudoers.dist` sample. It declares `sudoers` (0440) and an
empty `sudoers.d` (0750) with guest owner 0:0 in the private generation.
The ordinary public projection excludes both paths. The overlay must leave
them absent on startup and shutdown. The separate `run-guest.sh` policy and
credential checks still require a restricted runtime with access to those
objects. A public parser pass cannot satisfy those checks.

The receipt binds the candidate SHA and the source/runtime receipt already
checked by `acceptance.source_receipt`. Live source and installed-runtime
verification remains mandatory in the phase wrapper. The public before/after
receipts and successful input status must be sealed with that same phase.
The receipt itself always leaves guest ownership and authentication unqualified.

Run `python3 tools/upstream-sudo/pam-contracts/test-inputs.py` for the host
controls. They reuse the existing synthetic Mach-O fixture builder and create
private temporary account files, profiles, build receipts and overlay trees.
They exercise the actual build receipt writer and guest metadata expectation
producer, including configuration overlays, unsafe modes and coherent file or
receipt rewrites. The existing synthetic phase control verifies the build seal.
No control executes an image or fills a guest acceptance gate.
