# Explicit metadata for the host certificate import helper

`src/hostcerts/CMakeLists.txt` now authors the six objects installed by its
unchanged producer. Guest ownership is explicitly `0:0`; it is independent of
the ordinary native installer identity.

| Installed path | Kind | Guest mode |
| --- | --- | --- |
| `usr/libexec/darling-hostcerts-import` | Regular file | `0755` |
| `System/Library/LaunchDaemons/org.darlinghq.hostcerts.plist` | Regular file | `0644` |
| `usr/libexec/darling-hostcerts` | Directory | `0755` |
| `usr/libexec/darling-hostcerts/certsIndex.data` | Regular file | `0644` |
| `usr/libexec/darling-hostcerts/certsTable.data` | Regular file | `0644` |
| `usr/libexec/darling-hostcerts/cert.pem` | Regular file | `0644` |

The root includes this producer only when `COMPONENT_system` is enabled, after
its native-only early return. Its actual inherited installation component is
`core`, because the enclosing root component has not yet switched to `system`.
All declarations capture that same inherited component. A core-only install
from a system-enabled configuration therefore includes these outputs; a
system-only install does not. The selection and component behavior are
unchanged.

Existing core owners provide `usr`, `usr/libexec`, `System`, `System/Library`
and `System/Library/LaunchDaemons`. This producer declares only its new backup
directory and five file objects, so it does not duplicate the shared parents.
The directory already exists implicitly through the actual FILES installation;
no second directory installer is introduced.

The executable, launch plist, generated backup tables and shipped PEM bundle
retain their existing bytes, native permissions and build dependencies. This
change does not modify the importer, generate new trust content or grant runtime
authority. Complete-image publication binds the actual installed payloads to
these declarations. As with other ordinary CMake installs, failure can leave
earlier output paths; it does not create a completed payload manifest.

## Focused local checks

Run the fixture with the actual selected source checkout:

```sh
python3 -I -B tests/guest-hostcerts-metadata.py -v
```

The four cases exercise the actual CMake producer and root selection snippets,
the real launch plist and real selected `cert.pem`, and private `DESTDIR`
installation through a prefix containing spaces. A tiny native executable
models the guest target; explicit fixture bytes model the two generated backup
tables and their build dependency. The fixture does not compile or run the
importer and does not test certificate-table semantics or trust behavior.

The checks compare unchanged native installation with metadata-enabled
installation, verify all six declarations and ordinary native ownership,
exercise the inherited core component and both disabled selections, and refuse
missing backup inputs before a completed payload manifest exists. A complete
eleven-entry fixture envelope consists of the six producer paths plus five
shared parents. Modified backup bytes, extra paths and executable kind changes
are refused by the existing envelope validator. Runtime qualification flags
remain false.

Test-only controls are `CMAKE`, `DARLING_HOSTCERTS_SOURCE_ROOT` for the real
plist/PEM inputs, `DARLING_HOSTCERTS_POLICY_SOURCE_ROOT` for exact producer/root
selection policy, and `DARLING_HOSTCERTS_METADATA_EVIDENCE` for original native
command output. The prior-producer comparison uses its actual CMake file with
the same data inputs and target models; it is not a whole previous installation.

## Provenance

The independently authored metadata follows the existing Darling installation
contract and the project's explicit guest root:wheel executable/data policy.
Its source is the public root producer at
[`d2bcdc2952c672c79e80bd7aca70e7c6eb4ce120`](https://github.com/burdettadam/darling/blob/d2bcdc2952c672c79e80bd7aca70e7c6eb4ce120/src/hostcerts/CMakeLists.txt).
No importer or certificate-generator implementation is copied, changed or
reimplemented. No restricted implementation source, native owner inference or
application-specific behavior informs these declarations.
