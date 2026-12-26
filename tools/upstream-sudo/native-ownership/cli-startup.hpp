// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <darlingserver/utility.hpp>

namespace CliStartupCheck {

// Borrowed from the launch fixture. Keep all three open through the check.
struct InstalledFiles {
    const DarlingServer::FD& loader;
    const DarlingServer::FD& vchroot;
    const DarlingServer::FD& launchd;
};

// Disposable verifier process only. Permanently drops credentials. Success
// verifies the public copy, never grants admission or replies to a guest.
int verifyStaged(int argc, char** argv);
int verifyInstalled(int argc, char** argv, const InstalledFiles& files);

}
