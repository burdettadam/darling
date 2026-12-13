# Latest sudo development checkpoint

**Owned standard-descriptor repair preparation is implemented and published.**
The composed candidate built, and its ordinary guest replacement completed.
The separate return/cancel/retry case **failed** at the fixture's observation
check. Its cause remains unresolved; the current follow-up adds diagnostics
without changing authentication, ownership, ordering or acceptance requirements.

Production activation and restricted startup remain **OFF**. Unchanged upstream
sudo remains **NOT_QUALIFIED**. The historical candidate-18 ledger is still
**9 passed / 10 failed / 5 not run**; it was not rerun or rescored.

## Published source

[Server 6210b70](https://github.com/burdettadam/darlingserver/commit/6210b70b0135b9a22d83ce9367322d5deb42cbb0)
adds the private transactional descriptor-plan builder and focused controls.
The ordinary Admit path selects `PreserveExisting`; the unselected `RepairClosed`
mode prepares absent slots from the retained startup null owner. The
[c33fc3d follow-up](https://github.com/burdettadam/darlingserver/commit/c33fc3da5dce40b26d6ab0ae5de174dff38d88c2)
corrects shared host Process models without weakening any ownership assertion.
Both are on `work/sudo-standard-repair-server-20261212`, pinned by root
[8e5d547](https://github.com/burdettadam/darling/commit/8e5d54729c313212bdfe8091561d76cbd98c34e8)
on `work/sudo-managed-exec`. All twelve inventoried typed Process consumers use
retained submission.

## Observed runtime result

[Run 49071460906](https://github.com/burdettadam/darling/actions/runs/49071460906)
tested **8e5d547 / c33fc3d**, selecting only the returning profile. Production
compilation, two native message-queue CTests, seven modeled controls and five
native-return controls passed. Retained case projections show signed, unsigned,
tampered and ordinary replacement completed; the signing refusals are expected.
By the reviewed source route, ordinary replacement exercises `PreserveExisting`.
It does not select `RepairClosed` or qualify privileged execution.

The returning case stopped at its authenticated request/reply observation check,
accompanied by a controller JSON decoding error. It retained no successful returning
stage sequence or fresh replacement capture. The full source binding was recovered
and validated, but the complete result was truncated inside the larger report.
No missing result is reconstructed from projections. The earlier
[run 49070410176](https://github.com/burdettadam/darling/actions/runs/49070410176)
failed during host-model compilation before the VM; both failures remain preserved.

## Short checks and diagnostic follow-up

Real credential-plan controls passed **35/35** against both exact prior and current
implementations. Descriptor/admission controls passed **109** checks in 3.33 seconds;
the complete modified ExecStartup caller passed **31/31** in 4.28 seconds with
modeled admission and a refusing final credential gate. Three corrected host-model
translation units passed syntax compilation in 0.72-1.28 seconds each.

The current follow-up exports a complete returning result within the existing
48 KiB limit and records the observer's first failure code and bounded route
counters on stderr. The actual-logger regression passed its three modeled scenarios
in 0.360 seconds. The changed native fixture passed actual-header syntax compilation
in 3.175 seconds with 106 stable inputs. Independent reviews passed. This follow-up
is published with `[skip ci]` and was not part of the failed guest run.

## Next bounded step

Use the diagnostic candidate in the single returning profile to identify and
correct the first observation failure, then obtain the complete matching
return/cancel/retry witness. No semantic fix to that failure is claimed yet.
Native descriptor installation, observer retirement, saved-ID publication timing,
privileged recovery and full unchanged sudo acceptance remain open. The broader
three-profile matrix was not run in this cycle.

Read the [descriptor preparation record](STANDARD-DESCRIPTOR-REPAIR-2026-12-12.md)
and [guest attempt record](GUEST-EXEC-RETURN-CANCELLATION-2026-12-12.md) for exact
source, evidence and limitations.

Provenance: AI-assisted development using existing project source and public interfaces.
