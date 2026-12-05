# Production-method extraction correction

Server `79cd8ba14bc11d181373a4c2c13a68074908a17c` adds the existing
`Server::prepareThreadWake()` and `Server::postThreadWake()` bodies to the
kernel-async fixture's extracted source. The fixture continues to exercise
production methods. No substitute scheduler implementation or skipped test is
introduced.

`sh tests/run-host.sh kernel_async` reproduced the missing-method link failure
on parent `2d88fecd0fd10c513c7aee87ca193a47142a2b00`. With the correction, the
same command passes all **16** existing checks under UBSan. A small local
CMake harness using the actual Server tests CMakeLists builds
`dserver_kernel_async_test`; CTest passes **1/1**. The first harness attempt
omitted generated `darling-config.h` and failed; that attempt remains here.
The corrected harness generates the header from the root's real template.

`evidence-manifest.json` retains the original byte counts and SHA-256 digests
of the seven copied logs. This evidence covers host fixture linkage and
behavior. The complete production core and initial Mach-O execution require
the separately recorded hosted run.
