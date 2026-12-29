// SPDX-License-Identifier: GPL-3.0-or-later
#include "android-shm.h"
#include <errno.h>
#include <fcntl.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

// XNU already encodes guest names into one POSIX component. The host
// provisions a dedicated directory for this installation, outside the
// guest prefix. Never derive its location from the guest environment.
static int directory(const char* name)
{
	if (!name || name[0] != '/' || !name[1] || strchr(name + 1, '/') ||
			!strcmp(name + 1, ".") || !strcmp(name + 1, "..")) {
		errno = EINVAL;
		return -1;
	}
	const char* path = DARLING_ANDROID_SHM_DIR;
	if (path[0] != '/') {
		errno = ENOTSUP;
		return -1;
	}
	int fd = open(path, O_DIRECTORY | O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
	if (fd < 0)
		return -1;
	struct stat st;
	if (fstat(fd, &st) < 0 || st.st_uid != geteuid() || (st.st_mode & 077)) {
		close(fd);
		errno = EACCES;
		return -1;
	}
	return fd;
}

int mldr_shm_open(const char* name, int flags, unsigned short mode)
{
	if ((flags & ~(O_RDWR | O_CREAT | O_EXCL | O_TRUNC | O_CLOEXEC)) ||
			((flags & O_TRUNC) && !(flags & O_RDWR))) {
		errno = EINVAL;
		return -1;
	}
	int fd = directory(name);
	if (fd < 0)
		return -1;
	int result = openat(fd, name + 1, flags | O_NOFOLLOW | O_CLOEXEC, mode & 0777);
	int error = errno;
	close(fd);
	errno = error;
	return result;
}

int mldr_shm_unlink(const char* name)
{
	int fd = directory(name);
	if (fd < 0)
		return -1;
	int result = unlinkat(fd, name + 1, 0);
	int error = errno;
	close(fd);
	errno = error;
	return result;
}
