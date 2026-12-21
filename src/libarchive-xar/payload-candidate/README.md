# Archive consolidation

The installer and XIP use the shared libarchive backend. Published dependency pins:

- libarchive 3b4887af7c0dbe554f5ba6e09e87eb4e9b47f195 (3.8.11 with GZIP integrity and PBZX support).
- installer b1f6f61d49e3041c7417f72e7a4bbff663b7106b (direct CPIO, GZIP and PBZX adapter and hardlink creation).

No copied implementations or build-tree overlays are needed. The test sources remain in Darling. Run the exact-pin host workflows and the guest qualification before merging this cleanup branch to the active sudo branch. No private Apple code was used.

Previous staged milestones and test evidence remain in Git history.
