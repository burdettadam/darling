// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_LAUNCHER_SESSION_H
#define DARLING_LAUNCHER_SESSION_H

#include "session-command.h"
#include <sys/types.h>

// Single-threaded ordinary owner only. The helper runs in the same mount
// namespace and owns the terminal. Only its parent may notify systemd.
struct session_result launcherRunSession(pid_t server, struct session_command command);

#endif
