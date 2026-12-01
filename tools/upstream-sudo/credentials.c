/*
 * Guest credential and file-ownership contract regression test.
 * Run as guest UID/GID 0 with an existing, searchable sudoers fixture path.
 * These assertions derive from public API documentation, not Apple source:
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/seteuid.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setreuid.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/stat.2.html
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static unsigned int checks;
static unsigned int failures;

static int check_call(const char *name, int result)
{
    int saved_errno = errno;
    ++checks;
    if (result == 0)
        return 1;
    fprintf(stderr, "FAIL: %s returned %d: %s\n",
        name, result, strerror(saved_errno));
    ++failures;
    return 0;
}

static void check_value(const char *phase, const char *field,
    unsigned long actual, unsigned long expected)
{
    ++checks;
    if (actual != expected) {
        fprintf(stderr, "FAIL: %s: %s is %lu, expected %lu\n",
            phase, field, actual, expected);
        ++failures;
    }
}

static int check_ids(const char *phase, uid_t euid, gid_t egid)
{
    unsigned int previous_failures = failures;
    check_value(phase, "real UID", getuid(), 0);
    check_value(phase, "effective UID", geteuid(), euid);
    check_value(phase, "real GID", getgid(), 0);
    check_value(phase, "effective GID", getegid(), egid);
    return failures == previous_failures;
}

static void check_owner(const char *phase, const char *path,
    const struct stat *initial)
{
    struct stat current;
    if (check_call(phase, stat(path, &current))) {
        check_value(phase, "file owner UID", current.st_uid, initial->st_uid);
        check_value(phase, "file owner GID", current.st_gid, initial->st_gid);
    }
}

int main(int argc, char **argv)
{
    struct stat initial;
    const char *path;

    if (argc != 2) {
        fprintf(stderr, "SETUP ERROR: usage: %s sudoers-fixture\n", argv[0]);
        return 2;
    }
    if (getuid() != 0 || geteuid() != 0 || getgid() != 0 || getegid() != 0) {
        fprintf(stderr, "SETUP ERROR: real and effective UID/GID must all be 0\n");
        return 2;
    }
    path = argv[1];
    if (stat(path, &initial) != 0) {
        fprintf(stderr, "SETUP ERROR: stat(%s): %s\n", path, strerror(errno));
        return 2;
    }
    if (!S_ISREG(initial.st_mode)) {
        fprintf(stderr, "SETUP ERROR: fixture must be a regular file\n");
        return 2;
    }

    if (check_call("seteuid(1)", seteuid(1))) {
        check_ids("after seteuid(1)", 1, 0);
        check_owner("stat after seteuid(1)", path, &initial);
    }
    if (!check_call("seteuid(0)", seteuid(0)) ||
        !check_ids("after seteuid(0)", 0, 0))
        goto done;
    check_owner("stat after seteuid(0)", path, &initial);

    if (check_call("setegid(1)", setegid(1))) {
        check_ids("after setegid(1)", 0, 1);
        check_owner("stat after setegid(1)", path, &initial);
    }
    if (!check_call("setegid(0)", setegid(0)) ||
        !check_ids("after setegid(0)", 0, 0))
        goto done;
    check_owner("stat after setegid(0)", path, &initial);

    if (check_call("setreuid(0, 1)", setreuid(0, 1))) {
        check_ids("after setreuid(0, 1)", 1, 0);
        check_owner("stat after setreuid(0, 1)", path, &initial);
    }
    if (!check_call("setreuid(0, 0)", setreuid(0, 0)) ||
        !check_ids("after setreuid(0, 0)", 0, 0))
        goto done;
    check_owner("stat after setreuid(0, 0)", path, &initial);

done:
    printf("Credential contracts: %u checks, %u failures\n", checks, failures);
    return failures != 0;
}
