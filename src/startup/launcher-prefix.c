/*
This file is part of Darling.

Copyright (C) 2026 Lubos Dolezel

Darling is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

Darling is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with Darling.  If not, see <http://www.gnu.org/licenses/>.
*/

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <poll.h>
#include <signal.h>
#include <sys/syscall.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "launcher-prefix.h"

// The launcher's limit since before the socket paths were bounded.
#define LAUNCHER_PREFIX_MAX_LENGTH 255

size_t launcherMaxPrefixLength(void)
{
	return LAUNCHER_PREFIX_MAX_LENGTH;
}

enum launcher_prefix_check launcherCheckPrefix(const char* prefix)
{
	if (prefix[0] == '\0')
		return LAUNCHER_PREFIX_EMPTY;
	if (prefix[0] != '/')
		return LAUNCHER_PREFIX_RELATIVE;
	if (strlen(prefix) > launcherMaxPrefixLength())
		return LAUNCHER_PREFIX_TOO_LONG;
	return LAUNCHER_PREFIX_OK;
}

const char* launcherPrefixCheckMessage(enum launcher_prefix_check check)
{
	switch (check)
	{
		case LAUNCHER_PREFIX_OK:
			return NULL;
		case LAUNCHER_PREFIX_EMPTY:
			return "The prefix path is empty";
		case LAUNCHER_PREFIX_RELATIVE:
			return "The prefix path must be absolute";
		case LAUNCHER_PREFIX_TOO_LONG:
			return "The prefix path is too long";
	}
	return "The prefix path is not valid";
}

bool launcherGroupIsUserPrivate(gid_t groupGid, const char* groupName, char* const* groupMembers,
	gid_t userGid, const char* userName)
{
	if (groupGid != userGid || strcmp(groupName, userName) != 0)
		return false;

	for (size_t i = 0; groupMembers != NULL && groupMembers[i] != NULL; i++)
	{
		if (strcmp(groupMembers[i], userName) != 0)
			return false;
	}
	return true;
}

bool launcherPrefixModeAcceptable(mode_t mode, bool groupIsUserPrivate)
{
	if (mode & S_IWOTH)
		return false;
	if ((mode & S_IWGRP) && !groupIsUserPrivate)
		return false;
	return true;
}

bool launcherSocketPath(char* out, size_t size, const char* prefix, const char* suffix)
{
	int len;

	if (size == 0)
		return false;

	len = snprintf(out, size, "%s%s", prefix, suffix);
	if (len < 0 || (size_t) len >= size)
	{
		out[0] = '\0';
		return false;
	}
	return true;
}

bool launcherDirSocketPath(char* out, size_t size, int dirfd, const char* suffix)
{
	char dir[32];

	if (dirfd < 0)
	{
		if (size > 0)
			out[0] = '\0';
		return false;
	}

	snprintf(dir, sizeof(dir), "/proc/self/fd/%d", dirfd);
	return launcherSocketPath(out, size, dir, suffix);
}

int launcherConnectUnixSocket(const struct sockaddr_un* addr, unsigned int waitMs)
{
	const struct timespec pause = { .tv_sec = 0, .tv_nsec = 20 * 1000 * 1000 };
	unsigned int waited = 0;

	for (;;)
	{
		int sockfd = socket(AF_UNIX, SOCK_STREAM, 0);
		if (sockfd == -1)
			return -1;

		if (connect(sockfd, (const struct sockaddr*) addr, sizeof(*addr)) == 0)
			return sockfd;

		int err = errno;
		close(sockfd);
		if (err != ECONNREFUSED || waited >= waitMs)
		{
			errno = err;
			return -1;
		}

		nanosleep(&pause, NULL);
		waited += 20;
	}
}

