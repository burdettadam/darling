/* Read-only host observer. Reuse the launcher's real namespace checks. */
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/vfs.h>
#include <unistd.h>

#include "launcher-server.h"

static int fail(const char *message)
{
	fprintf(stderr, "FAIL: lifecycle mode observation: %s (errno=%d)\n", message, errno);
	return 1;
}

static ssize_t read_record(int directory, const char *name, char *bytes, size_t capacity)
{
	int fd = openat(directory, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
	ssize_t length;
	if (fd < 0)
		return -1;
	do {
		length = read(fd, bytes, capacity - 1);
	} while (length < 0 && errno == EINTR);
	close(fd);
	if (length < 0 || (size_t)length == capacity - 1)
		return -1;
	bytes[length] = 0;
	return length;
}

static int ids(const char *status, const char *field, unsigned int expected)
{
	unsigned int real, effective, saved, fs;
	const char *line = strstr(status, field);
	if (!line || (line != status && line[-1] != '\n') ||
		sscanf(line + strlen(field), "%u %u %u %u", &real, &effective, &saved, &fs) != 4)
		return 0;
	return real == expected && effective == expected && saved == expected && fs == expected;
}

int main(int argc, char **argv)
{
	unsigned long uid, gid, pid;
	char *end, path[PATH_MAX], record[16384];
	int prefixfd, processfd, nsfd = -1, imagefd;
	ssize_t length;
	struct stat executable, userns, mountns, server_userns, server_mountns;
	struct statfs filesystem;
	if (argc != 5 || geteuid() != 0 || argv[1][0] != '/' || argv[2][0] != '/')
		return fail("expected prefix, installed server and ordinary UID/GID under read-only sudo");
	errno = 0;
	uid = strtoul(argv[3], &end, 10);
	if (errno || *end || !uid || uid >= UINT_MAX)
		return fail("invalid ordinary UID");
	errno = 0;
	gid = strtoul(argv[4], &end, 10);
	if (errno || *end || !gid || gid >= UINT_MAX)
		return fail("invalid ordinary GID");
	prefixfd = open(argv[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
	if (prefixfd < 0 || read_record(prefixfd, ".init.pid", record, sizeof(record)) < 1)
		return fail("missing prefix server PID");
	close(prefixfd);
	errno = 0;
	pid = strtoul(record, &end, 10);
	if (errno || *end || pid <= 1 || pid > INT_MAX)
		return fail("invalid prefix server PID");
	if (snprintf(path, sizeof(path), "/proc/%lu", pid) >= (int)sizeof(path))
		return fail("process path overflow");
	processfd = open(path, O_PATH | O_DIRECTORY | O_CLOEXEC);
	if (processfd < 0 || stat(argv[2], &executable) ||
		stat("/proc/self/ns/user", &userns) || stat("/proc/self/ns/mnt", &mountns))
		return fail("cannot pin server and observer namespaces");
	length = read_record(processfd, "cmdline", record, sizeof(record));
	if (length < 0 || !launcherServerCommandLineMatchesPrefix(record, (size_t)length, argv[1]))
		return fail("server does not belong to this exact prefix");
	if (read_record(processfd, "status", record, sizeof(record)) < 0 ||
		!ids(record, "Uid:", (unsigned int)uid) || !ids(record, "Gid:", (unsigned int)gid))
		return fail("server has not retained the ordinary native boundary");
	if (launcherOpenServerMountNs(processfd, &executable, &userns, &mountns, &nsfd) != LAUNCHER_SERVER_OK)
		return fail("server does not have the Root launcher namespace shape");
	if (fstatat(processfd, "ns/user", &server_userns, 0) || fstat(nsfd, &server_mountns) ||
		server_userns.st_dev != userns.st_dev || server_userns.st_ino != userns.st_ino)
		return fail("server is in a different user namespace");
	/* /proc/PID/root resolves in that pinned process's mount namespace. This
	 * observes the mounted object independently of the configured fs mode. */
	if (snprintf(path, sizeof(path), "root%s", argv[1]) >= (int)sizeof(path))
		return fail("mounted prefix path overflow");
	imagefd = openat(processfd, path, O_PATH | O_DIRECTORY | O_CLOEXEC);
	if (imagefd < 0 || fstatfs(imagefd, &filesystem))
		return fail("cannot inspect the mounted prefix");
	close(imagefd);
	close(nsfd);
	close(processfd);
	printf("{\"format\":1,\"launcher_mode\":\"Root\",\"server_pid\":%lu,"
		"\"native_uid\":%lu,\"native_gid\":%lu,"
		"\"observer_userns\":[%ju,%ju],\"server_userns\":[%ju,%ju],"
		"\"observer_mountns\":[%ju,%ju],\"server_mountns\":[%ju,%ju],"
		"\"mount_owner_matches_userns\":true,\"installed_server_matches\":true,"
		"\"prefix_matches\":true,\"filesystem_magic\":%ju}\n",
		pid, uid, gid, (uintmax_t)userns.st_dev, (uintmax_t)userns.st_ino,
		(uintmax_t)server_userns.st_dev, (uintmax_t)server_userns.st_ino,
		(uintmax_t)mountns.st_dev, (uintmax_t)mountns.st_ino,
		(uintmax_t)server_mountns.st_dev, (uintmax_t)server_mountns.st_ino,
		(uintmax_t)filesystem.f_type);
	return 0;
}
