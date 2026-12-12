# Latest sudo development checkpoint

**Stable image callback accounting passed hosted validation. Runtime
`fcb6135934c6607299b65d66fadddeb598567341`, selecting Server
`4892354235180329b2dcea62e228e77542724e91`, passed all 32 shared focused groups,
two independent production core builds, both native message tests in each
profile, and all five ordinary plus four inverse VM cases. Production activation
and restricted startup remain OFF. Full unmodified sudo remains NOT_QUALIFIED:
9 passed / 10 failed / 5 not run.**

Read [the image callback accounting record](IMAGE-LIFETIME-2026-12-12.md) for
implementation, validation and evidence limits. The preceding
[inverse lifetime and callback foundation](INVERSE-LIFETIME-2026-12-12.md),
[native deallocation](NATIVE-DEALLOCATION-2026-12-11.md),
[upstream synchronization](UPSTREAM-SYNC-2026-12-11.md) and
[native-context implementation](NATIVE-CONTEXT-LIFETIME-2026-12-11.md)
records remain available.

## Tested runtime source

Use `work/sudo-managed-exec` on `burdettadam/darling`. The tested runtime is
[fcb6135934c6607299b65d66fadddeb598567341](https://github.com/burdettadam/darling/commit/fcb6135934c6607299b65d66fadddeb598567341),
tree `2970eab5d3aa40930d180a4f48b624bff862adc9`, extending documentation checkpoint
`1dac45d97113c4dd31aa35a27fca4f3903a8e3a2`. It changes only the Server gitlink.

| Component | Commit |
| --- | --- |
| Server | `4892354235180329b2dcea62e228e77542724e91` |
| XNU | `cbe353c67b2b6bb9f2829d68db0a7984a917bc3f` |
| dyld | `64b0df92d6844e12d9a59480d2315052098454db` |
| Libc | `17773d855960ebfc35169fadb7060c89c46037fa` |
| Libinfo | `754c0b57b1b9c06a037478efa8fb15a8e51499e4` |
| Libutil | `423b1cc3da30228714511ba1deca8d228401a697` |
| Certificates | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| liblzma | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |

Server branch `work/sudo-image-lifetime-20261212` contains implementation
`6b5adcb4d93882579002374bdf28db6f5d63c5b1` followed by the fixture-only historical
capability guard correction at the selected commit. Both the previous
`work/sudo-callback-lifecycle-20261212` branch and the older managed-exec branch
are preserved. PR #2831's branch remains at
`e90c7efd507719a14f83a31f6870991bb04a01ad`. This increment opens no upstream PR.

## Delivered behavior

A Process now keeps a stable image-lifetime parent over its sibling admission
domains. Accepted callbacks remain accounted across failed and canceled
checkout attempts, including late enrollment through a retained old selection.
Actual replacement selection publishes a fresh parent with the new image
identity. Death invalidates publication before retiring the current parent.
Exact replacement-attempt and Bind domains remain independent.

Selected checkout revalidates its captured parent before credential planning;
legacy checkout creates and publishes its sibling under the same Process lock.
No public API, production seal caller, wait, retry policy or new guest errno was
added. Parent activity includes temporary enrollment reservations; callback idle
does not prove completion publication, capture destruction or entire-image
quiescence.

## Latest completed validation

[Run 48987124843](https://github.com/burdettadam/darling/actions/runs/48987124843),
attempt 1, completed successfully at the exact runtime source above.

| Gate | Ordinary profile | Inverse profile |
| --- | --- | --- |
| Shared focused controls | 32 groups passed | Intentionally run once in ordinary |
| Actual production core, `stubs: false` | Built | Built independently |
| Native message CTests | Both executed and passed | Both executed and passed |
| Ordered VM cases | 5/5 completed | 4/4 completed |

The ordinary profile retained signed execution, unsigned/tampered refusal,
ordinary replacement and replacement with stderr closed. Both replacement cases
observed exact predecessor Task/Thread frees before guest resume and current
context survival. The inverse profile retained predecessor references through
successor exit, observed current frees, then predecessor frees and separate C++
Process/Thread weak expiration. All required inverse controls and case cleanup
observations passed. Observation phases describe combined pairs, not individual
free timestamps or Task-versus-Thread ordering.

Local new accounting controls first failed 14 assertions against the previous
production implementation. The final exec suite passed 234 checks; ordinary
lifetime passed 12, region lookup emitted 46 PASS lines including setup, and
filesystem passed 625/625. The new direct aggregation assertions are host
controls with explicit seams; the unchanged guest cases provide integration
regressions. Actual Process source also passed bounded GCC syntax checking.
The preserved default-sanitizer attempt reported unsupported LeakSanitizer
execution under ptrace; matching lifetime UBSan runs passed.

The complete available decoded logs, nine byte-complete printed reports per
job and every bounded case projection are retained. Native bodies were printed
as head/tail excerpts only; their omitted middles and full build inventories
were not reconstructed. The detailed record distinguishes actual receipt sizes,
source-bound live validation and the limits of independently recovered evidence.
This reporting checkpoint changes Markdown only and is distinct from the tested
runtime commit.

## Qualification and next work

Production activation and restricted startup remain **OFF**. Full unmodified
sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**. Broader native
retirement, Mach-observer/reset, selected-fork and application/privilege gates
remain separate.

Next: introduce an explicit internal refused-submission outcome that retains
owners, starting with the two read-delivery helpers. Production sealing still
requires a defined result for otherwise-current refusal and a proven failed
handoff recovery contract. Cancellation acknowledgment alone does not prove
the predecessor resumed.

## Preserved validation history

The previous callback foundation and inverse lifetime profiles passed at
runtime `1104fe65d75fae33175ea482b528d734a03af0ba` in
[run 48974659196](https://github.com/burdettadam/darling/actions/runs/48974659196).
The preceding native predecessor-deallocation baseline passed at
`2b1a8568851d7a9c81c34b859636760618cd699c` in
[run 48932628770](https://github.com/burdettadam/darling/actions/runs/48932628770).

Earlier failed and canceled integration attempts, their corrections, and the
upstream synchronization history remain in the
[previous checkpoint record](https://github.com/burdettadam/darling/blob/1dac45d97113c4dd31aa35a27fca4f3903a8e3a2/tools/upstream-sudo/LATEST-CHECKPOINT.md)
and private recovery evidence. They have not been reclassified as successful.
