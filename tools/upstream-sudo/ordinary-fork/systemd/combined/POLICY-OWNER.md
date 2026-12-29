# Ordinary policy and owner check

Use only in a disposable VM that exclusively owns the ordinary test units.
The production supervisor must be absent from the test unit. Keep the
deny-only installed service check in a separate boot.

Build `owner-job.cpp` normally for `/trial/owner-job`. Build it again with
`DARLING_TEST_POLICY_OWNER`, the supervisor installation objects, external
supervisor library, libcrypto and libsystemd for `/trial/policy-owner`.
Use systemd 253 or later for the pidfd unit check. Include the combined
VM scripts, native tools and fixed ordinary owner units.

* Run the observer under the existing supervisor unit name so PID 1 supplies
  its normal selection credential. Retain its sandbox and notify settings,
  replace ExecStart with /trial/policy-owner and set RemainAfterExit=yes.
* Bind the ordinary CLI, server and mldr read-only into both test units.
  Omit the vchroot override from the disposable copy of native.conf.
  Both units must see the installed vchroot selected by the manifest.
  Keep the ordinary guest isolated from /run/darling and /var/lib/darling.
* Use the preparation observer's isolated polkit fixture. Run
  /trial/policy-owner request as ordinary-policy.service with the ordinary
  login identity. Start the observer, then run verify-policy.sh from the
  outer check before sending any requests. The script starts the client.

The P/F exchange belongs only to this fixture. The checker reuses the
original pinned requester and sends completion only after the fixed
ordinary unit reports readiness. The guest runs owner-guest.sh before
readiness. This checks the ordinary account, cancelled authentication,
visudo and refusal by non-set-ID sudo. PID 1 owns the CLI and the CLI owns
the server. This cannot establish protected enrollment or authorize
privileged execution.

## Gated ordinary worker

For the worker run, keep the same observer-only image and add
`worker.conf` to `ordinary@owner.service.d` after `owner.conf`. Link
`worker-child.cpp` with the external supervisor library and libsystemd.
Install it as `/trial/worker-child` and copy `check-parent.sh` to
`/trial`. Run `/bin/sh /trial/verify-policy.sh worker` in the outer check.

PID 1 now owns the worker. The worker pins its direct CLI child and
checks the child's readiness message, identities and executable before
notifying PID 1. The ordinary post-start check compares the running CLI
with its read-only bind mount. The outer check independently compares it
with the root-only source. Require both parent links, cancellation and
full retirement before retry. This fixture grants no guest credentials.
