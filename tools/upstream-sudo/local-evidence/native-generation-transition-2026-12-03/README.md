# Native generation transition checkpoint

This package accompanies the published server implementation
`c15daa9ecc1c68585e2d0b6bb12a99bf3494d020` (tree
`47ac81156b64beb82a525e70d502bb96fe088583`, parent
`04fca0b245fa390097d953e4212bb5284856433d`) and its root integration.
The root parent is metadata checkpoint
`6dba5be2353725c06bd8a6310c7b7d68d2636399`.

- [Focused development evidence](focused/README.md) preserves the 45 transaction,
  28 reader/native-preflight and 17 existing ownership controls, their original
  failures, scoped repairs, source hashes and model/native distinctions.
- [Normal integration](normal/README.md) records the first passing configure,
  actual server/reader build and five selected CTests on frozen local root
  `8796b888b383b125b1add12600174655b153940d`. Its generated binary revision stays
  bound to that tested implementation; final publication adds reports/evidence.

Each subdirectory's `COMMITTED-FILES.json` describes the bytes actually committed
there. The focused original-package manifest is explicitly historical: temporary
diagnostic source and ELF are omitted, with the source hash and original location
retained separately. Original command output is preserved without trimming.

The transaction is dormant. No native-root success, production activation,
whole-image census, guest execution, hosted job or historical log validation is
claimed. Unchanged upstream sudo remains **NOT_QUALIFIED**. See the
[results report](../../NATIVE-GENERATION-TRANSITION-RESULTS-2026-12-03.md) for the
implementation boundary and remaining roadmap gates.
