// SPDX-License-Identifier: GPL-3.0-or-later
#include "android-shm.h"
#undef NDEBUG
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void)
{
	const char* name = "/encoded%2Fname";
	const char* dir = DARLING_ANDROID_SHM_DIR;
	assert(mkdir(dir, 0700) == 0);
	assert(mldr_shm_open("/..", O_RDONLY, 0) == -1 && errno == EINVAL);
	assert(mldr_shm_unlink("/a/b") == -1 && errno == EINVAL);
	assert(chmod(dir, 0755) == 0);
	assert(mldr_shm_open(name, O_CREAT | O_RDWR, 0600) == -1 && errno == EACCES);
	assert(chmod(dir, 0700) == 0);
	int fd = mldr_shm_open(name, O_CREAT | O_EXCL | O_RDWR, 0600);
	assert(fd >= 0 && fcntl(fd, F_GETFD) == FD_CLOEXEC);
	assert(mldr_shm_open(name, O_CREAT | O_EXCL | O_RDWR, 0600) == -1 && errno == EEXIST);
	long size = sysconf(_SC_PAGESIZE);
	assert(size > 0 && ftruncate(fd, size) == 0);
	char* data = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	assert(data != MAP_FAILED && close(fd) == 0);
	data[0] = 42;
	pid_t child = fork();
	assert(child >= 0);
	if (!child) {
		assert(munmap(data, size) == 0);
		fd = mldr_shm_open(name, O_RDWR, 0);
		assert(fd >= 0);
		data = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
		assert(data != MAP_FAILED && data[0] == 42);
		assert(mldr_shm_unlink(name) == 0);
		data[0] = 43;
		_exit(0);
	}
	int status;
	assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status));
	assert(mldr_shm_open(name, O_RDONLY, 0) == -1 && errno == ENOENT);
	assert(data[0] == 43 && munmap(data, size) == 0);
	assert(rmdir(dir) == 0);
	return 0;
}
