/*
 * Independent, documented process credential contracts.
 *
 * Public interface sources (no implementation code copied):
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/seteuid.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
 * https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/pthread.3.html
 * https://pubs.opengroup.org/onlinepubs/9799919799/functions/fork.html
 *
 * Effective-ID changes are process-wide. Observers are synchronized after each
 * completed call: separate getters are NOT assumed to form an atomic snapshot.
 * The exec cases use documented effective-only and exec rules, never inferred
 * setreuid/setregid saved-ID semantics from the separate observation fixture.
 */
#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include "../contracts/contract-ids.h"

/* Allows the same source to be linked to explicitly synthetic host controls. */
#if !defined(__APPLE__)
extern int issetugid(void);
#endif

enum { OBSERVERS = 4, ROUNDS = 16 };
static unsigned checks, failures;
static uid_t real_uid;
static gid_t real_gid;

static void check(bool success, const char *description)
{
    ++checks;
    if (!success) {
        ++failures;
        fprintf(stderr, "FAIL: %s (errno=%d)\n", description, errno);
    }
}

static void check_ids(uid_t effective_uid, gid_t effective_gid)
{
    uid_t ruid = getuid(), euid = geteuid();
    gid_t rgid = getgid(), egid = getegid();
    bool equal = ruid == real_uid && euid == effective_uid &&
        rgid == real_gid && egid == effective_gid;
    if (!equal)
        fprintf(stderr, "Observed IDs: %ju:%ju:%ju:%ju; expected %ju:%ju:%ju:%ju\n",
            (uintmax_t)ruid, (uintmax_t)euid, (uintmax_t)rgid, (uintmax_t)egid,
            (uintmax_t)real_uid, (uintmax_t)effective_uid,
            (uintmax_t)real_gid, (uintmax_t)effective_gid);
    check(equal, "all four IDs match the completed process transition");
}

static void thread_result(int result)
{
    if (result) {
        fprintf(stderr, "FAIL: pthread operation: %s\n", strerror(result));
        _exit(1);
    }
}

struct observers {
    pthread_mutex_t mutex;
    pthread_cond_t changed;
    pthread_cond_t complete;
    unsigned epoch, ready, completed;
    uid_t euid;
    gid_t egid;
    bool stop;
};

static void *observe(void *opaque)
{
    struct observers *state = opaque;
    unsigned epoch = 0;
    thread_result(pthread_mutex_lock(&state->mutex));
    /* Prime any per-thread cache before the mutating thread makes a change. */
    check_ids(0, 0);
    ++state->ready;
    thread_result(pthread_cond_signal(&state->complete));
    for (;;) {
        while (!state->stop && epoch == state->epoch)
            thread_result(pthread_cond_wait(&state->changed, &state->mutex));
        if (state->stop)
            break;
        check_ids(state->euid, state->egid);
        check(issetugid() == 1, "credential changes retain the set-ID taint");
        epoch = state->epoch;
        ++state->completed;
        thread_result(pthread_cond_signal(&state->complete));
    }
    thread_result(pthread_mutex_unlock(&state->mutex));
    return NULL;
}

/* Called while holding the mutex, after the setter has completed. */
static void observed_transition(struct observers *state, uid_t euid, gid_t egid)
{
    check_ids(euid, egid);
    state->euid = euid;
    state->egid = egid;
    state->completed = 0;
    ++state->epoch;
    thread_result(pthread_cond_broadcast(&state->changed));
    while (state->completed != OBSERVERS)
        thread_result(pthread_cond_wait(&state->complete, &state->mutex));
}

static void concurrent_case(void)
{
    struct observers state = {
        .mutex = PTHREAD_MUTEX_INITIALIZER,
        .changed = PTHREAD_COND_INITIALIZER,
        .complete = PTHREAD_COND_INITIALIZER,
    };
    pthread_t threads[OBSERVERS];
    uid_t unrelated_uid = real_uid == 1 ? 2 : 1;
    gid_t unrelated_gid = real_gid == 1 ? 2 : 1;
    unsigned i;
    int result, error;

    for (i = 0; i < OBSERVERS; ++i)
        thread_result(pthread_create(&threads[i], NULL, observe, &state));
    thread_result(pthread_mutex_lock(&state.mutex));
    while (state.ready != OBSERVERS)
        thread_result(pthread_cond_wait(&state.complete, &state.mutex));
    for (i = 0; i < ROUNDS; ++i) {
        check(seteuid(real_uid) == 0, "temporarily drop the effective UID");
        observed_transition(&state, real_uid, 0);
        check(setegid(real_gid) == 0, "temporarily drop the effective GID");
        observed_transition(&state, real_uid, real_gid);
        errno = 0;
        result = seteuid(unrelated_uid);
        error = errno;
        check(result == -1 && error == EPERM, "reject an unrelated UID without privilege");
        observed_transition(&state, real_uid, real_gid);
        errno = 0;
        result = setegid(unrelated_gid);
        error = errno;
        check(result == -1 && error == EPERM, "reject an unrelated GID without privilege");
        observed_transition(&state, real_uid, real_gid);
        check(setegid(0) == 0, "restore the effective GID saved by set-ID exec");
        observed_transition(&state, real_uid, 0);
        check(seteuid(0) == 0, "restore the effective UID saved by set-ID exec");
        observed_transition(&state, 0, 0);
    }
    state.stop = true;
    thread_result(pthread_cond_broadcast(&state.changed));
    thread_result(pthread_mutex_unlock(&state.mutex));
    for (i = 0; i < OBSERVERS; ++i)
        thread_result(pthread_join(threads[i], NULL));
    thread_result(pthread_cond_destroy(&state.complete));
    thread_result(pthread_cond_destroy(&state.changed));
    thread_result(pthread_mutex_destroy(&state.mutex));
}

