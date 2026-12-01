/*
 * Guest supplementary-group contracts, independent of sudo.
 * Public API sources, paraphrased; no implementation or fixture code copied:
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getgroups.2.html
 * https://github.com/burdettadam/darling-xnu/blob/f2d607ed426c6343187f21f05b7f2943ec5dcf4b/bsd/man/man2/getgroups.2
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setgroups.2.html
 * https://github.com/burdettadam/darling-xnu/blob/f2d607ed426c6343187f21f05b7f2943ec5dcf4b/bsd/man/man2/fork.2
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
 */
#if defined(_DARWIN_C_SOURCE) || defined(_DARWIN_UNLIMITED_GETGROUPS)
#error "This fixture tests the core process-list getgroups API, not the directory-membership extension"
#endif
#include <errno.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syslimits.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include "../contracts/contract-ids.h"

static unsigned checks, failures;

static void check(bool passed, const char *description)
{
    ++checks;
    if (!passed) ++failures;
    printf("%s: %s\n", passed ? "PASS" : "FAIL", description);
}

static int compare_gid(const void *left, const void *right)
{
    gid_t a = *(const gid_t *)left, b = *(const gid_t *)right;
    return (a > b) - (a < b);
}

/* Compare the full multiset: group order is not part of this test contract. */
static bool same_groups(int count, const gid_t *expected)
{
    gid_t actual[NGROUPS_MAX], ordered[NGROUPS_MAX];
    int result = getgroups(NGROUPS_MAX, actual);
    if (count < 0 || count > NGROUPS_MAX || result != count) return false;
    memcpy(ordered, expected, (size_t)count * sizeof(*expected));
    qsort(ordered, (size_t)count, sizeof(*ordered), compare_gid);
    qsort(actual, (size_t)count, sizeof(*actual), compare_gid);
    return memcmp(actual, ordered, (size_t)count * sizeof(*actual)) == 0;
}

static void expect_error(int result, int expected, const char *description)
{
    int error = errno;
    printf("Group call result=%d errno=%d expected=%d\n", result, error, expected);
    check(result == -1 && error == expected, description);
}

static void wait_child(pid_t child, const char *description)
{
    int status = 0;
    pid_t waited;
    check(child >= 0, "fork succeeds for the group contract child");
    if (child < 0) return;
    do {
        waited = waitpid(child, &status, 0);
    } while (waited < 0 && errno == EINTR);
    check(waited == child && WIFEXITED(status) && WEXITSTATUS(status) == 0, description);
}

static void check_inheritance(const char *self, int count, const gid_t *groups)
{
    char values[NGROUPS_MAX + 1][16];
    char *arguments[NGROUPS_MAX + 4];
    arguments[0] = (char *)self;
    arguments[1] = (char *)"--verify-exec";
    snprintf(values[0], sizeof(values[0]), "%d", count);
    arguments[2] = values[0];
    for (int i = 0; i < count; ++i) {
        snprintf(values[i + 1], sizeof(values[i + 1]), "%ju", (uintmax_t)groups[i]);
        arguments[i + 3] = values[i + 1];
    }
    arguments[count + 3] = NULL;

    fflush(NULL);
    pid_t child = fork();
    if (child == 0) {
        if (!same_groups(count, groups)) {
            fprintf(stderr, "FAIL: fork changed supplementary groups\n");
            _exit(1);
        }
        execv(self, arguments);
        fprintf(stderr, "FAIL: group inheritance exec: %s\n", strerror(errno));
        _exit(127);
    }
    wait_child(child, "fork and successful exec preserve supplementary groups");
    check(same_groups(count, groups), "child execution leaves parent groups unchanged");
}

static void check_native(const char *path, char **values)
{
    char *arguments[] = { (char *)path, values[0], values[1], values[2], NULL };
    fflush(NULL);
    pid_t child = fork();
    if (child == 0) {
        execv(path, arguments);
        fprintf(stderr, "FAIL: native credential helper exec: %s\n", strerror(errno));
        _exit(127);
    }
    wait_child(child, "native child retains the invoking host IDs and supplementary groups");
}

