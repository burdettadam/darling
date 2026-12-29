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

// In-process contract. Never pass borrowed pointers across a host boundary.
enum { SESSION_COMMAND_VERSION = 1 };
struct session_command {
	unsigned version;
	enum session_command_kind kind;
	const char* executable;
	const char* const* argv;
};

static inline int session_command_valid(struct session_command command)
{
	if (command.version != SESSION_COMMAND_VERSION)
		return 0;
	switch (command.kind) {
		case SESSION_EXECUTE:
			return command.executable && *command.executable && command.argv && command.argv[0];
		case SESSION_LOGIN_SHELL:
			return !command.executable;
		default:
			return 0;
	}
}

// One command per dedicated client process, after startup and the permanent
// privilege drop. The process owns its signal handlers until it exits.
struct session_result session_execute(struct session_command command);

#endif
