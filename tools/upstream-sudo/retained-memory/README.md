# Retained-memory native fixture

This source-bound fixture measures a bounded native delivery candidate using
one child process that it creates. It is an experiment, not a public guest
read implementation or a sudo acceptance test.

The optional `--retained-memory-probe` mode in the existing initial Mach-O VM
workflow carries the fixture source and static executable in input format 6.
Historical profile formats remain available. The VM report records actual
observations and their source binding separately from guest execution results.

For a focused unprivileged local observation, use the adjacent `run.py` driver.
Its JSON receipt records source, compilation, execution and the resulting
candidate status. Exit 0 denotes bounded compatibility, exit 2 a provider
limitation, and exit 1 a fixture/setup failure. General runtime qualification
remains false in every case.

The combined hosted run must complete before its profile can be qualified.
See [the milestone status](../READ-DELIVERY-DESIGN-2026-12-08.md).
