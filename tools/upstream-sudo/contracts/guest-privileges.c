/*
 * Guest privilege contracts, independent of sudo.
 *
 * Sources (public interface documentation; no implementation code copied):
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/issetugid.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/seteuid.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setegid.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/access.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html
 *
 * The native-child and host-file checks additionally enforce Darling's host-user
 * boundary. They are integration requirements, not claims about Darwin itself.
 */
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include "contract-ids.h"

static unsigned checks;
static unsigned failures;

static void check(bool passed, const char *description)
{
    ++checks;
    if (!passed)
        ++failures;
    printf("%s: %s\n", passed ? "PASS" : "FAIL", description);
}

/* Log the actual history separately from the matrix expectation. An
 * unexpected entry value can persist through an otherwise unchanged call. */
static int observe_taint(const char *point, bool expected)
{
    int actual = issetugid();
    printf("TAINT point=%s observed=%d expected=%d\n", point, actual, expected ? 1 : 0);
    return actual;
}

static void check_taint_after(const char *point, bool expected, int before, const char *description)
{
    int after = observe_taint(point, expected);
    check(after == (expected ? 1 : 0), "taint matches the executable's expected state after rejection");
    check(after == before, description);
}

static void check_ids(uid_t ruid, uid_t euid, gid_t rgid, gid_t egid)
{
    printf("Observed IDs: ruid=%ju euid=%ju rgid=%ju egid=%ju\n",
        (uintmax_t)getuid(), (uintmax_t)geteuid(),
        (uintmax_t)getgid(), (uintmax_t)getegid());
    check(getuid() == ruid, "real UID survives exec and effective-ID changes");
    check(geteuid() == euid, "effective UID matches the requested transition");
    check(getgid() == rgid, "real GID survives exec and effective-ID changes");
    check(getegid() == egid, "effective GID matches the requested transition");
}

static void check_file(const char *path, mode_t mode)
{
    struct stat st;
    int result = stat(path, &st);

    check(result == 0, "fixture stat succeeds");
    if (result == 0) {
        printf("Fixture %s: owner=%ju:%ju mode=%jo\n", path,
            (uintmax_t)st.st_uid, (uintmax_t)st.st_gid,
            (uintmax_t)(st.st_mode & 07777));
        check(S_ISREG(st.st_mode), "fixture is a regular file");
        check(st.st_uid == 0 && st.st_gid == 0,
            "fixture has stable root ownership");
        check((st.st_mode & 07777) == mode, "fixture retains its intended mode");
    }
}

static void check_read(const char *path, bool allowed)
{
    char byte;
    int fd, error;

    errno = 0;
    fd = open(path, O_RDONLY);
    error = errno;
    printf("Open %s: fd=%d errno=%d expected=%s\n", path, fd, error,
        allowed ? "readable" : "EACCES");
    check(allowed ? fd >= 0 : fd == -1 && error == EACCES,
        allowed ? "effective guest root may open the guest private file" :
                  "an unauthorized open fails with EACCES");
    if (fd >= 0) {
        if (allowed)
            check(read(fd, &byte, 1) == 1, "authorized file descriptor is readable");
        check(close(fd) == 0, "file descriptor closes successfully");
    }
}

static void check_native_child(const char *path, const char *uid, const char *gid)
{
    pid_t child, waited;
    int status = 0;
    uid_t ruid = getuid(), euid = geteuid();
    gid_t rgid = getgid(), egid = getegid();
    int tainted = issetugid();
    char *const arguments[] = { (char *)path, (char *)uid, (char *)gid, NULL };

    fflush(NULL);
    child = fork();
    if (child == 0) {
        unsigned inherited_failures = failures;
        check_ids(ruid, euid, rgid, egid);
        check(issetugid() == tainted, "fork preserves guest taint state");
        fflush(NULL);
        if (failures != inherited_failures)
            _exit(1);
        execv(path, arguments);
        fprintf(stderr, "FAIL: native credential helper exec: %s\n", strerror(errno));
        _exit(127);
    }
    check(child >= 0, "fork for the native credential check succeeds");
    if (child < 0)
        return;
    do {
        waited = waitpid(child, &status, 0);
    } while (waited < 0 && errno == EINTR);
    check(waited == child, "native credential helper is reaped");
    if (waited == child)
        check(WIFEXITED(status) && WEXITSTATUS(status) == 0,
            "native child retains all invoking host IDs");
}

