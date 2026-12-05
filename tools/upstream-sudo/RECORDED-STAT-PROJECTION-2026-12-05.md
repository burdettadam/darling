# Recorded stat projection — 5 December 2026

Candidate XNU [`b0d3a1ddac51b385d4db54188b3d3bf49b6c8029`](https://github.com/burdettadam/darling-xnu/commit/b0d3a1ddac51b385d4db54188b3d3bf49b6c8029),
with unchanged Server `64dd31278ead816afef83c889e5c1e6f25672b08`, adds a dormant projection from explicitly
supplied guest-policy values to the regular-file legacy and wide Darwin stat
layouts. Missing source groups, out-of-range fields and invalid timestamps
refuse before output publication. Wide stat requires explicit birth time;
legacy does not contain that field. Reserved fields are zero. The converter
does not derive identity from a native pipe, replace ownership with caller
credentials or equate content revision with st_gen.

This is a private trusted-buffer converter, not a public stat ABI or guest
metadata policy. It does not assign devices, choose timestamp/block semantics,
invent a creation time, or activate file routing. The host fixture compiles
the production code against selected declarations from the pinned public
headers with their primitive types mapped on Linux x86_64. No ARM64/32-bit
guest, complete SDK, full Mach-O build or Composefs VM is executed. Public
stat, statfs, getattrlist, sequential delivery and sudo remain unqualified.

Focused native validation pending.
