// SPDX-License-Identifier: GPL-3.0-or-later
#include "launcher-session.h"
#include "launcher-prefix.h"
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

// The foreground owner is the only reaper of both children. Leave the
// server wait status to the owner and never wait on unrelated children.
static bool serverRunning(pid_t server)
{
	siginfo_t info = { 0 };
	int rc;
	do {
		rc = waitid(P_PID, server, &info, WEXITED | WNOHANG | WNOWAIT);
	} while (rc < 0 && errno == EINTR);
	return rc == 0 && !info.si_pid;
}

static pid_t reapClient(pid_t client, int* status, int flags)
{
	pid_t result;
	do {
		result = waitpid(client, status, flags);
	} while (result < 0 && errno == EINTR);
	return result;
}

static bool waitForClient(pid_t server, pid_t client, int* status)
{
	struct pollfd children[] = {
		{ launcherOpenProcessHandle(server), POLLIN, 0 },
		{ launcherOpenProcessHandle(client), POLLIN, 0 },
	};
	// As in launcherWaitForServerReady, fall back to checking the direct
	// children periodically on kernels without pidfds.
	int timeout = children[0].fd < 0 || children[1].fd < 0 ? 50 : -1;
	pid_t done = 0;
	for (;;) {
		done = reapClient(client, status, WNOHANG);
		if (done || !serverRunning(server) || (poll(children, 2, timeout) < 0 && errno != EINTR))
			break;
	}
	for (int i = 0; i < 2; ++i)
		if (children[i].fd >= 0)
			close(children[i].fd);
	if (done)
		return done == client;

	// The server disappeared during dispatch. Allow normal terminal
	// restoration first, but a wedged helper cannot hold up recovery.
	kill(client, SIGTERM);
	for (int i = 0; i < 50; ++i) {
		if (reapClient(client, status, WNOHANG))
			return false;
		usleep(10000);
	}
	kill(client, SIGKILL);
	reapClient(client, status, 0);
	return false;
}

struct session_result launcherRunSession(pid_t server, struct session_command command)
{
	const struct session_result notSent = { SESSION_NOT_DISPATCHED, 0 };
	const struct session_result lost = { SESSION_TRANSPORT_LOST, 0 };
	if (!session_command_valid(command) || server <= 0 || !serverRunning(server))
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

	// A forced stop can bypass the helper's normal terminal cleanup.
	struct termios original;
	bool terminal = tcgetattr(STDIN_FILENO, &original) == 0;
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
	bool completed = waitForClient(server, client, &status);
	if (terminal && (!completed || !WIFEXITED(status)))
		tcsetattr(STDIN_FILENO, TCSANOW, &original);

	// The local helper and owner are the same binary. One complete result
	// must already be queued. Never infer guest success from waitpid alone.
	struct session_result result;
	ssize_t received;
	do {
		received = recv(pair[0], &result, sizeof(result), MSG_TRUNC | MSG_DONTWAIT);
	} while (received < 0 && errno == EINTR);
	close(pair[0]);
	if (!completed || !WIFEXITED(status) || WEXITSTATUS(status) ||
			received != sizeof(result))
		return lost;
	return result;
}
