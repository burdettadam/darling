// SPDX-License-Identifier: GPL-3.0-or-later
#include "launcher-session.h"
#include <errno.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

struct session_result launcherRunSession(struct session_command command)
{
	const struct session_result notSent = { SESSION_NOT_DISPATCHED, 0 };
	const struct session_result lost = { SESSION_TRANSPORT_LOST, 0 };
	if (!session_command_valid(command))
		return notSent;

	// No channel endpoint may become one of the guest standard streams.
	int pair[2];
	if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair))
		return notSent;
	if (pair[0] <= STDERR_FILENO || pair[1] <= STDERR_FILENO) {
		close(pair[0]);
		close(pair[1]);
		return notSent;
	}

	pid_t client = fork();
	if (!client) {
		close(pair[0]);
		if (unsetenv("NOTIFY_SOCKET"))
			_exit(1);
		struct session_result result = session_execute(command);
		ssize_t sent;
		do {
			sent = send(pair[1], &result, sizeof(result), MSG_NOSIGNAL);
		} while (sent < 0 && errno == EINTR);
		// Run the terminal restoration registered by the command client.
		exit(sent == sizeof(result) ? 0 : 1);
	}

	close(pair[1]);
	if (client < 0) {
		close(pair[0]);
		return notSent;
	}
	int status;
	pid_t reaped;
	do {
		reaped = waitpid(client, &status, 0);
	} while (reaped < 0 && errno == EINTR);

	// The local helper and owner are the same binary. One complete result
	// must already be queued. Never infer guest success from waitpid alone.
	struct session_result result;
	ssize_t received;
	do {
		received = recv(pair[0], &result, sizeof(result), MSG_TRUNC | MSG_DONTWAIT);
	} while (received < 0 && errno == EINTR);
	close(pair[0]);
	if (reaped != client || !WIFEXITED(status) || WEXITSTATUS(status) ||
			received != sizeof(result))
		return lost;
	return result;
}
