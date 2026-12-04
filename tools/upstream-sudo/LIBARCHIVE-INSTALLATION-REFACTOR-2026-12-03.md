# Producer-owned resource installation through libarchive

Updated 3 December 2026, America/Denver.
**Unchanged upstream sudo remains NOT_QUALIFIED.**

## Result

Certificate resources and the host-certificate importer resources now share a
native libarchive installation mechanism. Each producer's selected entries
generate both the existing guest catalog records and a standard pax archive.
The completed archive supplies the installed bytes and links. Guest ownership
and permission bits remain independent of native installation ownership/modes.

The 106,296-byte checked-in `certificate-resources.json` and its specialized
source/generated-tree verifier have been removed. Source selection, OpenSSL
aliases and bundle destinations are maintained in the certificate producer.
Its baseline remains 147 certificate files, 147 literal aliases, ten bundle
files and six directories: **310 guest records** under component `system`.
The hostcert producer retains its six guest records under `core`; five resource
entries use a separate archive and the executable retains its target install.

## Source and publication

| Scope | Revision |
| --- | --- |
| Published certificate provider | `burdettadam/darling-openssl_certificates`, `work/producer-guest-metadata`, `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| Certificate parent | `134cc530f87754ef98b009ed2a2215689ab4a390` |
| Certificate tree | `82f324ebd3cef7c9b9cdbe2e6c9cd990f839d1af` |
| Frozen normal root implementation | `aeedc21df26b332f12751b05c5c2c08f4dead4e6` |
| Frozen normal root tree | `07aeea7d89377186d0a51228a94c97ef690385e2` |
| Root first parent | `175b4699b883d5fe1317c91f7a2a7ace0d4ebe22` |
| Root destination | `burdettadam/darling`, `work/sudo-metadata-exec-batch` |

The GitHub connection rejected certificate-fork writes with HTTP 403. The
user-authorized browser extension published the one-file provider commit.
Independent API readback verified its complete tree and single parent against
the tested local commit. Root publication uses the existing resumable helper
with bounded tree transfers and a non-forced first-parent lease. The final root
tree differs from the frozen implementation only in documentation and compact
evidence. Neither protected integration branch is changed.

## Shared behavior

The new [producer interface](../../cmake/guest-install.md) selects files,
directories and literal symlinks with explicit guest UID/GID/mode. Its generated
JSON build plan is a temporary command input, not a checked-in inventory or a
new runtime format. Native libarchive's public entry and pax APIs handle archive
encoding and decoding. The project supplies the selection and policy adapter.

Archive creation rejects missing, special, symlinked or changing selected file
inputs, including symlinked source ancestors. Installation checks the artifact's
SHA-256 sidecar and exact entries before writing. Fresh extraction entries carry
only selected path/type/link/size and independent native mode policy; archive
ownership, ACLs, xattrs, file flags and native privileged bits are not restored.
No source or build-directory scan occurs during installation.

Changed selection or policy produces a different archive filename. Changed
source bytes follow ordinary build dependencies. Installing without rebuilding
uses the last completed archive for the configured recipe; it does not copy
current source bytes opportunistically. Component selection and `DESTDIR` are
preserved. Selected component installation does not claim a completed image.

Seven certificate bundle plists now come directly from their authoritative
source resources. Only `EVRoots.plist`, `certsIndex.data` and `certsTable.data`
are consumed from the generator's output. An added generated file or changed
unused copied plist therefore does not acquire installation policy. The opaque
generator is unchanged. Certificate content and membership changes cause
reconfiguration, and all selected certificates and known bundle leaves belong
to the dependency graph. Directory candidates and empty selections refuse.

## Local verification

The normal CLI/x86_64/Release checkout used the existing Clang 19 configuration,
Swift and Metal disabled, and two build jobs. It selected the published provider
above. Explicit configuration passed in **28.213 seconds**, and both actual
resource archive targets built in **1.523 seconds**. The four selected CTests
passed in **39.361 seconds**:

| CTest | Focused cases |
| --- | ---: |
| `guest_install_archive` | 8 |
| `guest_install` | 6 |
| `guest_certificate_archive` | 5 |
| `guest_hostcerts_metadata` | 4 |
| **Total** | **23** |

The tests independently read pax through Python's tar implementation, compare
guest/catalog/native attributes, exercise archive damage and unsupported input
types, verify literal links, check component/snapshot selection, rebuild source
and generated inputs, and retain the downstream whole-image completion refusal
controls for changed payloads, extra paths and wrong kinds.

A separate private installation of the two normal build artifacts verified
**315 selected entries plus five shared ancestors, 320 physical objects**.
Each selected object matched its archive content, the full configuration's guest
catalog, and the explicit native installation attributes. This was a resource
subset installation; it is not a new whole-CLI census or complete-image claim.

Two existing non-certificate malformed-inventory/system-policy checks also
passed after removing certificate-specific verifier code. Other inventory
families retain their current format and authored policies. Their combined
resource fixture now contains 6,558 entries, excluding the moved certificate
producer.

Current original outputs and receipts are in
[the compact evidence directory](local-evidence/libarchive-installation-2026-12-03/README.md).
No historical log-validation run, hosted workflow, AWS instance, guest execution
or native-root activation was performed.

## Failures found and corrected

The initial literal-source integration case exposed CMake/Unix Makefiles'
inability to preserve semicolons as prerequisites. An isolated eleven-variant
check confirmed the generator limitation. A subsequent case reached installation
but showed that CMake's conventional install manifest also splits semicolons in
physical pathnames. The interface now refuses those names during configuration,
and refuses source `$<` sequences that would be interpreted as generator
expressions. New negative tests cover the boundary. Spaces, dollar signs,
balanced brackets, quotes, hash characters, supported pathname backslashes and
literal symlink targets remain covered; target text can contain semicolons.

A certificate directory discriminator exposed silent omission when a `.crt`
candidate became a directory. Including directory candidates in the producer's
selection and explicitly rejecting wrong kinds corrected that behavior. The
final five-case producer suite passes. An initial fixture-discovery mistake also
ran inherited unrelated tests, one of which failed under the recorder's reduced
environment; discovery now selects only the intended producer suite. The
original outputs remain in the evidence directory, alongside the expected
before-change missing-metadata failure. No runtime qualification is inferred
from any of these tests.

## Limits and provenance

The archive digest detects ordinary build-artifact changes. It does not
authenticate an author or protect against an actor able to rewrite both archive
and digest. Installation remains serialized and nontransactional; a later I/O
failure can leave partial native changes. Existing protected publication and
runtime admission are unchanged and remain separate gates.

The host dependency is Python 3.7 or later and native libarchive on 64-bit Linux,
declared in Debian/RPM build dependencies. The guest libarchive target is not
used as a native host tool. The adapter uses public library APIs without copying
or vendoring their implementation. See the public references and dependency
license notes in [guest-install.md](../../cmake/guest-install.md). No restricted
Apple source or certificate generator implementation was inspected or copied.

The remaining sudo roadmap is unchanged: complete installation authoring and
trusted image selection/binding, native capture/drop qualification, filesystem
and descriptor routing, fork/exec and saved-ID controls, and unchanged upstream
sudo/PAM/policy/PTY/lifecycle acceptance.
