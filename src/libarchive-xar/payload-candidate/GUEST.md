# Guest payload qualification

Build the pinned guest backend with DARLING_XAR_TESTS=ON and install the matching runtime. Run the complete guest workflow on a public GitHub-hosted runner. The actual guest target uses the adapter source from the installer submodule. Exercise all 50 payload cases, ten flat packages, 12 XIP fixtures, CLI and GUI regressions, and isolated sudo package installation. No merge until all required checks pass.
