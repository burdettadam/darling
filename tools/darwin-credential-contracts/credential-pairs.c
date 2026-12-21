/*
 * This file is part of Darling.
 *
 * Copyright (C) 2026 Darling developers
 *
 * Darling is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * Darling is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with Darling. If not, see <http://www.gnu.org/licenses/>.
 */
#define _DEFAULT_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>

#define KEEP UINT32_MAX
#define ID_A UINT32_C(61001)
#define ID_B UINT32_C(61002)

static unsigned failures;

static void check(bool passed, const char *description)
{
    if (!passed) {
        ++failures;
        printf("FAIL: %s\n", description);
    }
}

static uint32_t real_id(bool groups)
{
    return groups ? (uint32_t)getgid() : (uint32_t)getuid();
}

static uint32_t effective_id(bool groups)
{
    return groups ? (uint32_t)getegid() : (uint32_t)geteuid();
}

static void record(const char *stage, const char *operation,
    uint32_t first, uint32_t second, int result, int error)
{
    printf("CALL stage=%s op=%s first=%" PRIu32 " second=%" PRIu32
        " result=%d errno=%d ruid=%ju euid=%ju rgid=%ju egid=%ju\n",
        stage, operation, first, second, result, error,
        (uintmax_t)getuid(), (uintmax_t)geteuid(),
        (uintmax_t)getgid(), (uintmax_t)getegid());
    check(result == 0 || result == -1, "credential API returns zero or minus one");
}

static bool set_effective(bool groups, uint32_t value, const char *stage)
{
    errno = 0;
    int result = groups ? setegid((gid_t)value) : seteuid((uid_t)value);
    int error = errno;
    record(stage, groups ? "setegid" : "seteuid", value, KEEP, result, error);
    check(result == 0 && effective_id(groups) == value,
        "fixture effective-ID transition succeeds");
    return result == 0 && effective_id(groups) == value;
}

static bool wait_child(pid_t child)
{
    int status;
    pid_t result;
    do {
        result = waitpid(child, &status, 0);
    } while (result < 0 && errno == EINTR);
    if (result != child || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        printf("FAIL: child %jd failed or did not exit normally\n", (intmax_t)child);
        return false;
    }
    return true;
}

/* Each challenge gets its own inherited state. No challenge affects the next. */
static void observe_saved_id(bool groups, uint32_t target)
{
    pid_t child = fork();
    if (child < 0) {
        check(false, "fork for saved-ID observation");
        return;
    }
    if (child == 0) {
        failures = 0;
        alarm(10);
        /* Group permission checks must not run with an effective root UID. */
        if (groups && !set_effective(false, (uint32_t)getuid(), "observation-drop-uid"))
            _exit(1);
        uint32_t real = real_id(groups);
        if (!set_effective(groups, real, "observation-normalize-effective"))
            _exit(1);
        check(geteuid() != 0, "saved-ID observation has no effective root UID");
        if (failures)
            _exit(1);
        errno = 0;
        int result = groups ? setegid((gid_t)target) : seteuid((uid_t)target);
        int error = errno;
        printf("OBSERVATION kind=saved-id domain=%s target=%" PRIu32
            " target_is_real=%d qualification=unreviewed\n",
            groups ? "gid" : "uid", target, target == real);
        record("saved-id-challenge", groups ? "setegid" : "seteuid",
            target, KEEP, result, error);
        /* Pair-call effects on saved IDs are observations, not pass/fail rules. */
        _exit(failures ? 1 : 0);
    }
    check(wait_child(child), "saved-ID observation child completes");
}

struct pair_case {
    const char *name;
    uint32_t real, effective;
    bool unprivileged;
    bool documented;
    int expected_error;
    uint32_t expected_real, expected_effective;
};

static void run_case(bool groups, uint32_t runner_real, const struct pair_case *test)
{
    pid_t child = fork();
    if (child < 0) {
        check(false, "fork for independent pair case");
        return;
    }
    if (child == 0) {
        failures = 0;
        alarm(30);
        printf("CASE domain=%s name=%s assertion=%s\n", groups ? "gid" : "uid",
            test->name, test->documented ? "public-real-effective-contract" : "observation-only");
        if (test->unprivileged) {
            if (!set_effective(groups, ID_A, "case-setup"))
                _exit(1);
            if (groups && !set_effective(false, (uint32_t)getuid(), "case-drop-uid"))
                _exit(1);
        }
        check(real_id(groups) == runner_real, "case starts with the invoking real ID");
        check(effective_id(groups) == (test->unprivileged ? ID_A : 0),
            "case starts with its specified effective ID");
        if (failures)
            _exit(1);
        errno = 0;
        int result = groups ? setregid((gid_t)test->real, (gid_t)test->effective) :
            setreuid((uid_t)test->real, (uid_t)test->effective);
        int error = errno;
        record("pair", groups ? "setregid" : "setreuid",
            test->real, test->effective, result, error);
        if (test->documented) {
            check(test->expected_error ? result == -1 && error == test->expected_error : result == 0,
                "pair call returns the documented result");
            if (!test->expected_error || groups) {
                check(real_id(groups) == test->expected_real &&
                    effective_id(groups) == test->expected_effective,
                    "pair call leaves the documented real/effective state");
            } else {
                /* POSIX states failure atomicity explicitly only for setregid. */
                printf("OBSERVATION kind=rejected-uid-state qualification=unreviewed\n");
            }
        }
        unsigned contract_failures = failures;
        /* All selected successful real IDs are nonzero, so normalization can drop root. */
        const uint32_t targets[] = {0, runner_real, ID_A, ID_B};
        for (size_t index = 0; index < sizeof(targets) / sizeof(targets[0]); ++index)
            observe_saved_id(groups, targets[index]);
        printf("CASE_RESULT domain=%s name=%s contract_failures=%u failures=%u\n",
            groups ? "gid" : "uid", test->name, contract_failures, failures);
        _exit(failures ? 1 : 0);
    }
    check(wait_child(child), test->name);
}