static bool transfer(int fd, void *data, size_t length, bool writing)
{
    char *cursor = data;
    while (length) {
        ssize_t result = writing ? write(fd, cursor, length) : read(fd, cursor, length);
        if (result < 0 && errno == EINTR)
            continue;
        if (result <= 0)
            return false;
        cursor += result;
        length -= (size_t)result;
    }
    return true;
}

static void handshake(int fd, bool writing)
{
    unsigned char token = 0x5a;
    if (!transfer(fd, &token, sizeof(token), writing) || token != 0x5a) {
        fprintf(stderr, "FAIL: fork synchronization\n");
        _exit(1);
    }
}

static void reap(pid_t child)
{
    pid_t result;
    int status = 0;
    do {
        result = waitpid(child, &status, 0);
    } while (result < 0 && errno == EINTR);
    check(result == child, "reap the exact forked child");
    check(result == child && WIFEXITED(status) && WEXITSTATUS(status) == 0,
        "child completed its independent credential checks");
}

static void fork_case(void)
{
    unsigned round;
    for (round = 0; round < ROUNDS; ++round) {
        int parent_to_child[2], child_to_parent[2];
        pid_t child;
        if (pipe(parent_to_child) != 0) {
            check(false, "create fork synchronization pipes");
            return;
        }
        if (pipe(child_to_parent) != 0) {
            close(parent_to_child[0]);
            close(parent_to_child[1]);
            check(false, "create fork synchronization pipes");
            return;
        }
        fflush(NULL);
        child = fork();
        if (child == 0) {
            unsigned initial_failures = failures;
            close(parent_to_child[1]);
            close(child_to_parent[0]);
            /* Query only after the parent has changed its own credentials. */
            handshake(parent_to_child[0], false);
            check_ids(0, 0);
            check(issetugid() == 1, "fork inherits the set-ID taint");
            check(seteuid(real_uid) == 0, "child drops its effective UID");
            check(setegid(real_gid) == 0, "child drops its effective GID");
            check_ids(real_uid, real_gid);
            handshake(child_to_parent[1], true);
            handshake(parent_to_child[0], false);
            check_ids(real_uid, real_gid);
            check(setegid(0) == 0 && seteuid(0) == 0,
                "child preserves the saved IDs inherited at fork");
            check_ids(0, 0);
            fflush(NULL);
            _exit(failures != initial_failures);
        }
        close(parent_to_child[0]);
        close(child_to_parent[1]);
        check(child > 0, "fork creates a child");
        if (child > 0) {
            check(seteuid(real_uid) == 0 && setegid(real_gid) == 0,
                "parent changes credentials after fork");
            check_ids(real_uid, real_gid);
            handshake(parent_to_child[1], true);
            handshake(child_to_parent[0], false);
            check(setegid(0) == 0 && seteuid(0) == 0,
                "parent restores its own effective IDs");
            check_ids(0, 0);
            handshake(parent_to_child[1], true);
            reap(child);
            check_ids(0, 0);
        }
        close(parent_to_child[1]);
        close(child_to_parent[0]);
    }
}

static void failed_exec_arguments(const char *path, char *const arguments[], int expected_error)
{
    int result, error;
    check(seteuid(real_uid) == 0 && setegid(real_gid) == 0,
        "drop effective IDs before a failing exec");
    errno = 0;
    result = execv(path, arguments);
    error = errno;
    printf("CREDENTIAL_FAILED_EXEC expected_errno=%d actual_errno=%d returned=%d\n",
        expected_error, error, result);
    check(result == -1 && error == expected_error, "failed exec returns its documented error");
    check_ids(real_uid, real_gid);
    check(setegid(0) == 0 && seteuid(0) == 0,
        "failed exec preserves the previous saved IDs");
    check_ids(0, 0);
}

static void failed_exec(const char *path, int expected_error)
{
    char *const arguments[] = { (char *)path, NULL };
    failed_exec_arguments(path, arguments, expected_error);
}

