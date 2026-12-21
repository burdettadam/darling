# First hosted initial Mach-O attempt: core link failure

[Run 47488141176](https://github.com/burdettadam/darling/actions/runs/47488141176),
attempt 1, job `145574464852`, executed root
`a3e3b41f7c14ff997f0fe85ac79b6857bcb5f501`, Server
`2d88fecd0fd10c513c7aee87ca193a47142a2b00` and XNU
`8b96664ca27ff25d5fb7c14fa6d0f6c1d6174f19`.

Dependency preparation, exact recursive source materialization and the initial
image/native contract controls passed. The production core build failed while
linking `dserver_kernel_async_test`. Its source extraction included the updated
`Thread::runBlocking()` implementation but omitted the corresponding
`Server::prepareThreadWake()` and `Server::postThreadWake()` implementations.
The original linker failure is retained in `initial-macho-core-build/build.log`.

The native startup and Mach-O execution step was skipped because its core build
prerequisite failed. **No Mach-O guest ran; this attempt grants no guest, sudo
or production qualification.** The source-built core and its tests must link
successfully before retrying the same initial-execution gate.

The existing offline recovery tool extracted each log group without modifying
its bytes and verified its binding to the recorded workflow and source trees.
`verification.json` records `preserved-pre-vm-failure` and `not-executed`;
`publication.json` binds the exact copied evidence by byte length and SHA-256.
The full job-log identity is retained in the verification receipt. The full job
log was already recovered by the preceding conversation; it was not fetched
again or presented as a successful runtime result.