static unsigned run_domain(bool groups, uint32_t real)
{
    const struct pair_case cases[] = {
        {"root-no-op", KEEP, KEEP, false, true, 0, real, 0},
        {"root-effective-to-real", KEEP, real, false, true, 0, real, real},
        {"root-explicit-current-real", real, KEEP, false, true, 0, real, 0},
        {"root-real-only", ID_A, KEEP, false, true, 0, ID_A, 0},
        {"root-effective-only", KEEP, ID_A, false, true, 0, real, ID_A},
        {"root-both-different", ID_A, ID_B, false, true, 0, ID_A, ID_B},
        {"root-both-same", ID_A, ID_A, false, true, 0, ID_A, ID_A},
        {"unprivileged-no-op", KEEP, KEEP, true, true, 0, real, ID_A},
        {"unprivileged-swap", ID_A, real, true, true, 0, ID_A, real},
        {"unprivileged-real-to-effective", ID_A, KEEP, true, true, 0, ID_A, ID_A},
        {"unprivileged-effective-to-real", KEEP, real, true, true, 0, real, real},
        {"unprivileged-unrelated-real", ID_B, KEEP, true, true, EPERM, real, ID_A},
        {"unprivileged-unrelated-effective", KEEP, ID_B, true, true, EPERM, real, ID_A},
        {"unprivileged-partial-rejection", ID_A, ID_B, true, true, EPERM, real, ID_A},
        /* Apple's archived pair manuals and POSIX differ on saved-ID-only requests. */
        {"unprivileged-saved-only", KEEP, 0, true, false, 0, 0, 0},
    };
    for (size_t index = 0; index < sizeof(cases) / sizeof(cases[0]); ++index)
        run_case(groups, real, &cases[index]);
    return (unsigned)(sizeof(cases) / sizeof(cases[0]));
}

static bool parse_id(const char *text, uint32_t *value)
{
    if (*text == 0 || strspn(text, "0123456789") != strlen(text))
        return false;
    errno = 0;
    char *end;
    uintmax_t parsed = strtoumax(text, &end, 10);
    if (errno || *end || parsed == 0 || parsed >= KEEP || parsed == ID_A || parsed == ID_B)
        return false;
    *value = (uint32_t)parsed;
    return true;
}

int main(int argc, char **argv)
{
    uint32_t uid, gid;
    struct utsname platform;
    struct stat fixture;
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (argc != 3 || !parse_id(argv[1], &uid) || !parse_id(argv[2], &gid)) {
        fprintf(stderr, "FAIL: supply the nonzero invoking UID and GID; fixture IDs 61001/61002 are reserved\n");
        return 2;
    }
    if (uname(&platform) != 0 || strcmp(platform.sysname, "Darwin") != 0) {
        fprintf(stderr, "FAIL: this observation suite requires a disposable Darwin host\n");
        return 2;
    }
    printf("PLATFORM system=%s release=%s machine=%s\n",
        platform.sysname, platform.release, platform.machine);
    check(sizeof(uid_t) == sizeof(uint32_t) && sizeof(gid_t) == sizeof(uint32_t),
        "fixture uses 32-bit user and group IDs");
    check(lstat(argv[0], &fixture) == 0 && S_ISREG(fixture.st_mode) &&
        fixture.st_uid == 0 && fixture.st_gid == 0 && (fixture.st_mode & 07777) == 06755,
        "executed fixture is a root-owned regular file with mode 6755");
    check(getuid() == uid && getgid() == gid && geteuid() == 0 && getegid() == 0,
        "ordinary invocation received the fixture's effective root IDs");
    printf("FIXTURE ruid=%ju euid=%ju rgid=%ju egid=%ju\n", (uintmax_t)getuid(),
        (uintmax_t)geteuid(), (uintmax_t)getgid(), (uintmax_t)getegid());
    if (failures)
        return 1;
    /* execve documents that these effective IDs became saved IDs before main. */
    unsigned cases = run_domain(false, uid);
    cases += run_domain(true, gid);
    printf("CREDENTIAL_PAIR_RESULT cases=%u failures=%u saved_id_observations=unreviewed\n",
        cases, failures);
    return failures ? 1 : 0;
}
