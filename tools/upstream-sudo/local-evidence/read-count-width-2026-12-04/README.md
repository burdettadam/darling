# Read/pread count-width correction

XNU `2c7ac55e4b9cf98e49ddcf375f988784413fb727` follows parent
`8b96664ca27ff25d5fb7c14fa6d0f6c1d6174f19` and preserves the public `size_t`
byte count through the existing read/pread wrappers and BPF read hook. Native
result temporaries now retain `long`; the shared read declaration replaces an
independent declaration in `simple.c`.

`baseline.log` records a request for 4,294,967,313 bytes reaching the native
boundary as 17 through the actual generic C syscall dispatcher and production
`sys_pread_nocancel`. `corrected.log` records the same request reaching that
boundary unchanged. The controlled boundary returns seven bytes in both cases;
neither test attempts a multi-gigabyte allocation or kernel transfer.

`sh darling/tests/read-count/run-host.sh cc` passes **34 checks**. It compiles
the production generic dispatcher and all four read/pread wrappers. The
controlled native boundary checks width, large offsets, cancellation versus
noncancelable dispatch, and error conversion. The controlled BPF hook checks
full count forwarding and existing native fallback, not BPF device behavior.
`manifest.json` binds all three logs by byte count and SHA-256.

The initial Mach-O workflow now invokes this focused control before the full
core build. Source inspection covers the unchanged architecture bridges; only
the Linux x86-64 C fixture has executed locally. The production Mach-O build,
guest assembly, 32-bit and ARM64 runtime acceptance remain separate. The
paused RPC acknowledgment call site is byte-identical, and public managed
filesystem routing stays dormant.

The source and tests follow Apple's public
[read/pread interface](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/read.2.html)
and the existing Darling dispatcher/cancellation paths. No restricted Apple
source, binary inspection or third-party implementation was used.
