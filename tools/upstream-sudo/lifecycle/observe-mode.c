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
#ifdef PAM_BACKING_OBSERVER
#include <grp.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#endif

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

struct mount_observation {
	unsigned long id;
	char point[PATH_MAX];
	char type[128];
	char source[PATH_MAX];
	char options[16384];
	char super_options[16384];
};

/* mountinfo escapes whitespace and backslashes as three octal digits. */
static int mount_token(char *output, size_t capacity, const char *input)
{
	size_t used = 0;
	while (*input) {
		unsigned char value = (unsigned char)*input++;
		if (value == '\\') {
			if (input[0] < '0' || input[0] > '7' || !input[1] ||
				input[1] < '0' || input[1] > '7' || !input[2] ||
				input[2] < '0' || input[2] > '7')
				return 0;
			unsigned int decoded = (unsigned int)(input[0] - '0') * 64 +
				(unsigned int)(input[1] - '0') * 8 + (unsigned int)(input[2] - '0');
			if (decoded == 0 || decoded > 255)
				return 0;
			value = (unsigned char)decoded;
			input += 3;
		}
		if (used + 1 >= capacity)
			return 0;
		output[used++] = (char)value;
	}
	output[used] = 0;
	return used != 0;
}

static int mount_line(char *line, unsigned long wanted, struct mount_observation *output)
{
	char *end, *separator, *save = NULL, *left[6], *right[3];
	errno = 0;
	unsigned long found = strtoul(line, &end, 10);
	if (errno || end == line || *end != ' ' || found != wanted)
		return 0;
	separator = strstr(end, " - ");
	if (!separator)
		return -1;
	*separator = 0;
	for (size_t index = 0; index < 6; ++index) {
		left[index] = strtok_r(index ? NULL : line, " ", &save);
		if (!left[index])
			return -1;
	}
	save = NULL;
	for (size_t index = 0; index < 3; ++index) {
		right[index] = strtok_r(index ? NULL : separator + 3, " \n", &save);
		if (!right[index])
			return -1;
	}
	if (strtok_r(NULL, " \n", &save))
		return -1;
	struct mount_observation candidate = { .id = found };
	if (!mount_token(candidate.point, sizeof(candidate.point), left[4]) ||
		!mount_token(candidate.options, sizeof(candidate.options), left[5]) ||
		!mount_token(candidate.type, sizeof(candidate.type), right[0]) ||
		!mount_token(candidate.source, sizeof(candidate.source), right[1]) ||
		!mount_token(candidate.super_options, sizeof(candidate.super_options), right[2]))
		return -1;
	*output = candidate;
	return 1;
}

