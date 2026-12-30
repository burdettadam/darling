# Ordinary upstream sudo image

Run as an ordinary user in a private nosuid workspace. Use a clean CLI-only
installation with its original shim, payload manifest and matching CMake
guest-image/declarations.json. Keep SDK trees separate. Extra or missing
files fail the complete-image check. The signed system layout stage and
build receipts must match this CLI, including both mldr copies and
libsystem_kernel. Supply the original stage on nosuid storage. The private
copy clears the sudo set-ID bit before applying it.

From this directory, with the delivery inspection toolchain on PATH, run

```sh
python3 -IB compose.py --prefix "$cli/usr" --plan "$plan" \
    --stage "$stage" --build "$build" --output "$work/image"
```

The output is an unadmitted input for tools/install/stream-image-projection.py.
It contains the verified edition of the CLI with upstream sudo, policy, PAM
service and empty initial state. Keep the image envelope digest with it.
Never install the resulting tree directly into a live prefix.

For the disposable ordinary VM, use a separate copy of image/tree under
usr/libexec/darling, with the declared guest modes minus set-ID bits.
Use its usr/libexec/darling/mldr for opt/ordinary/mldr. Before creating
the root-owned VM filesystem, check the complete copy and the loader that
systemd will bind over it.

```sh
python3 -IB verify-vm.py --staging "$work/image" \
    --image-sha256 "$digest" --vm-root "$vm"
```

Run ordinary@check.service in the isolated systemd fixture. An ordinary
sudo refusal is required. This does not qualify protected startup, password
authentication, or privileged installation. A protected supervisor needs
its own matching authenticated selection and initial executable.

## Isolated credential candidate

Keep the ordinary refusal image intact. On private nosuid storage, use the
original system stage, its build directory and the independently recorded
digests of the ordinary envelope and successful system inspection.

```sh
python3 -IB credential-candidate.py --ordinary "$work/image" \
    --image-sha256 "$digest" --stage "$stage" --build "$build" \
    --inspection "$inspection" --inspection-sha256 "$inspection_digest" \
    --output "$work/credential-image"
```

The new envelope has a fresh staging ID. Only the guest declaration for
`usr/bin/sudo` changes from 0755 to 4755. The tool prints the envelope digest
after checking all payloads and native modes. Use only with the disposable
VM publisher and a new selection. The candidate remains unadmitted.
Publication, activation, authenticated execution and cleanup each need
separate evidence. Keep the production provider disabled.
