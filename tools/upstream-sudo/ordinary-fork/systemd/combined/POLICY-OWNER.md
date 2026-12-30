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

## Installed ordinary worker

Use a separate CLI build with `COMPONENTS=cli`, `CMAKE_INSTALL_PREFIX=/usr`,
`DSERVER_BUILD_ORDINARY_WORKER=ON` and `DARLING_NONROOT_NOTIFY=ON`.
Build `darling` and `darling-ordinary-worker`. Stage the
`darling-ordinary-worker` component with DESTDIR. This opt-in installation
keeps the CLI in core_native and removes its set-ID mode. It installs no unit.

Run `verify-worker.sh` with `check-parent.sh` in /trial in the deny-only
VM. Keep its non-set-ID protected CLI at /usr/bin/darling. Place the staged
ordinary CLI at /opt/ordinary/darling and the worker at its installed path.
Use the ordinary template and native mounts without the vchroot override.
The worker pins the installed CLI and server before launch. At readiness
the CLI must have exactly one direct server child. The activated worker
checks the same server pidfd, parent, ordinary IDs and executable again
after the systemd notification barrier. Before replying to the requester,
the supervisor independently checks the worker, CLI and server against
the same systemd unit, ordinary IDs and parent chain using pidfds. The
worker still performs the executable comparisons. Install the activated
worker and supervisor together. The worker sends exactly two pidfds with
its readiness byte, CLI first and server second. The supervisor compares
both with independently opened handles. Mixed versions reject readiness.
Matching lifetimes do not prove an executable stayed unchanged across
exec or authorize protected enrollment.
For ordinary@installed, reuse the owner ownership and supervisor drop-ins,
set Type=notify, NotifyAccess=main, RemainAfterExit=no, KillMode=mixed,
TimeoutStopSec=35, WorkingDirectory=/var/lib/ordinary-worker and replace
ExecStart with /usr/libexec/darling-ordinary-worker. For ordinary-protected,
use the same sandbox without the native mounts, a private ordinary-protected
state directory and matching working directory. The worker must refuse
the protected CLI. The ordinary run requires a successful fixed Darwin
/usr/bin/true before readiness. PID 1 starts these checks independently.

### Socket-activated ordinary readiness

In the disposable VM, install darling-ordinary.socket and the matching
template with the owner ownership and native mount drop-ins above. Start
the socket before testing. With the installed supervisor --ordinary-probe,
check denial and challenge with zero accepted connections. Keep the
installed policy and service defaults unchanged outside this test.

For the separate affirmative fixture, link probe.cpp with the protected
launcher-supervisor.cpp, launcher-prefix.c and the same installation and supervisor objects
as the policy observer. Use /trial/probe retry as the observer and
/trial/probe client as ordinary-probe.service under the ordinary-start
caller. Start ordinary@prepare, then run /bin/sh /trial/verify-activation.sh.
The interrupted activation must drain before a fresh guest starts under
the same observer. Readiness only certifies the fixed ordinary command.
The CLI still returns failure for a requested shell command.

For the direct child check, include src/startup/mldr when compiling
probe.cpp. Before starting the observer, add trial:x:4243:ordinary to
the disposable VM's group database. Use /trial/probe direct under the
same observer restrictions and preparation policy. Each child checks
the expected account, both groups (1000 and 4243), and the service's
procfs and user namespace descriptors before exiting. These are launch
expectations only. Run /trial/probe withdrawn three times through the
ordinary client unit. The first request forces rejection after image
validation and must leave no child or prepared inputs. The next two
requests exercise normal child retirement. Require all three clients to
succeed, the original observer PID after each of the first two requests,
and a clean observer exit with status zero after the third.
Require zero worker connections and removal
of /run/darling. Transport loss alone cannot establish success. Each
native child exits immediately without executing a command or changing
credentials. Restore the original group database after the observer exits
and before starting the next service. This check does not establish guest
enrollment.

For the supplementary group check, use /trial/probe groups as observer.
Start with the same fresh fixture, before verify-activation.sh. Define
an unused group unassigned (4242) with no members in the disposable VM.
Copy ordinary-probe.service to ordinary-group.service and add
SupplementaryGroups=unassigned under [Service] in the copy only. Run it
once. Require client exit 2, zero accepted worker connections and the
same live observer. The observer requires a withdrawn request with ESTALE
before it accepts the cancellation and retry sequence above. Run
verify-activation.sh unchanged. Restart the service after changes to the
host account database. The NSS snapshot only checks for mismatches and
never supplies credentials to a guest.

For service recovery, repeat from a fresh disposable prefix with the installed
darling-exec-supervisor --ordinary-probe under the same unit restrictions.
Keep /trial/probe client as the ordinary requester. Run
/bin/sh /trial/verify-activation.sh --service-stop. The first client must
fail while startup is in progress. The original service and its worker tree
must retire before a new service instance can start a fresh ordinary guest.
Neither path enables protected enrollment.
