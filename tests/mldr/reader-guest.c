// SPDX-License-Identifier: GPL-3.0-or-later
// Run inside Darling. Probe the running image before timing any child.
#include <errno.h>
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#include <mach/mach_time.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

extern char** environ;
static volatile unsigned char zero_fill[128 * 1024];
static volatile unsigned char initialized = 73;

static int mapped_as(uintptr_t address, const char* permissions)
{
	FILE* maps = fopen("/Volumes/SystemRoot/proc/self/maps", "r");
	if (!maps)
		return 0;
	char line[1024], prot[5];
	unsigned long long start, end;
	int found = 0;
	while (fgets(line, sizeof(line), maps)) {
		if (sscanf(line, "%llx-%llx %4s", &start, &end, prot) == 3 &&
		    start <= address && address < end) {
			found = !strncmp(prot, permissions, 3);
			break;
		}
	}
	fclose(maps);
	return found;
}

static int check_image(void)
{
	const struct mach_header* header = _dyld_get_image_header(0);
#if defined(__x86_64__)
	const int cpu = CPU_TYPE_X86_64;
#elif defined(__arm64__)
	const int cpu = CPU_TYPE_ARM64;
#else
#error A native 64-bit guest is required
#endif
	if (_dyld_image_count() < 2 || !header || header->magic != MH_MAGIC_64 ||
	    header->cputype != cpu || header->filetype != MH_EXECUTE ||
	    !mapped_as((uintptr_t)check_image, "r-x") ||
	    !mapped_as((uintptr_t)&initialized, "rw-") ||
	    !mapped_as((uintptr_t)&zero_fill[sizeof(zero_fill) - 1], "rw-") ||
	    initialized != 73)
		return 1;
	for (size_t i = 0; i < sizeof(zero_fill); ++i)
		if (zero_fill[i])
			return 1;
	zero_fill[sizeof(zero_fill) - 1] = ++initialized;
	return zero_fill[sizeof(zero_fill) - 1] != 74;
}

static int measure(int samples)
{
	mach_timebase_info_data_t scale;
	if (mach_timebase_info(&scale) || !scale.denom)
		return 1;
	// Warm both images, then alternate which command goes first per pair
	// so time-dependent changes in the guest affect both workloads.
	char* paths[] = { "/usr/bin/true", "/usr/bin/false" };
	for (int i = 0; i < 2 * (samples + 1); ++i) {
		int expected = (i ^ (i >> 1)) & 1;
		char* path = paths[expected];
		char* args[] = { path, NULL };
		pid_t pid, result;
		int status;
		uint64_t start = mach_absolute_time();
		int error = posix_spawn(&pid, path, NULL, NULL, args, environ);
		if (error) {
			fprintf(stderr, "%s failed to spawn (%s)\n", path, strerror(error));
			return 1;
		}
		do {
			result = waitpid(pid, &status, 0);
		} while (result < 0 && errno == EINTR);
		uint64_t elapsed = mach_absolute_time() - start;
		if (result != pid || !WIFEXITED(status) || WEXITSTATUS(status) != expected || !elapsed)
			return 1;
		if (i >= 2)
			printf("%s %.3f ms\n", path, (double)elapsed * scale.numer / scale.denom / 1e6);
	}
	return 0;
}

int main(int argc, char** argv)
{
	char* end = NULL;
	long samples = argc == 2 ? strtol(argv[1], &end, 10) : 0;
	if (samples < 1 || samples > 1000 || *end) {
		fprintf(stderr, "usage: %s SAMPLES (1..1000)\n", argv[0]);
		return 2;
	}
	if (check_image()) {
		fputs("Guest image, permissions or zero fill failed\n", stderr);
		return 1;
	}
	if (measure(samples))
		return 1;
	puts("PASS");
	return 0;
}