bool launcherPrefixSocketAnswers(const char* prefix, const char* suffix, unsigned int waitMs)
{
	struct sockaddr_un addr;
	int prefixfd, sockfd;

	prefixfd = open(prefix, O_PATH | O_DIRECTORY | O_CLOEXEC);
	if (prefixfd < 0)
		return false;

	memset(&addr, 0, sizeof(addr));
	addr.sun_family = AF_UNIX;
	if (!launcherDirSocketPath(addr.sun_path, sizeof(addr.sun_path), prefixfd, suffix))
	{
		close(prefixfd);
		return false;
	}

	// The path names the socket through this descriptor, so it stays open until the connection is
	// made (as in connectToShellspawn()).
	sockfd = launcherConnectUnixSocket(&addr, waitMs);
	close(prefixfd);
	if (sockfd < 0)
		return false;

	close(sockfd);
	return true;
}

#ifdef DARLING_SUPERVISED_START
extern pid_t launcherCloneServer(int* handle);
#endif

int launcherPrepareServerFork(void)
{
	// SIG_IGN survives exec and makes Linux discard child exit status.
	// Reset it before the server can exit, keeping the signal mask intact.
	struct sigaction action = { .sa_handler = SIG_DFL };
	sigemptyset(&action.sa_mask);
	return sigaction(SIGCHLD, &action, NULL);
}

pid_t launcherForkServer(int* handle)
{
	*handle = -1;
	if (launcherPrepareServerFork() < 0)
		return -1;
#ifdef DARLING_SUPERVISED_START
	return launcherCloneServer(handle);
#else
	pid_t child = fork();
	if (child > 0)
		*handle = launcherOpenProcessHandle(child);
	return child;
#endif
}

// A handle that becomes readable when the process has exited, or -1 when the
// kernel has none (it then falls back to polling the pid).
int launcherOpenProcessHandle(pid_t pid)
{
#ifdef SYS_pidfd_open
	return (int) syscall(SYS_pidfd_open, pid, 0);
#else
	(void) pid;
	return -1;
#endif
}

static pid_t waitServer(pid_t server, int* status)
{
	pid_t result;
	do
		result = waitpid(server, status, WNOHANG);
	while (result < 0 && errno == EINTR);
	return result;
}

static int waitForServerReady(int pipeFd, pid_t server, int handle, int exitWaitMs, int* status, bool bounded)
{
	if (pipeFd < 0 || server <= 0 || exitWaitMs <= 0 || !status)
	{
		errno = EINVAL;
		return -1;
	}
	// A helper can retain the write end after its parent exits. Watch the
	// direct child independently and keep waitpid as the source of status.
	struct pollfd watch[] = {{pipeFd, POLLIN, 0}, {handle, POLLIN, 0}};
	struct timespec started;
	if (bounded && clock_gettime(CLOCK_MONOTONIC, &started) < 0)
		return -1;
	int result = -1;
	for (;;)
	{
		pid_t reaped = waitServer(server, status);
		if (reaped != 0)
		{
			result = reaped == server ? 0 : -1;
			break;
		}
		int timeout = -1;
		if (bounded || watch[0].fd < 0)
		{
			struct timespec now;
			if (clock_gettime(CLOCK_MONOTONIC, &now) < 0)
				break;
			long long elapsed = (now.tv_sec - started.tv_sec) * 1000000000LL
				+ now.tv_nsec - started.tv_nsec;
			if (elapsed / 1000000 >= exitWaitMs)
			{
				errno = ETIMEDOUT;
				break;
			}
			timeout = exitWaitMs - elapsed / 1000000;
		}
		if (handle < 0 && (timeout < 0 || timeout > 50))
			timeout = 50;
		int events = poll(watch, 2, timeout);
		if (events < 0 && errno == EINTR)
			continue;
		if (events < 0)
			break;
		if (watch[1].revents & POLLNVAL)
		{
			errno = EBADF;
			break;
		}
		if (watch[1].revents || !watch[0].revents)
			continue;
		char byte;
		ssize_t count = read(pipeFd, &byte, 1);
		if (count < 0 && errno == EINTR)
			continue;
		if (!count)
		{
			// EOF can precede an ordinary exit. Preserve its status without
			// waiting indefinitely for a live server that closed the pipe.
			if (!bounded && clock_gettime(CLOCK_MONOTONIC, &started) < 0)
				break;
			watch[0].fd = -1;
			continue;
		}
		if (count == 1 && byte == '.')
			result = 1;
		else if (count == 1)
			errno = EPROTO;
		break;
	}
	return result;
}

