# Latest sudo development checkpoint

**Owned standard-descriptor repair preparation is implemented and published.**
The existing ordinary Admit path now uses the shared transactional plan builder;
the internal repair mode prepares closed slots from the retained startup null
owner. Focused descriptor, credential and complete-caller controls passed.
Production activation and restricted startup remain **OFF**.
Full unchanged sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.

Read the [descriptor preparation record](STANDARD-DESCRIPTOR-REPAIR-2026-12-12.md)
for this increment's source, validation and boundaries. Actual guest
returning-exec cancellation/retry remains **NOT EXECUTED**. The first focused
attempt,
[run 49070410176](https://github.com/burdettadam/darling/actions/runs/49070410176)
at root **cb3ce1a** / Server **9a942fe**, stopped during compilation because
older host Process models used a different pending-image map value type.
That failure is retained; the guest phase was skipped. The
[implementation record](GUEST-EXEC-RETURN-CANCELLATION-2026-12-12.md), preceding
[native return observer](NATIVE-EXEC-RETURN-OBSERVER-2026-12-12.md) and
[capture-refusal](NATIVE-REPLACEMENT-CAPTURE-REFUSAL-2026-12-12.md) records remain
unchanged. All twelve inventoried typed Process consumers use retained submission.

## Published source

[Server 6210b70](https://github.com/burdettadam/darlingserver/commit/6210b70b0135b9a22d83ce9367322d5deb42cbb0)
on `work/sudo-standard-repair-server-20261212` supplies the descriptor builder and
focused controls. The root continuation on `work/sudo-managed-exec` pins its
[c33fc3d follow-up](https://github.com/burdettadam/darlingserver/commit/c33fc3da5dce40b26d6ab0ae5de174dff38d88c2),
which corrects the shared host Process map and membership-only test seeds.
The failed first guest-run attempt retained the earlier source composition.

The five-case profile requires authenticated Checkout/Bind A, an actual native
E2BIG return, the exact cancellation acknowledgment and a held unchanged original
image before allowing fresh attempt B=2. Both selections join the same
installation-retained payload digest and size; their native carriers are observed
independently. Existing profiles, production behavior and result bounds are
preserved.

## Short-cycle validation

The real credential-plan controls passed 35/35 against both the exact prior and
current implementations. Candidate descriptor/admission controls passed 109
checks in 3.33 seconds; the complete modified ExecStartup caller passed 31/31
controls in 4.28 seconds with modeled admission and a refusing final credential
gate. Independent source review found no blocker. These are component results,
not a privileged guest transition.

The shared-model correction reproduced the same sole type error in all three
affected translation units against the old source; all three corrected units
passed syntax compilation in 0.72-1.28 seconds each. No production code or
exact-image ownership assertion was changed by that correction.

Only the explicitly selected returning guest profile was started, with a
45-minute job ceiling; the broader three-profile matrix was not run. Earlier
failed attempts and superseded reviews remain preserved. Native descriptor-table
authority, observer retirement, saved-ID timing, privileged recovery and full
sudo qualification remain separate.

Provenance: AI-assisted development using existing project source and public interfaces.
