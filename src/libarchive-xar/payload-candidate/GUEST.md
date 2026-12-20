# Guest payload qualification

This is an opt-in guest backend milestone, not production installer cutover.
The PBZX fork branch exists at work/pbzx-chunk-decoding, based on the exact GZIP
fix. Until its qualified changes can be committed and pinned directly, the
same patch is applied only in the build tree. The original submodule is never
modified.

Configure the regular Darling build with:

    -DDARLING_ARCHIVE_CONSOLIDATION=ON -DDARLING_XAR_TESTS=ON

Build the guest-payload-probe target and the matching Darling runtime, then
install the runtime with the usual guest build procedure. Run against a
dedicated disposable DPREFIX:

    PBZX_EXPERIMENTAL=1 sh src/libarchive-xar/payload-candidate/guest-payload.sh /absolute/build /absolute/fixtures

Use the matching installed guest backend; the runner requires a Mach-O
executable and exercises all 50 CPIO/GZIP/PBZX adapter cases, including corrupt
trailing PBZX after CPIO EOF. The host-only CMake staging test checks initial
and repeat configure against the complete patched upstream tree.

The default guest build and the installer CLI/GUI source lists are unchanged.
The installer still uses its legacy CPIO/GZIP/PBZX classes. Do not remove them
until the Mach-O probe, physical inode links, a complete package installation
and a real XIP fixture pass. In particular, a successful host test is not a
guest runtime test. A direct fork pin will allow removing StagePBZX.cmake.
