# Credential follow-up from the upstream sudo experiment

## Historical evidence

[CI run 46605281404](https://github.com/burdettadam/darling/actions/runs/46605281404) built unchanged upstream sudo 1.9.17p2 against Darling and executed a guest credential probe. The probe reported **six failures in 48 checks**: `seteuid(1)` changed the reported real UID; `setegid(1)` changed the reported real GID; and `setreuid(0, 1)` changed the reported real UID. Each transition also changed the file ownership returned by `stat()`, producing the other three failures.

Ordinary invocation of upstream sudo rejected the reported file ownership. A [second clean run](https://github.com/burdettadam/darling/actions/runs/46609050934/job/142509233319) used the full guest mode format and reported `104755` for the executable: the setuid bit remained set. Starting upstream sudo through Darling's existing sudo reached another failure: both sudo and visudo received `EACCES` opening the host-root-owned, mode-0440 sudoers file. Fixing reported metadata or guest credential values does not grant host filesystem access, authenticate a user, or establish that upstream sudo works.

That experiment's runtime baseline was Darling `bfd3cae463fd45a4cfd1b164d438e68b73e35ab6`, with XNU component `bca1777f5070e5c477780861cda2346511f03043` and darlingserver `3604875f2d3fa46985e914650d23ce124f99ac27`. Its follow-up review of XNU `721dad4c7d1d5f7b95ad7a74d7b7148deb97ea73` and darlingserver `b116ade177273bb4edbf8d717cd234a8b87d1191` still found the credential collapse. Those are historical findings, not the currently selected component pins.

At that checkpoint, XNU cached one UID/GID pair in `getuid.c`, and the real and effective getters shared it. The server's `uidgid` RPC updated effective-ID audit-token fields without distinct real or saved IDs. The libc compatibility wrappers built at that checkpoint also kept saved-ID state locally. These findings motivated the coordinated credential work; they do not describe the selected cohort below.

## Selected source and working architecture

The current audit uses XNU `e61ed455cde64a992715ccc09afd2657d1eb9211`, darlingserver `27efd2912b7300b735f766d66019c5d5d1beea86`, and libc `9f761b94f48513692bb0dd7c30b948ceb7bd6843`, also selected by the [sixth candidate](SIXTH-CANDIDATE-RESULTS.md). Source structure establishes where an operation belongs; it does not qualify its runtime behavior.

The selected [XNU getters][getuid] use the typed `credentials` RPC to obtain distinct real and effective IDs from the server, without a client credential cache. The selected [Process implementation][process] owns the transition and task-selection boundary. UID/GID storage in the task and supplementary-group storage in `Process` can remain in their existing locations, provided operations expose one coherent process state. The design does not require a second credential authority or relocating fields merely to put them in one structure.

| Boundary | Required behavior and current evidence limit |
| --- | --- |
| Process credential operation | Validate and apply a transition against the selected task, preserve rejected operations' specified state, and keep effective-ID authorization and credential publication consistent. Separate public getter calls are not one atomic multi-field observation during a concurrent change. |
| Actual native fork | Capture a coherent parent state at the native fork boundary and install it before the child's first guest operation. Re-reading a mutable parent only when the child later checks in does not establish that boundary. The current completion fixture checks independence after check-in; it cannot exclude that late snapshot. |
| Managed-image exec | Prepare pending replacement state without changing committed credentials, then commit on the confirmed replacement main-thread check-in. A rejected exec must retain committed state. The selected `Process::notifyCheckin` contains the replacement boundary, but the current malformed-binary test does not exercise cancellation of a pending managed-image replacement. |
| Host boundary | Guest credential changes must not change the native caller's credentials. Guest ownership must come from the shared filesystem object/metadata operations; native `stat` ownership alone does not establish guest ownership. |

The selected [fork path][fork] waits for the child's check-in before returning to the parent. Consequently, a parent change made after `fork()` returns happens after registration. A future boundary test needs controlled ordering around the actual fork and registration paths; a stress loop with no defined ordering cannot assign one expected result to a race. This qualification gap does not justify changing the paired-ID saved-ID rules or introducing an application-specific path.

## Public contracts and unresolved decisions

[Apple's setuid manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setuid.2.html) and [privilege-change guide](https://developer.apple.com/library/archive/documentation/Security/Conceptual/SecureCodingGuide/Articles/AccessControl.html) distinguish real, effective, and saved IDs. The [execve manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html) documents preservation of real IDs and recording effective IDs as saved IDs after executable-mode processing. These public contracts support the effective-only, fork, and exec assertions in the [completion fixture](credential-completion/README.md).

The general `setreuid`/`setregid` saved-ID formula remains unresolved. The [paired-ID review](credential-pairs/SAVED-ID-REVIEW.md) separates the documented SUSv3 contract from newer POSIX requirements and the bounded native observations. Its review receipt intentionally cannot pass the saved-ID runtime gate. Neither the architecture choice nor the implementation under test resolves that contract; no Linux rule or observation-only matrix is adopted here.

## Qualification scope and ownership

The working scope is Root launcher mode with an ordinary native and guest caller. Rootless and NonRoot require separate evidence. The ownership receipt's selected filesystem mode, currently `overlayfs`, is not a launcher-mode receipt and does not prove the mounted backend identity. Milestone 1 owns the launcher's lifecycle, ownership implementation, and runtime mode evidence; this track consumes exact-candidate evidence from that interface without inferring Root mode from filesystem selection.

The sixth candidate did not qualify privileged entry or complete these guest credential cases. Milestone 2 still needs its independent fork/exec coverage and saved-ID review, and milestone 5 still needs its independent normal-path and native package lifecycle evidence. Passing a source review or a synthetic host control cannot fill those runtime gates. Build and test a matched server/RPC/libsystem_kernel cohort and its selected libc together; retain the ordinary host-boundary checks and unchanged upstream sudo as separate requirements.

This review uses public API documentation and the selected Darling source only. No proprietary Apple implementation, restricted cryptographic source, or application-specific compatibility rule informs the change.

[getuid]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/getuid.c
[fork]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/fork.c
[process]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/src/process.cpp