int launcherWaitForServerReady(int pipeFd, pid_t server, int handle, int exitWaitMs, int* status)
{
	return waitForServerReady(pipeFd, server, handle, exitWaitMs, status, false);
}

int launcherWaitForOwnedServer(int pipeFd, pid_t server, int handle, int exitWaitMs, int* status)
{
	return waitForServerReady(pipeFd, server, handle, exitWaitMs, status, true);
}

// In NonRoot mode the server forks launchd on its main thread after
// assembling the prefix. An unreaped loader can remain its only child.
// This observation can only end a wait in failure. If procfs or pidfds
// are unavailable, keep the ordinary socket and server checks.
bool launcherNonRootInitExited(pid_t server)
{
	char path[80];
	snprintf(path, sizeof(path), "/proc/%d/task/%d/children", server, server);
	FILE* children = fopen(path, "re");
	if (!children)
		return false;
	int child;
	char extra;
	bool single = fscanf(children, "%d %c", &child, &extra) == 1 && feof(children);
	fclose(children);
	if (!single || child <= 0)
		return false;

	struct pollfd pfd = { .fd = launcherOpenProcessHandle(child), .events = POLLIN };
	if (pfd.fd < 0)
		return false;
	bool exited = poll(&pfd, 1, 0) == 1 && (pfd.revents & POLLIN);
	close(pfd.fd);
	return exited;
}

enum launcher_socket_wait launcherWaitForServerSocket(const char* path, pid_t server, int handle, unsigned int waitMs, int* status, bool watchInit)
{
	struct pollfd process = { .fd = handle, .events = POLLIN };
	struct timespec start;
	if (clock_gettime(CLOCK_MONOTONIC, &start) < 0)
		return LAUNCHER_SOCKET_WAIT_FAILED;
	long long nextInitCheck = 0;

	for (;;)
	{
		// A socket path can outlive its server. Check the child after the
		// lookup so an exit during the lookup also takes precedence.
		bool present = faccessat(AT_FDCWD, path, F_OK, AT_EACCESS) == 0;
		pid_t reaped = waitServer(server, status);
		if (reaped == server)
			return LAUNCHER_SOCKET_SERVER_EXITED;
		if (reaped < 0)
			return LAUNCHER_SOCKET_WAIT_FAILED;
		if (present)
			return LAUNCHER_SOCKET_READY;
		struct timespec now;
		if (clock_gettime(CLOCK_MONOTONIC, &now) < 0)
			return LAUNCHER_SOCKET_WAIT_FAILED;
		long long waited = ((now.tv_sec - start.tv_sec) * 1000000000LL + now.tv_nsec - start.tv_nsec) / 1000000;
		if (watchInit && waited >= nextInitCheck)
		{
			if (launcherNonRootInitExited(server))
				return LAUNCHER_SOCKET_INIT_EXITED;
			nextInitCheck = waited + 500;
		}
		if (waited >= waitMs)
			return LAUNCHER_SOCKET_TIMED_OUT;

		// A negative fd preserves timed socket checks on older kernels.
		// A pidfd wakes us on exit, but only waitpid supplies child status.
		int delay = waitMs - waited < 50 ? (int)(waitMs - waited) : 50;
		if (poll(&process, 1, delay) < 0)
		{
			if (errno == EINTR)
				continue;
			return LAUNCHER_SOCKET_WAIT_FAILED;
		}
		if (process.revents & POLLNVAL)
		{
			errno = EBADF;
			return LAUNCHER_SOCKET_WAIT_FAILED;
		}
	}
}
