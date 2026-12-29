// SPDX-License-Identifier: GPL-3.0-or-later
#include "launcher-session.h"
#include <errno.h>
#include <sys/wait.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static struct session_result reply;
static int stopServer = -1;

struct session_result session_execute(struct session_command command)
{
	if (getenv("NOTIFY_SOCKET") || strcmp(command.argv[0], "probe"))
		_exit(2);
	if (stopServer >= 0) {
		alarm(8);
		signal(SIGTERM, SIG_IGN);
		if (write(stopServer, ".", 1) != 1)
			_exit(3);
		for (;;)
			pause();
	}
	if (reply.outcome == SESSION_UNKNOWN)
		_exit(0); // A helper exit without a guest reply must fail.
	return reply;
}

int main(void)
{
	const char* args[] = { "probe", NULL };
	struct session_command command = {
		.version = SESSION_COMMAND_VERSION, .kind = SESSION_EXECUTE,
		.executable = "/guest/probe", .argv = args,
	};
	if (setenv("NOTIFY_SOCKET", "owner", 1))
		return 1;
	int channel[2];
	if (pipe(channel))
		return 7;
	pid_t server = fork();
	if (server < 0)
		return 8;
	if (!server) {
		close(channel[1]);
		char byte;
		_exit(read(channel[0], &byte, 1) == 1 ? 42 : 1);
	}
	close(channel[0]);
	const struct session_result cases[] = {
		{ SESSION_EXITED, 0 }, { SESSION_LEGACY_STATUS, 0 },
		{ SESSION_EXITED, 128 + SIGTERM }, { SESSION_SIGNALED, SIGTERM },
		{ SESSION_TRANSPORT_LOST, 0 }, { SESSION_NOT_DISPATCHED, 0 },
	};
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
		reply = cases[i];
		struct session_result actual = launcherRunSession(server, command);
		if (actual.outcome != reply.outcome || actual.value != reply.value)
			return 2;
	}
	if (!getenv("NOTIFY_SOCKET") || strcmp(getenv("NOTIFY_SOCKET"), "owner"))
		return 3;
	reply = (struct session_result){ SESSION_UNKNOWN, 0 };
	if (launcherRunSession(server, command).outcome != SESSION_TRANSPORT_LOST)
		return 4;
	command.version++;
	if (launcherRunSession(server, command).outcome != SESSION_NOT_DISPATCHED)
		return 5;
	command.version = SESSION_COMMAND_VERSION;
	command.argv = NULL;
	if (launcherRunSession(server, command).outcome != SESSION_NOT_DISPATCHED)
		return 6;
	command.argv = args;
	stopServer = channel[1];
	alarm(5);
	if (launcherRunSession(server, command).outcome != SESSION_TRANSPORT_LOST)
		return 9;
	alarm(0);
	if (launcherRunSession(server, command).outcome != SESSION_NOT_DISPATCHED)
		return 10;
	close(channel[1]);
	int status;
	if (waitpid(server, &status, 0) != server || !WIFEXITED(status) || WEXITSTATUS(status) != 42)
		return 11;
	if (waitpid(-1, &status, WNOHANG) != -1 || errno != ECHILD)
		return 12;
	return 0;
}
