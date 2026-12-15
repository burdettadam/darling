# Returning build selection — 2026-12-13

The returning-exec production build now omits unselected Server host tests from its default build while explicitly building both native message contracts required by the existing workflow.

Published changes:

- [Server c5d9d6ae7bf27841139fe92b677a23d32d63535f](https://github.com/burdettadam/darlingserver/commit/c5d9d6ae7bf27841139fe92b677a23d32d63535f)
- [Root db0ea91e2dd9aa32f6aa382d43568afec34bed4d](https://github.com/burdettadam/darling/commit/db0ea91e2dd9aa32f6aa382d43568afec34bed4d)

## Build behavior

`DSERVER_HOST_TESTS_IN_ALL` defaults to `ON`, preserving ordinary Server builds. Only the returning profile in `initial-macho/build.py` selects `OFF`. The Server still defines every host-test target and CTest registration; `EXCLUDE_FROM_ALL` removes their inclusion in the parent default target. The host-test subtree has no installation rules.

The returning core build explicitly requests these targets in one build command:

- `all`
- `dserver_message_recv_reuse_test`
- `dserver_message_send_stall_test`

The complete production graph and both selected native contracts therefore build after configuration and before installation. The builder retains its initial source inventory, subsequent source-stability check, and compiler dependency inventory. Selected test dependencies are built within that same build directory before the inventory is recorded. A failed selected target prevents installation and receipt completion.

The workflow continues to execute each exact CTest name separately with `--no-tests=error`. Guest assertions, source/provenance checks, and qualification predicates are unchanged.

## Focused verification and limits

One bounded modeled control completed in **0.304721 seconds**, with **25 frozen source inputs** remaining stable. It checked unchanged ordinary command recipes, the explicit returning target selection, preservation of failure when a selected build fails, and ordering before installation and dependency inventory. The existing synthetic profile-binding control also passed. Independent review checked the source changes and verified the recorded input, patch, and result hashes without finding a blocker.

This control used modeled command execution. **No native CMake configuration or compilation was executed for this change, and no build speedup was measured.** The reported control duration is not a production build timing. Native build and guest acceptance remain subject to the existing workflow gates.