int main(int argc, char **argv)
{
    uid_t ruid, euid, unrelated_uid;
    gid_t rgid, egid, unrelated_gid;
    bool tainted;
    mode_t mode = 0755;
    int result, error;
    char *const missing_arguments[] = { (char *)"missing-image", NULL };

    if (argc != 11) {
        fprintf(stderr, "Usage: %s RUID EUID RGID EGID TAINTED GUEST_PRIVATE "
            "HOST_PRIVATE NATIVE_HELPER HOST_UID HOST_GID\n", argv[0]);
        return 2;
    }
    ruid = (uid_t)id_argument(argv[1]);
    euid = (uid_t)id_argument(argv[2]);
    rgid = (gid_t)id_argument(argv[3]);
    egid = (gid_t)id_argument(argv[4]);
    if ((strcmp(argv[5], "0") && strcmp(argv[5], "1")) || !ruid || !rgid) {
        fprintf(stderr, "This matrix requires non-root real IDs and TAINTED=0 or 1\n");
        return 2;
    }
    tainted = argv[5][0] == '1';
    (void)id_argument(argv[9]);
    (void)id_argument(argv[10]);
    if (euid != ruid)
        mode |= S_ISUID;
    if (egid != rgid)
        mode |= S_ISGID;

    check_ids(ruid, euid, rgid, egid);
    check(observe_taint("entry", tainted) == (tainted ? 1 : 0),
        "issetugid reports the executable's privilege transition");
    check_file(argv[0], mode);
    check_file(argv[6], 0400);
    check_read(argv[6], euid == 0);
    errno = 0;
    result = access(argv[6], R_OK);
    error = errno;
    check(result == -1 && error == EACCES,
        "access checks the ordinary real identity, even after set-ID exec");
    check_read(argv[7], false);
    check_native_child(argv[8], argv[9], argv[10]);

    int before = observe_taint("before-exec", tainted);
    errno = 0;
    execv("", missing_arguments);
    error = errno;
    check(error == ENOENT, "failed exec reports ENOENT");
    check_ids(ruid, euid, rgid, egid);
    check_taint_after("after-exec", tainted, before, "failed exec preserves taint state");

    /* A temporary drop must preserve saved IDs and must not authorize a third ID. */
    check(seteuid(ruid) == 0, "effective UID can be dropped to the real UID");
    check_ids(ruid, ruid, rgid, egid);
    unrelated_uid = ruid == 1 ? 2 : 1;
    before = observe_taint("before-uid", tainted);
    errno = 0;
    result = seteuid(unrelated_uid);
    error = errno;
    check(result == -1 && error == EPERM,
        "unprivileged effective-UID change to an unrelated UID is rejected");
    check_ids(ruid, ruid, rgid, egid);
    check_taint_after("after-uid", tainted, before, "rejected UID change preserves taint state");

    check(setegid(rgid) == 0, "effective GID can be dropped to the real GID");
    check_ids(ruid, ruid, rgid, rgid);
    unrelated_gid = rgid == 1 ? 2 : 1;
    before = observe_taint("before-gid", tainted);
    errno = 0;
    result = setegid(unrelated_gid);
    error = errno;
    check(result == -1 && error == EPERM,
        "unprivileged effective-GID change to an unrelated GID is rejected");
    check_ids(ruid, ruid, rgid, rgid);
    check_taint_after("after-gid", tainted, before, "rejected GID change preserves taint state");
    check(setegid(egid) == 0, "saved effective GID can be restored without root UID");
    check_ids(ruid, ruid, rgid, egid);
    check(seteuid(euid) == 0, "saved effective UID can be restored");
    check_ids(ruid, euid, rgid, egid);

    printf("PRIVILEGE_CONTRACT_RESULT checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