static void oversized_exec(const char *ordinary)
{
    long limit = sysconf(_SC_ARG_MAX);
    char *payload;
    char *arguments[] = { (char *)ordinary, (char *)"--oversized-exec-unexpected", NULL, NULL };
    size_t length;

    /* An unavailable or excessive limit is a failed fixture precondition, never
     * a guessed Darwin limit or an unbounded allocation. A single argument
     * already exceeds the published total, regardless of argv/environment
     * accounting. The target remains the real, valid managed executable. */
    check(limit > 0 && limit <= 8 * 1024 * 1024,
        "argument limit is available and within the fixture's 8 MiB bound");
    if (limit <= 0 || limit > 8 * 1024 * 1024)
        return;
    length = (size_t)limit + 1;
    payload = malloc(length + 1);
    check(payload != NULL, "allocate the bounded oversized argument");
    if (!payload)
        return;
    memset(payload, 'x', length);
    payload[length] = '\0';
    arguments[2] = payload;
    printf("CREDENTIAL_EXEC_ARGUMENT_LIMIT bytes=%ld payload_bytes=%zu\n", limit, length + 1);
    failed_exec_arguments(ordinary, arguments, E2BIG);
    free(payload);
}

static int exec_check(int argc, char **argv)
{
    uid_t euid;
    gid_t egid;
    bool dropped;
    int result, error;
    if (argc != 7)
        return 2;
    real_uid = (uid_t)id_argument(argv[2]);
    real_gid = (gid_t)id_argument(argv[3]);
    euid = (uid_t)id_argument(argv[4]);
    egid = (gid_t)id_argument(argv[5]);
    if (strcmp(argv[6], "dropped") && strcmp(argv[6], "elevated"))
        return 2;
    dropped = !strcmp(argv[6], "dropped");
    check_ids(euid, egid);
    if (dropped) {
        errno = 0;
        result = setegid(0);
        error = errno;
        check(result == -1 && error == EPERM,
            "ordinary exec replaces the previously privileged saved GID");
        errno = 0;
        result = seteuid(0);
        error = errno;
        check(result == -1 && error == EPERM,
            "ordinary exec replaces the previously privileged saved UID");
        check_ids(euid, egid);
    } else {
        check(setegid(real_gid) == 0 && seteuid(real_uid) == 0,
            "drop effective IDs after successful exec");
        check_ids(real_uid, real_gid);
        check(setegid(0) == 0 && seteuid(0) == 0,
            "successful exec records its effective IDs as saved IDs");
        check_ids(euid, egid);
    }
    return failures ? 1 : 0;
}

static void exec_case(const char *ordinary, const char *privileged, const char *invalid)
{
    unsigned lane;
    failed_exec("", ENOENT);
    failed_exec(invalid, ENOEXEC);
    oversized_exec(ordinary);
    /* Ordinary image from elevated and dropped states, then set-ID image. */
    for (lane = 0; lane < 3; ++lane) {
        pid_t child;
        fflush(NULL);
        child = fork();
        if (child == 0) {
            char ruid[32], rgid[32], euid[32], egid[32];
            char *arguments[] = { (char *)(lane == 2 ? privileged : ordinary),
                (char *)"--exec-check", ruid, rgid, euid, egid,
                (char *)(lane == 1 ? "dropped" : "elevated"), NULL };
            if (lane && (seteuid(real_uid) != 0 || setegid(real_gid) != 0))
                _exit(1);
            snprintf(ruid, sizeof(ruid), "%ju", (uintmax_t)real_uid);
            snprintf(rgid, sizeof(rgid), "%ju", (uintmax_t)real_gid);
            snprintf(euid, sizeof(euid), "%ju", (uintmax_t)(lane == 1 ? real_uid : 0));
            snprintf(egid, sizeof(egid), "%ju", (uintmax_t)(lane == 1 ? real_gid : 0));
            execv(arguments[0], arguments);
            fprintf(stderr, "FAIL: successful-exec lane %u: %s\n", lane, strerror(errno));
            _exit(127);
        }
        check(child > 0, "fork the exec transition case");
        if (child > 0)
            reap(child);
        check_ids(0, 0);
    }
}

int main(int argc, char **argv)
{
    if (argc > 1 && !strcmp(argv[1], "--exec-check"))
        return exec_check(argc, argv);
    if (argc != 7) {
        fprintf(stderr, "Usage: %s CASE RUID RGID ORDINARY PRIVILEGED INVALID_IMAGE\n", argv[0]);
        return 2;
    }
    real_uid = (uid_t)id_argument(argv[2]);
    real_gid = (gid_t)id_argument(argv[3]);
    if (!real_uid || !real_gid)
        return 2;
    alarm(60);
    check_ids(0, 0);
    check(issetugid() == 1, "fixture enters through genuine set-ID exec");
    if (failures)
        return 1;
    if (!strcmp(argv[1], "concurrent"))
        concurrent_case();
    else if (!strcmp(argv[1], "fork-activation"))
        fork_case();
    else if (!strcmp(argv[1], "exec-transitions"))
        exec_case(argv[4], argv[5], argv[6]);
    else
        return 2;
    printf("CREDENTIAL_COMPLETION_RESULT case=%s checks=%u failures=%u\n",
        argv[1], checks, failures);
    return failures ? 1 : 0;
}