int main(int argc, char **argv)
{
    gid_t initial[NGROUPS_MAX], output[NGROUPS_MAX + 1];
    int count, result;

    if (argc >= 3 && strcmp(argv[1], "--verify-exec") == 0) {
        uint32_t expected = id_argument(argv[2]);
        if (expected > NGROUPS_MAX || argc != (int)expected + 3) return 2;
        for (uint32_t i = 0; i < expected; ++i) initial[i] = (gid_t)id_argument(argv[i + 3]);
        check(same_groups((int)expected, initial), "successful exec preserves the full group list");
        return failures ? 1 : 0;
    }
    if (argc != 9) {
        fprintf(stderr, "Usage: %s RUID EUID RGID EGID NATIVE_HELPER HOST_UID HOST_GID HOST_GROUPS\n", argv[0]);
        return 2;
    }
    uid_t ruid = (uid_t)id_argument(argv[1]), euid = (uid_t)id_argument(argv[2]);
    gid_t rgid = (gid_t)id_argument(argv[3]), egid = (gid_t)id_argument(argv[4]);
    if (!ruid || !rgid) return 2;
    (void)id_argument(argv[6]);
    (void)id_argument(argv[7]);
    puts("Group API: core process access list; Darwin unlimited directory-membership extension is not selected");
    printf("Group lane: expected=%ju:%ju/%ju:%ju observed=%ju:%ju/%ju:%ju\n",
        (uintmax_t)ruid, (uintmax_t)euid, (uintmax_t)rgid, (uintmax_t)egid,
        (uintmax_t)getuid(), (uintmax_t)geteuid(), (uintmax_t)getgid(), (uintmax_t)getegid());
    check(getuid() == ruid && geteuid() == euid && getgid() == rgid && getegid() == egid,
        "the ordinary executable or real set-ID transition supplies the expected IDs");
    if (geteuid() != euid) {
        /* A missing root transition must fail, never turn into a skipped root test. */
        check(false, "required effective UID was not reached; this lane cannot qualify group mutations");
        goto done;
    }

    count = getgroups(NGROUPS_MAX, initial);
    printf("Initial supplementary-group count=%d maximum=%d\n", count, NGROUPS_MAX);
    check(count >= 0 && count <= NGROUPS_MAX, "initial group list fits the documented maximum");
    if (count < 0 || count > NGROUPS_MAX) goto done;
    check(getgroups(0, NULL) == count, "zero capacity returns only the group count");
    memset(output, 0x5a, sizeof(output));
    check(getgroups(0, output) == count && output[0] == (gid_t)0x5a5a5a5a,
        "zero capacity does not modify the supplied array");
    check(getgroups(NGROUPS_MAX + 1, output) == count && output[count] == (gid_t)0x5a5a5a5a,
        "a large capacity copies only the actual group list");
    errno = 0;
    expect_error(getgroups(-1, output), EINVAL, "negative getgroups capacity fails with EINVAL");
    if (count > 1) {
        errno = 0;
        expect_error(getgroups(count - 1, output), EINVAL, "a positive short group buffer fails with EINVAL");
    }

    long page_size = sysconf(_SC_PAGESIZE);
    void *unreadable = page_size > 0 ? mmap(NULL, (size_t)page_size, PROT_NONE,
        MAP_ANON | MAP_PRIVATE, -1, 0) : MAP_FAILED;
    check(unreadable != MAP_FAILED, "an inaccessible address is available for copy-fault checks");
    if (unreadable != MAP_FAILED) {
        check(getgroups(0, unreadable) == count, "a count query does not access an invalid output address");
        if (count > 0) {
            errno = 0;
            expect_error(getgroups(NGROUPS_MAX, unreadable), EFAULT,
                "an inaccessible output buffer fails with EFAULT");
        }
    }

    if (euid != 0) {
        errno = 0;
        expect_error(setgroups(count, initial), EPERM, "an unprivileged identical SET is denied");
        check(same_groups(count, initial), "denied identical SET preserves groups");
        errno = 0;
        expect_error(setgroups(0, NULL), EPERM, "an unprivileged empty SET is denied");
        check(same_groups(count, initial), "denied empty SET preserves groups");
        gid_t replacement = 23456;
        errno = 0;
        expect_error(setgroups(1, &replacement), EPERM,
            "a non-root effective UID cannot replace groups, including when effective GID is zero");
        check(same_groups(count, initial), "denied replacement preserves groups");
    } else {
        gid_t selected[NGROUPS_MAX + 1];
        selected[0] = egid;
        for (unsigned i = 1; i <= NGROUPS_MAX; ++i) selected[i] = 30000 + i;
        check(setgroups(NGROUPS_MAX, selected) == 0, "guest root installs the maximum valid group count");
        check(same_groups(NGROUPS_MAX, selected), "a fresh getter returns the complete replacement");
        errno = 0;
        expect_error(getgroups(NGROUPS_MAX - 1, output), EINVAL, "a buffer below the installed maximum is rejected");
        errno = 0;
        expect_error(setgroups(NGROUPS_MAX + 1, selected), EINVAL, "an oversized SET fails with EINVAL");
        check(same_groups(NGROUPS_MAX, selected), "rejected oversized SET preserves groups");
        if (unreadable != MAP_FAILED) {
            errno = 0;
            expect_error(setgroups(1, unreadable), EFAULT, "an inaccessible input list fails with EFAULT");
            check(same_groups(NGROUPS_MAX, selected), "failed input copying preserves groups");
        }
        check_inheritance(argv[0], NGROUPS_MAX, selected);
        check_native(argv[5], &argv[6]);
        check(setgroups(0, NULL) == 0, "guest root clears supplementary groups");
        check(getgroups(0, NULL) == 0, "empty SET produces an empty group list");
        check(setgroups(count, initial) == 0, "guest root restores the original group list");
        check(same_groups(count, initial), "restored groups match the original list");
    }
    if (unreadable != MAP_FAILED)
        check(munmap(unreadable, (size_t)page_size) == 0, "copy-fault mapping is released");

    char *missing_arguments[] = { (char *)"missing-image", NULL };
    errno = 0;
    result = execv("", missing_arguments);
    expect_error(result, ENOENT, "failed exec reports ENOENT");
    check(same_groups(count, initial), "failed exec preserves supplementary groups");
    check_inheritance(argv[0], count, initial);
    check_native(argv[5], &argv[6]);
done:
    printf("GROUP_CONTRACT_RESULT checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
