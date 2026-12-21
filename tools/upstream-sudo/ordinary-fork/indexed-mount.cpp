// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable VM init only. No arguments, configurable paths or fallback.
#include <darlingserver/kernel-overlay.hpp>
#include <cstdio>
#include <sys/mount.h>
#include <unistd.h>

int main(int argc, char**) {
    if (argc != 1 || getppid() != 1 || getuid() != 0 || geteuid() != 0)
        return 1;
    using namespace DarlingServer::PrefixSetup;
    if (mountKernelOverlay<OverlayIndex::Required>(mount,
            "/trial/home/prefix/opt/darling-ownership-contracts",
            "/mnt/lo", "/mnt/upper", "/mnt/work") != 0) {
        std::perror("indexed fixture mount");
        return 1;
    }
    return 0;
}