static int observe_mount(int processfd, int imagefd, const char *prefix, struct mount_observation *output)
{
	char name[64], record[4096], *end;
	unsigned long mount_id = 0;
	if (snprintf(name, sizeof(name), "/proc/self/fdinfo/%d", imagefd) >= (int)sizeof(name) ||
		read_record(AT_FDCWD, name, record, sizeof(record)) < 0)
		return 0;
	char *field = strstr(record, "mnt_id:");
	if (!field || (field != record && field[-1] != '\n'))
		return 0;
	errno = 0;
	mount_id = strtoul(field + strlen("mnt_id:"), &end, 10);
	if (errno || !mount_id || *end != '\n')
		return 0;
	/* fdinfo mnt_id is the conventional mount ID used by mountinfo. The
	 * opened image descriptor keeps that mount alive throughout this read. */
	int fd = openat(processfd, "mountinfo", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
	if (fd < 0)
		return 0;
	FILE *stream = fdopen(fd, "r");
	if (!stream) {
		close(fd);
		return 0;
	}
	char line[65536];
	size_t total = 0;
	int matches = 0, valid = 1;
	while (fgets(line, sizeof(line), stream)) {
		size_t length = strlen(line);
		total += length;
		if (!length || line[length - 1] != '\n' || total > 4 * 1024 * 1024) {
			valid = 0;
			break;
		}
		int result = mount_line(line, mount_id, output);
		if (result < 0 || (result && ++matches != 1)) {
			valid = 0;
			break;
		}
	}
	if (ferror(stream))
		valid = 0;
	fclose(stream);
	return valid && matches == 1 && strcmp(output->point, prefix) == 0;
}

static void json_string(const char *value)
{
	putchar('"');
	for (const unsigned char *byte = (const unsigned char *)value; *byte; ++byte) {
		if (*byte == '"' || *byte == '\\')
			printf("\\%c", *byte);
		else if (*byte < 0x20 || *byte >= 0x7f)
			printf("\\u%04x", *byte);
		else
			putchar(*byte);
	}
	putchar('"');
}

#ifdef PAM_BACKING_OBSERVER
int inspect_pam_backing(int nsfd, int merged, int upper, int work, int journal, int catalogs, int receipt, int home_receipt,
	const char *source, const char *run, const char *control_path);
int inspect_pam_writable(int fixturefd, uint64_t mount, uid_t uid, gid_t gid);
int check_pam_writable_store(int fixturefd, uint64_t mount, uid_t uid, gid_t gid, int resume);
int check_pam_published_store(int fixturefd, uint64_t mount, uid_t uid, gid_t gid,
	int catalog, const char *declarations, const char *payloads);

enum ordinary_probe { PROBE_IDENTITY, PROBE_STORE_WRITE, PROBE_STORE_RESUME, PROBE_PUBLISHED_RESUME };

struct writable_projection {
	int catalog;
	char declarations[65];
	char payloads[65];
};

static int private_child(int directory, const char *name)
{
	int fd = openat(directory, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
	struct stat info;
	if (fd < 0)
		return -1;
	if (fstat(fd, &info) || info.st_uid || info.st_gid || (info.st_mode & 07777) != 0700) {
		close(fd);
		return -1;
	}
	return fd;
}

static int observe_pam_backing(int nsfd, int imagefd, int prefixfd, const char *name,
	const char *source, const char *run)
{
	static const char label[] = ".darling-backing.";
	char control[sizeof(label) + 8 + sizeof("/control")];
	if (strncmp(name, label, sizeof(label) - 1) ||
		strlen(name) != sizeof(label) - 1 + 8 ||
		strspn(name + sizeof(label) - 1, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789") != 8)
		return fail("invalid backing control name");
	if (snprintf(control, sizeof(control), "%s/control", name) >= (int)sizeof(control))
		return fail("backing control path overflow");
	int work = openat(prefixfd, "..", O_PATH | O_DIRECTORY | O_CLOEXEC);
	int journal = work < 0 ? -1 : private_child(work, "account-transaction");
	int catalogs = journal < 0 ? -1 : private_child(journal, "guest-metadata");
	int receipt = journal < 0 ? -1 : openat(journal, "mount-observation",
		O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC);
	if (catalogs < 0 || receipt < 0)
		return fail("private account declarations unavailable");
	int home_receipt = openat(journal, "stopped-home-scope", O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC);
	int result = inspect_pam_backing(nsfd, imagefd, prefixfd, work, journal, catalogs, receipt, home_receipt,
		source, run, control);
	if (home_receipt >= 0)
		close(home_receipt);
	close(receipt);
	close(catalogs);
	close(journal);
	close(work);
	if (result) {
		errno = -result;
		return fail("direct account declaration lookup failed");
	}
	puts("Live PAM declaration matched; unlisted and native upper objects were refused.");
	return 0;
}

static int open_observer_directory(void)
{
	static const char prefix[] = "/tmp/darling-pam-observer.";
	static const char alphanum[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
	char executable[PATH_MAX];
	struct stat self, installed;
	ssize_t length = readlink("/proc/self/exe", executable, sizeof(executable) - 1);
	if (length != sizeof(prefix) - 1 + 8 + sizeof("/observe") - 1)
		return -1;
	executable[length] = 0;
	if (strncmp(executable, prefix, sizeof(prefix) - 1) ||
		strspn(executable + sizeof(prefix) - 1, alphanum) != 8 ||
		strcmp(executable + sizeof(prefix) - 1 + 8, "/observe"))
		return -1;
	executable[sizeof(prefix) - 1 + 8] = 0;
	int temporary = open("/tmp", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
	if (temporary < 0)
		return -1;
	int directory = private_child(temporary, executable + sizeof("/tmp/") - 1);
	close(temporary);
	if (directory < 0)
		return -1;
	if (stat("/proc/self/exe", &self) ||
		fstatat(directory, "observe", &installed, AT_SYMLINK_NOFOLLOW) ||
		self.st_dev != installed.st_dev || self.st_ino != installed.st_ino) {
		close(directory);
		return -1;
	}
	return directory;
}

static int open_writable_projection(int prefixfd, const char *name, const char *source, const char *run,
	uid_t uid, gid_t gid, struct writable_projection *output)
{
	int directory = open_observer_directory();
	if (directory < 0)
		return -1;
	int catalog = openat(directory, "writable-catalog", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
	int receipt = openat(directory, "writable-observation", O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
	close(directory);
	int result = -1;
	struct stat prefix, projection, record;
	char expected[512], contents[768];
	if (catalog < 0 || receipt < 0 || fstat(prefixfd, &prefix) || fstat(catalog, &projection) ||
		fstat(receipt, &record) || projection.st_uid || projection.st_gid ||
		projection.st_mode != (S_IFDIR | 0555) || record.st_uid || record.st_gid ||
		record.st_nlink != 1 || record.st_mode != (S_IFREG | 0600) ||
		record.st_size <= 0 || record.st_size >= (off_t)sizeof(contents))
		goto out;
	int count = snprintf(expected, sizeof(expected),
		"darling-pam-writable-observation 1\n%s\n%s\n%s\n%u\n%u\n%llu\n%llu\n%llu\n%llu\n",
		source, run, name, (unsigned)uid, (unsigned)gid,
		(unsigned long long)prefix.st_dev, (unsigned long long)prefix.st_ino,
		(unsigned long long)projection.st_dev, (unsigned long long)projection.st_ino);
	if (count < 0 || (size_t)count >= sizeof(expected))
		goto out;
	ssize_t length;
	do {
		length = pread(receipt, contents, sizeof(contents), 0);
	} while (length < 0 && errno == EINTR);
	if (length != record.st_size || length < count || memcmp(expected, contents, count) ||
		memchr(contents, 0, length))
		goto out;
	contents[length] = 0;
	const char *field = contents + count;
	const size_t widths[] = {64, 64, 64, 32, 64};
	for (size_t i = 0; i < sizeof(widths) / sizeof(widths[0]); ++i) {
		if (strspn(field, "0123456789abcdef") != widths[i] || field[widths[i]] != '\n')
			goto out;
		if (i == 0)
			memcpy(output->declarations, field, 64);
		if (i == 1)
			memcpy(output->payloads, field, 64);
		field += widths[i] + 1;
	}
	if (*field)
		goto out;
	output->declarations[64] = 0;
	output->payloads[64] = 0;
	output->catalog = catalog;
	result = 0;
out:
	if (receipt >= 0)
		close(receipt);
	if (catalog >= 0 && result)
		close(catalog);
	return result;
}

static int run_ordinary_probe(int fixture, uint64_t mount, uid_t uid, gid_t gid, enum ordinary_probe phase,
	const struct writable_projection *projection)
{
	const char *label = phase == PROBE_IDENTITY ? "identity" :
		phase == PROBE_PUBLISHED_RESUME ? "published store resume" :
		projection ? "published store write" : phase == PROBE_STORE_WRITE ? "store write" : "store resume";
	pid_t child = fork();
	if (child == 0) {
		/* Keep only the selected inert fixture and log streams. Any writable
		 * authority is opened after the permanent drop. */
		if (projection) {
			int held_fixture = fcntl(fixture, F_DUPFD_CLOEXEC, 5);
			int held_catalog = fcntl(projection->catalog, F_DUPFD_CLOEXEC, 5);
			if (held_fixture < 0 || held_catalog < 0 ||
				dup3(held_fixture, 3, O_CLOEXEC) < 0 || dup3(held_catalog, 4, O_CLOEXEC) < 0)
				_exit(125);
		} else if (fixture != 3 && dup3(fixture, 3, O_CLOEXEC) < 0) {
			_exit(125);
		}
		if (close_range(projection ? 5 : 4, UINT_MAX, 0) ||
			setgroups(0, NULL) || setresgid(gid, gid, gid) || setresuid(uid, uid, uid) ||
			prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
			_exit(125);
		int result;
		if (phase == PROBE_IDENTITY) {
			result = inspect_pam_writable(3, mount, uid, gid);
		} else {
			int scope = openat(3, "store-probe", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
			if (scope < 0)
				result = -errno;
			else if (projection)
				result = check_pam_published_store(scope, mount, uid, gid, 4,
					projection->declarations, projection->payloads);
			else
				result = check_pam_writable_store(scope, mount, uid, gid,
					phase == PROBE_STORE_RESUME || phase == PROBE_PUBLISHED_RESUME);
		}
		if (result)
			dprintf(STDERR_FILENO, "Ordinary mounted fixture %s: refused (%d)\n", label, -result);
		_exit(result != 0);
	}
	int status;
	pid_t waited;
	do {
		waited = child < 0 ? -1 : waitpid(child, &status, 0);
	} while (child > 0 && waited < 0 && errno == EINTR);
	if (waited < 0 || !WIFEXITED(status) || WEXITSTATUS(status) == 125)
		fprintf(stderr, "Ordinary mounted fixture %s: probe could not run\n", label);
	else if (!WEXITSTATUS(status)) {
		printf("Ordinary mounted fixture %s: checked\n", label);
		fflush(stdout);
		return 0;
	}
	return -1;
}

static void observe_ordinary_fixture(int imagefd, const char *name, uint64_t mount,
	uid_t uid, gid_t gid, int store, const struct writable_projection *projection)
{
	int fixture = openat(imagefd, name, O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
	struct stat info;
	if (fixture < 0 || fstat(fixture, &info) || info.st_uid != uid || info.st_gid != gid ||
		(info.st_mode & 07777) != 0700) {
		if (fixture >= 0)
			close(fixture);
		fputs("Ordinary mounted fixture identity: inert directory unavailable\n", stderr);
		return;
	}
	if (!store)
		run_ordinary_probe(fixture, mount, uid, gid, PROBE_IDENTITY, NULL);
	else if (!run_ordinary_probe(fixture, mount, uid, gid, PROBE_IDENTITY, NULL) &&
		!run_ordinary_probe(fixture, mount, uid, gid, PROBE_STORE_WRITE, projection))
		run_ordinary_probe(fixture, mount, uid, gid, projection ? PROBE_PUBLISHED_RESUME : PROBE_STORE_RESUME, NULL);
	close(fixture);
}
#endif

int main(int argc, char **argv)
{
	unsigned long uid, gid, pid;
	char *end, path[PATH_MAX], record[16384];
	int prefixfd, processfd, nsfd = -1, imagefd;
	ssize_t length;
	struct stat executable, userns, mountns, server_userns, server_mountns;
	struct statfs filesystem;
	struct mount_observation mounted;
	int with_mount_info = argc == 6 && strcmp(argv[5], "--mount-info") == 0;
	int with_pam_backing = 0;
#ifdef PAM_BACKING_OBSERVER
	int with_pam_published = argc == 9 && strcmp(argv[5], "--pam-published-store") == 0;
	int with_pam_store = with_pam_published || (argc == 9 && strcmp(argv[5], "--pam-writable-store") == 0);
	with_pam_backing = with_pam_store || (argc == 9 && strcmp(argv[5], "--pam-backing") == 0);
	if (with_pam_backing) {
		static const char suffix[] = "/direct-contracts/prefix";
		size_t length = strlen(argv[1]);
		size_t run_digits = strspn(argv[8], "0123456789");
		struct stat self;
		if (length <= sizeof(suffix) - 1 ||
			strcmp(argv[1] + length - sizeof(suffix) + 1, suffix) ||
			strcmp(argv[2], "/usr/bin/darlingserver") ||
			strlen(argv[7]) != 40 || strspn(argv[7], "0123456789abcdef") != 40 ||
			!run_digits || argv[8][run_digits] != ':' || !argv[8][run_digits + 1] ||
			argv[8][run_digits + 1 + strspn(argv[8] + run_digits + 1, "0123456789")] ||
			stat("/proc/self/exe", &self) || self.st_uid || self.st_gid ||
			self.st_nlink != 1 || self.st_mode != (S_IFREG | 0500))
			return fail("expected the direct account fixture");
	}
#endif
	if ((argc != 5 && !with_mount_info && !with_pam_backing) || geteuid() != 0 || argv[1][0] != '/' || argv[2][0] != '/')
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
	if (!with_pam_backing)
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
	if (with_mount_info && !observe_mount(processfd, imagefd, argv[1], &mounted))
		return fail("cannot bind the mounted prefix to its actual mountinfo record");
#ifdef PAM_BACKING_OBSERVER
	if (with_pam_backing) {
		if (!observe_mount(processfd, imagefd, argv[1], &mounted))
			return fail("cannot bind the direct account mount");
		if (with_pam_store && strcmp(mounted.type, "overlay"))
			return fail("expected overlay for the ordinary writable store probe");
		int result = observe_pam_backing(nsfd, imagefd, prefixfd, argv[6], argv[7], argv[8]);
		if (!result) {
			printf("Observed direct account filesystem: ");
			json_string(mounted.type);
			putchar('\n');
			fflush(stdout);
			struct writable_projection projection;
			if (with_pam_published && open_writable_projection(prefixfd, argv[6], argv[7], argv[8],
				(uid_t)uid, (gid_t)gid, &projection)) {
				result = fail("exact writable publication projection unavailable");
			} else {
				observe_ordinary_fixture(imagefd, argv[6], mounted.id, (uid_t)uid, (gid_t)gid,
					with_pam_store, with_pam_published ? &projection : NULL);
				if (with_pam_published)
					close(projection.catalog);
			}
		}
		close(imagefd);
		close(prefixfd);
		close(nsfd);
		close(processfd);
		return result;
	}
#endif
	close(imagefd);
	close(nsfd);
	close(processfd);
	printf("{\"format\":1,\"launcher_mode\":\"Root\",\"server_pid\":%lu,"
		"\"native_uid\":%lu,\"native_gid\":%lu,"
		"\"observer_userns\":[%ju,%ju],\"server_userns\":[%ju,%ju],"
		"\"observer_mountns\":[%ju,%ju],\"server_mountns\":[%ju,%ju],"
		"\"mount_owner_matches_userns\":true,\"installed_server_matches\":true,"
		"\"prefix_matches\":true,\"filesystem_magic\":%ju",
		pid, uid, gid, (uintmax_t)userns.st_dev, (uintmax_t)userns.st_ino,
		(uintmax_t)server_userns.st_dev, (uintmax_t)server_userns.st_ino,
		(uintmax_t)mountns.st_dev, (uintmax_t)mountns.st_ino,
		(uintmax_t)server_mountns.st_dev, (uintmax_t)server_mountns.st_ino,
		(uintmax_t)filesystem.f_type);
	if (with_mount_info) {
		printf(",\"mount_info\":{\"mount_id\":%lu,\"mount_point\":", mounted.id);
		json_string(mounted.point);
		printf(",\"filesystem_type\":"); json_string(mounted.type);
		printf(",\"mount_source\":"); json_string(mounted.source);
		printf(",\"mount_options\":"); json_string(mounted.options);
		printf(",\"super_options\":"); json_string(mounted.super_options);
		putchar('}');
	}
	printf("}\n");
	return 0;
}
