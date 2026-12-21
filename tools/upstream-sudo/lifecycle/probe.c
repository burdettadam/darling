/* Ordinary guest prefix creation and persistence contract; no sudo bootstrap. */
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int fail(const char *message)
{
	fprintf(stderr, "FAIL: guest lifecycle: %s (errno=%d)\n", message, errno);
	return 1;
}

static int number(const char *text, unsigned long *value)
{
	char *end;
	if (!text[0] || text[0] < '0' || text[0] > '9')
		return 0;
	errno = 0;
	*value = strtoul(text, &end, 10);
	return !errno && !*end && *value > 0 && *value < UINT_MAX;
}

int main(int argc, char **argv)
{
	unsigned long uid, gid;
	struct stat st;
	char contents[65];
	size_t done = 0;
	int create, fd;
	if (argc != 6 || (strcmp(argv[1], "fresh") && strcmp(argv[1], "existing")) ||
		strlen(argv[3]) != 64 || !number(argv[4], &uid) || !number(argv[5], &gid))
		return fail("invalid contract arguments");
	if (getuid() != uid || geteuid() != uid || getgid() != gid || getegid() != gid)
		return fail("entry is not the intended ordinary guest identity");
	create = !strcmp(argv[1], "fresh");
	fd = open(argv[2], (create ? O_WRONLY | O_CREAT | O_EXCL : O_RDONLY) | O_NOFOLLOW, 0600);
	if (fd < 0)
		return fail("cannot open the exact lifecycle marker");
	if (create) {
		while (done < 64) {
			ssize_t count = write(fd, argv[3] + done, 64 - done);
			if (count < 0 && errno == EINTR)
				continue;
			if (count <= 0)
				return fail("cannot write lifecycle marker");
			done += (size_t)count;
		}
		if (fsync(fd))
			return fail("cannot synchronize lifecycle marker");
	} else {
		while (done < sizeof(contents)) {
			ssize_t count = read(fd, contents + done, sizeof(contents) - done);
			if (count < 0 && errno == EINTR)
				continue;
			if (count < 0)
				return fail("cannot read lifecycle marker");
			if (!count)
				break;
			done += (size_t)count;
		}
		if (done != 64 || memcmp(contents, argv[3], 64))
			return fail("marker bytes did not survive shutdown and restart");
	}
	if (fstat(fd, &st) || !S_ISREG(st.st_mode) || (st.st_mode & 07777) != 0600 ||
		st.st_uid != uid || st.st_gid != gid || st.st_size != 64)
		return fail("marker metadata does not match ordinary guest creation");
	if (close(fd))
		return fail("marker close failed");
	printf("PASS: guest-lifecycle.%s uid=%lu gid=%lu marker=%s\n", argv[1], uid, gid, argv[3]);
	return 0;
}
