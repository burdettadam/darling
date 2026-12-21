# Counted guest-memory implementation: focused local evidence

Source base: XNU `55a8753bc9a8580f121e6eab9ba9a444f536e9c6`. The owned source
manifest binds the final uncommitted implementation, controls and documentation.
No public read/pread wrapper or paused acknowledgment implementation changed;
the before/after boundary hashes match. No commit or push was performed.

## Captured results

| Attempt | Result | Scope |
| --- | --- | --- |
| baseline-readonly-adapter | 65 checks, zero failures | Existing adapter before source edits. |
| adapter-common-join-attempt-1 | 65 checks, zero failures | Existing adapter with the new common module and private guest operation linked. |
| memory-attempt-1 | 29 checks, 17 failures | Genuine self-copy paths returned EPERM; original attempt preserved. |
| memory-attempt-2 | 30 checks, 18 failures | Adds explicit non-dumpable self-copy; same native EPERM restriction. This is the final memory test revision. |
| adapter-guest-attempt-1 | 102 checks, 8 failures | Controlled source peer plus genuine native destination delivery. All eight failing checks require allowed process_vm transfer/fault semantics. |
| final-diff-check | Exit 0 | Whitespace/error-marker check only. |

The direct native probe independently called Linux self process_vm_readv and
process_vm_writev through libc syscall, without the production helper. Both
returned -1/EPERM with an unchanged destination. The process reported Seccomp=2
and one filter. This establishes the local environment limitation; it is not a
passing native transfer qualification. No fallback, skip, relaxed expected
errno, source bypass or fabricated successful copy was added.

The common bounds/zero/terminal-error controls and adapter source-refusal,
malformed-reply, zero-admission, routing and no-retry controls execute here.
Actual successful and page-fault memory behavior remains for the hosted native
and confined actual Server/VM profile. No sanitizer execution is claimed for
this new revision, and no broad regression suite was run.

## Final focused commands

From the XNU worktree:

```sh
sh darling/tests/user-memory/run-host.sh cc
sh darling/tests/readonly-descriptor/run-host.sh /path/to/matching/darlingserver cc
```

Expected complete totals are 30 and 102 checks respectively, with zero failures.
Each attempt has an adjacent metadata JSON recording its exact command, working
directory, exit status and log digest. Source remains uncommitted for root
integration. The actual Server fixture must link the production common module
and perform its own real RPC/delivery/cursor checks.
