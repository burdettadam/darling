# Latest sudo development checkpoint

**The guest returning-exec cancellation-and-retry integration is implemented and
published. The new actual guest runtime witness remains NOT EXECUTED.** Focused
profile and modeled-controller checks passed, along with short actual-header
C++ syntax checks. Production activation and restricted startup remain **OFF**.
Full unchanged sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.

Read the [guest cancellation/retry record](GUEST-EXEC-RETURN-CANCELLATION-2026-12-12.md)
for the implementation, validation and remaining acceptance. The preceding
[native return observer](NATIVE-EXEC-RETURN-OBSERVER-2026-12-12.md) and
[capture-refusal](NATIVE-REPLACEMENT-CAPTURE-REFUSAL-2026-12-12.md) records remain
unchanged. All twelve inventoried typed Process consumers use retained submission.

## Published source

[Root 3320b95](https://github.com/burdettadam/darling/commit/3320b95c3091f2d906805334a2238cc6fc0f21b4)
on `work/sudo-managed-exec` pins
[Server 9a942fe](https://github.com/burdettadam/darlingserver/commit/9a942fe49ebcada9f6f06bff04ae7aa980152f43).
The guest control is a separate preceding root commit. This checkpoint update is
reporting only. The Server change is confined to its existing host test helper.

The new five-case profile joins authenticated Checkout/Bind A, an actual native
E2BIG return, the exact cancellation acknowledgment and a held unchanged original
image before allowing fresh attempt B=2. Both selections join the same
installation-retained payload digest and size; their native carriers are observed
independently. Existing profiles, production behavior and result bounds are
preserved.

## Short-cycle validation

Six selected profile/plumbing controls passed. Seven final modeled receipt and
controller controls passed in 0.032 seconds of unittest time. Both changed native
translation units passed actual-header GCC syntax checks in 2.98 and 3.00 seconds,
with 20-second command caps. These checks establish source/interface and modeled
contract behavior; they do not establish the new guest runtime witness.

No new long CI or VM run was performed. Earlier failed attempts and superseded
reviews remain preserved. The next acceptance step is the separate guest
return/cancel/retry profile on the matching built runtime. Saved-ID timing,
privileged recovery and full sudo qualification remain separate.

Provenance: AI-assisted development using existing project source and public interfaces.
