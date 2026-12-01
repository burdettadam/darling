# Credential follow-up from the upstream sudo experiment

## Evidence

[CI run 46605281404](https://github.com/burdettadam/darling/actions/runs/46605281404) built unchanged upstream sudo 1.9.17p2 against Darling and executed a guest credential probe. The probe reported **six failures in 48 checks**: `seteuid(1)` changed the reported real UID; `setegid(1)` changed the reported real GID; and `setreuid(0, 1)` changed the reported real UID. Each transition also changed the file ownership returned by `stat()`, producing the other three failures.

Ordinary invocation of upstream sudo rejected the reported file ownership. A [second clean run](https://github.com/burdettadam/darling/actions/runs/46609050934/job/142509233319) used the full guest mode format and reported `104755` for the executable: the setuid bit remained set. Starting upstream sudo through Darling's existing sudo reached another failure: both sudo and visudo received `EACCES` opening the host-root-owned, mode-0440 sudoers file. Fixing reported metadata or guest credential values does not grant host filesystem access, authenticate a user, or establish that upstream sudo works.

The runtime baseline is Darling `bfd3cae463fd45a4cfd1b164d438e68b73e35ab6`, with XNU component `bca1777f5070e5c477780861cda2346511f03043` and darlingserver `3604875f2d3fa46985e914650d23ce124f99ac27`. The reviewed current pins, XNU `721dad4c7d1d5f7b95ad7a74d7b7148deb97ea73` and darlingserver `b116ade177273bb4edbf8d717cd234a8b87d1191`, retain the credential collapse.

## Source findings and public contract

In XNU, `darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/getuid.c` caches one UID/GID pair. The real and effective getters read that same pair; their setters share `__setuidgid()`.

In darlingserver, `scripts/generate-rpc-wrappers.py` defines the `uidgid` RPC; `src/call.cpp` forwards it to `dtape_task_uidgid()` in `duct-tape/src/task.c`. That function updates effective-ID audit-token fields 1 and 2. It does not maintain separate real or saved IDs. Server policy checks also use this pair as the effective identity.

Libc pin `9f761b94f48513692bb0dd7c30b948ceb7bd6843` builds `compat-43/setreuid.c` and `setregid.c`. Those wrappers explicitly avoid changing real IDs and cache saved IDs locally. Therefore, making the current `(0, 1)` case pass would not demonstrate general `setreuid()` correctness.

[Apple's setuid manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setuid.2.html) and [privilege-change guide](https://developer.apple.com/library/archive/documentation/Security/Conceptual/SecureCodingGuide/Articles/AccessControl.html) distinguish real, effective, and saved IDs: effective-only setters preserve the other values. The [setreuid manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setreuid.2.html) documents separate real/effective arguments and unchanged-value sentinels. The [execve manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html) documents preservation of real IDs and recording effective IDs as saved IDs after executable-mode processing. These are public interface contracts, not copied implementation code.

## Recommended coordinated fix

Keep real, effective, and saved UID/GID state authoritative in the server. Add a typed credential-operation RPC and atomically validate and apply each transition. Update guest syscall handlers and libc wrappers to use that state, while keeping server authorization checks on effective IDs. Preserve unsigned-ID handling and update Mach-message credential tokens consistently.

Fork and exec must be included: copy a coherent credential snapshot into children, preserve process-wide visibility across threads, and apply successful-exec saved-ID changes at the confirmed exec transition. Any client cache needs explicit fork handling. A client-only real-ID variable would leave these paths inconsistent.

Build a matched server/RPC/libsystem_kernel cohort; libc wrapper changes also require libsystem_c. Validate effective-only changes, general real/effective changes, failed transitions, fork inheritance, cross-thread visibility, and successful versus failed exec. Expand assertions to the selected policy rather than treating the existing 48 checks as complete coverage.

## Decisions before implementation

Maintainers need to choose whether this change preserves today's permissive guest-ID emulation or enforces Darwin privilege rules. Strict enforcement would break Darling's current fake-sudo transition from an ordinary guest identity to guest root unless a trusted entry mechanism is designed first.

Guest set-ID executable behavior also needs an explicit contract that preserves the host-user security boundary. Ambiguous saved-ID and legacy ABI behavior should be checked against the intended Darwin target. None of these decisions should be resolved through application-name exceptions, weakened host permissions, or altered Linux credentials.
