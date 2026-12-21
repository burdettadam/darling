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
#include <libproc.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/proc_info.h>
#include <sys/stat.h>
#include <sys/syslimits.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include "contract-ids.h"
#include "../credential-boundaries/installed-groups.h"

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

struct credential_observation {
    bool valid;
    uint32_t uid, gid;
    bool groups_valid;
    int group_count;
    gid_t groups[NGROUPS_MAX];
};

static int compare_gid(const void *left, const void *right)
{
    const gid_t a = *(const gid_t *)left, b = *(const gid_t *)right;
    return (a > b) - (a < b);
}

/* At stable barriers, compare independent public readers. Keep the scalar
 * contract even on a failed process query; a missing projection must not
 * invent saved IDs. The extra receipt is diagnostic, not execution authority. */
static struct credential_observation check_ids(uid_t ruid, uid_t euid, gid_t rgid, gid_t egid)
{
    const uid_t actual_ruid = getuid(), actual_euid = geteuid();
    const gid_t actual_rgid = getgid(), actual_egid = getegid();
    const pid_t pid = getpid();
    const int taint = issetugid();
    struct proc_bsdshortinfo info = {0};
    struct credential_observation saved = {0};

    saved.group_count = darling_installed_groups(NGROUPS_MAX, saved.groups);
    saved.groups_valid = saved.group_count >= 0 && saved.group_count <= NGROUPS_MAX;
    check(saved.groups_valid, "installed supplementary groups can be read independently of directory membership");
    if (saved.groups_valid)
        qsort(saved.groups, (size_t)saved.group_count, sizeof(saved.groups[0]), compare_gid);

    printf("Observed IDs: ruid=%ju euid=%ju rgid=%ju egid=%ju\n",
        (uintmax_t)actual_ruid, (uintmax_t)actual_euid,
        (uintmax_t)actual_rgid, (uintmax_t)actual_egid);
    check(actual_ruid == ruid, "real UID survives exec and effective-ID changes");
    check(actual_euid == euid, "effective UID matches the requested transition");
    check(actual_rgid == rgid, "real GID survives exec and effective-ID changes");
    check(actual_egid == egid, "effective GID matches the requested transition");

    errno = 0;
    const int size = proc_pidinfo(pid, PROC_PIDT_SHORTBSDINFO, 0, &info, sizeof(info));
    const int error = errno;
    if (pid <= 0 || size != (int)sizeof(info) || info.pbsi_pid != (uint32_t)pid) {
        printf("CREDENTIAL_OBSERVATION pid=%jd projection=unavailable size=%d errno=%d installed_groups=%d taint=%d\n",
            (intmax_t)pid, size, error, saved.group_count, taint);
        check(false, "public process credential projection identifies this process");
        return saved;
    }
    check(true, "public process credential projection identifies this process");
    printf("CREDENTIAL_OBSERVATION pid=%jd ruid=%" PRIu32 " euid=%" PRIu32 " suid=%" PRIu32
        " rgid=%" PRIu32 " egid=%" PRIu32 " sgid=%" PRIu32 " installed_groups=%d taint=%d\n",
        (intmax_t)pid, (uint32_t)info.pbsi_ruid, (uint32_t)info.pbsi_uid,
        (uint32_t)info.pbsi_svuid, (uint32_t)info.pbsi_rgid, (uint32_t)info.pbsi_gid,
        (uint32_t)info.pbsi_svgid, saved.group_count, taint);
    saved.valid = info.pbsi_ruid == actual_ruid && info.pbsi_uid == actual_euid &&
        info.pbsi_rgid == actual_rgid && info.pbsi_gid == actual_egid;
    check(saved.valid, "public process credentials agree with the scalar ID readers");
    if (saved.valid) {
        saved.uid = info.pbsi_svuid;
        saved.gid = info.pbsi_svgid;
    }
    return saved;
}

static void check_preserved_state(struct credential_observation before, struct credential_observation after,
    const char *description)
{
    check(before.valid && after.valid && before.uid == after.uid && before.gid == after.gid,
        description);
    check(before.groups_valid && after.groups_valid && before.group_count == after.group_count &&
        memcmp(before.groups, after.groups, (size_t)before.group_count * sizeof(before.groups[0])) == 0,
        "observed installed supplementary group multiset is unchanged");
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

static void check_native_child(const char *path, const char *uid, const char *gid,
    struct credential_observation parent_saved)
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
        struct credential_observation child_saved = check_ids(ruid, euid, rgid, egid);
        check_preserved_state(parent_saved, child_saved, "fork preserves the observed saved UID and GID");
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

    const struct credential_observation entry_saved = check_ids(ruid, euid, rgid, egid);
    check(entry_saved.valid && entry_saved.uid == euid && entry_saved.gid == egid,
        "completed entry records the expected effective IDs as saved IDs");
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
    check_native_child(argv[8], argv[9], argv[10], entry_saved);

    int before = observe_taint("before-exec", tainted);
    errno = 0;
    execv("", missing_arguments);
    error = errno;
    check(error == ENOENT, "failed exec reports ENOENT");
    check_preserved_state(entry_saved, check_ids(ruid, euid, rgid, egid),
        "failed exec preserves the observed saved UID and GID");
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
    check_preserved_state(entry_saved, check_ids(ruid, ruid, rgid, egid),
        "rejected UID change preserves the observed saved UID and GID");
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
    check_preserved_state(entry_saved, check_ids(ruid, ruid, rgid, rgid),
        "rejected GID change preserves the observed saved UID and GID");
    check_taint_after("after-gid", tainted, before, "rejected GID change preserves taint state");
    check(setegid(egid) == 0, "saved effective GID can be restored without root UID");
    check_ids(ruid, ruid, rgid, egid);
    check(seteuid(euid) == 0, "saved effective UID can be restored");
    check_ids(ruid, euid, rgid, egid);

    printf("PRIVILEGE_CONTRACT_RESULT checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
