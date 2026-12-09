# Next managed-exec milestone

8 December 2026. Planning note only; managed exec and unchanged sudo remain
unqualified. Current results are in [LATEST-CHECKPOINT.md](LATEST-CHECKPOINT.md).

## Implementation scope

Use the existing checkout, replacement-registration and completion lifecycle.
Carry the selected executable, recorded guest metadata, image contents, cwd and
descriptor behavior through that lifecycle. Reuse the existing credential and
loader mechanisms. Keep application policy in unchanged sudo and its plugins.

The signed initial-image fixture supplies a controlled bootstrap caller. A later
managed exec is needed to demonstrate entry from an ordinary guest identity;
initial guest-root launch does not establish that result.

## Existing integration points

| Repository | Reuse |
| --- | --- |
| Server | `src/process.cpp`: checkout, replacement and completion methods. |
| Server | `src/process-filesystem.cpp`: selected filesystem context and exec cleanup. |
| Server | `src/filesystem-path-resolver.cpp` and `src/filesystem-authority.cpp`: executable selection and recorded metadata. |
| Server | `duct-tape/src/task-credentials.c`: guest credential updates. |
| XNU | `darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c`: public exec entry. |
| Root | `src/startup/mldr/mldr.c` and `initial_image.c`: loader handoff. |
| Root | `tools/upstream-sudo/policy`: existing direct-policy acceptance cases. |

The current file-I/O foundation Server and XNU trees are published at
`77c975b8c1e412d17db07835888e8ccec5d2ad54` and
`76621b59879579216af99ec412a9e3035f8f28af` respectively. The dormant open slice
does not yet cover the ordinary read, non-CLOEXEC descriptor and spawn file-action
behavior used by the existing execution path.

## Acceptance order

1. Complete the required public file I/O from the [read-delivery milestone](READ-DELIVERY-DESIGN-2026-12-08.md).
2. Verify ordinary managed exec, completion and existing cwd/descriptor behavior.
3. Verify recorded executable identity behavior with the independent guest contracts.
4. Run unchanged sudo's existing `direct-root` policy case from an ordinary caller.
5. Run the corresponding policy-denial cases and remaining direct-policy matrix.
6. Continue the separate authentication, session and full replacement acceptance work.

Use the existing general APIs and acceptance runner. Preserve original outcomes
and record the exact source tuple for every actual guest run.
