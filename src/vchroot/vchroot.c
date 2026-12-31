#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <string.h>

extern int __darling_vchroot(int dfd);

static int install_native_root(const char* directory, const char* target)
{
	char buf[4096];
	int length = snprintf(buf, sizeof(buf), "%s%s", directory, target);
	if (length < 0 || (size_t)length >= sizeof(buf))
		return 5;

	if (access(buf, F_OK) != 0)
	{
		fprintf(stderr, "Target executable not found: %s\n", buf);
		return 5;
	}

	int dfd = open(directory, O_RDONLY | O_DIRECTORY);
	if (dfd == -1)
	{
		perror("open");
		return 1;
	}

	if (fchdir(dfd) == -1)
	{
		perror("fchdir");
		return 2;
	}

	if (__darling_vchroot(dfd) < 0)
	{
		perror("vchroot");
		return 3;
	}

	close(dfd);
	return 0;
}

int main(int argc, const char** argv)
{
	if (argc < 3)
	{
		fprintf(stderr, "vchroot <dir> <binary> [args...]\n");
		return 1;
	}

	// In observed startup the server has already installed the native
	// prefix and cwd. Only execv can resolve and admit the guest image.
	if (strcmp(argv[1], "--managed-root") == 0)
	{
		if (argc < 4 || argv[2][0] != '/' || !argv[2][1] || argv[3][0] != '/')
			return 5;
		++argv; // Keep the original target and all its arguments.
	}
	else
	{
		int error = install_native_root(argv[1], argv[2]);
		if (error)
			return error;
	}

	// Darling's system root (see mldr) is only needed for this binary and
	// shouldn't be passed down
	unsetenv("__DARLING_SYSTEM_ROOT");

	execv(argv[2], (char * const *) argv+2);
	perror("execv");

	return 4;
}
