// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_SESSION_COMMAND_H
#define DARLING_SESSION_COMMAND_H

#include "session-result.h"

// Guest paths and borrowed, NULL-terminated arguments only. The host owns
// the installation, invoking identity, environment policy and terminal.
enum session_command_kind {
	SESSION_EXECUTE = 1,
	SESSION_LOGIN_SHELL,
};

struct session_command {
	enum session_command_kind kind;
	const char* executable;
	const char* const* argv;
};

// One command per dedicated client process, after startup and the permanent
// privilege drop. The process owns its signal handlers until it exits.
struct session_result session_execute(struct session_command command);

#endif
