# Command manual metadata focused evidence

The new actual-producer fixture covers 139 command-family outputs plus the
new shared core section-6 manual directory. Its complete fixture has 151
entries, including 138 regular files. Native bytes and permissions are compared
with the unchanged selected producers, as an ordinary user in private stages.

The first attempt ran five cases: three passed and two failed because the test
adapter flattened the literal unmatched `[` filename into a CMake list. No
producer was changed. The corrected adapter preserves each argument separately;
only those two cases were rerun and passed. Five existing tests affected by the
core directory addition also passed. Original suite stdout, commands and source
hashes are retained. The child-command files are receipts; they do not replace
or claim to contain the complete original output files in scratch.

There was no guest execution, production activation, normal whole-image census,
or broad historical log/acceptance validation. The sudo replacement remains
NOT_QUALIFIED. See the command-manual policy document for selection, provenance,
negative controls and fixture limits.
