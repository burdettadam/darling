# Normal resource integration and native fixture composition

Original outputs and receipts from the existing normal CLI/x86_64/Release configuration,
using Clang19 and two build/test jobs. The source scope is root `1a5304717` with canonical
server `6cf95cf` and XZ `5571a7b`. Only documentation/evidence is added after this scope.

The normal configure, actual XZ archive target and three selected CTests passed.
A separate installation of that completed normal archive checked 62 entries and five
shared core ancestors against an independent tar reader, the full configured guest
catalog and native installed objects. No full CLI build/install, whole-image census,
native-root capture or guest execution is inferred from these outputs.
