# Retained memory feasibility probe

This standalone native experiment operates only on its own child and its own
anonymous mappings. It launches no Darling runtime, changes no credentials or
host configuration, and provides no interface for selecting a different target.

```sh
python3 tools/upstream-sudo/retained-memory/run.py --output /absolute/new/receipt.json
```

The driver uses an available C compiler, strict warnings and a 30-second runtime
deadline. It preserves the exact source/driver hashes, compiler outcome and raw
native observation, including the actual real/effective/saved user and group IDs.
The fixture requires equal, nonzero IDs and no supplementary groups; it never
changes them. Existing receipts are never replaced. The executable and child live
in a private temporary build/process group; all descriptor and child lifetimes
are retired. No files are installed.

| Exit | Meaning |
| --- | --- |
| 0 | This bounded anonymous-memory profile was compatible; production remains unqualified. |
| 2 | A measured provider limitation, such as permission override or unavailable same-address exec observation. |
| 1 | Fixture, compilation or capture failure; no compatibility result. |
| 124 | Runtime deadline; no compatibility result. |

The candidate requires short positive delivery before a protected page, no write
to `PROT_NONE` or read-only pages, and a memory fault for an unmapped destination.
After exec, the old memory descriptor must not modify the replacement image,
including a requested reuse of the same address. A new memory descriptor opened
through the retained process directory is deliberately a separate address-space
selection. After exit neither memory descriptor may deliver bytes. Actual PID
number reuse is not forced or claimed by this fixture.

An ordinary host with forced proc-memory writes is expected to report a provider
limitation. Do not weaken the controls or modify host settings to obtain a pass.
The optional Composefs VM profile adds `--retained-memory-probe` to an existing
initial Mach-O invocation. It binds this source and its static PIE executable,
requests `proc_mem.force_override=never` only on the disposable VM command line,
and checks the complete observed command line and both executable hashes. The
probe runs as the ordinary VM actor with real/effective/saved UID/GID 1001 and no
supplementary groups. Historical profiles keep their original boot arguments.

The raw result is preserved at `retained_memory_probe` in `guest-report.json`
and copied to the host `report.json` after validation. The separate
`retained_memory_anonymous_qualified` flag requires successful permission,
count, image-binding and post-exit controls. Both `runtime_qualified` and
`special_vma_qualified` remain false. This does not prove arbitrary special-VMA
behavior or Darling's authenticated capture and cursor-commit joins. See the
[design and primary sources](../READ-DELIVERY-DESIGN-2026-12-08.md).
