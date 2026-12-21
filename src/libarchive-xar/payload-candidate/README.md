# Archive consolidation

The installer and XIP use the shared libarchive backend. Published dependency pins:

- libarchive 3b4887af7c0dbe554f5ba6e09e87eb4e9b47f195 (3.8.11 with GZIP integrity and PBZX support).
- installer d82acbf17e1960ccfbd922bdd8e25a68fa3604d5 (direct CPIO, GZIP and PBZX adapter and hardlink creation).

No copied implementations or build-tree overlays are needed. The test sources remain in Darling. Run the exact-pin host workflows and the guest qualification before merging this cleanup branch to the active sudo branch. No private Apple code was used.

Previous staged milestones and test evidence remain in Git history.
