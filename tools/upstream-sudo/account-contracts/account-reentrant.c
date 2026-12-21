/* Public caller-storage and threading contracts; see README.md for provenance.
 * Only public account fields are inspected. Password members are never read.
 */
#define _POSIX_C_SOURCE 200809L
#define _DARWIN_C_SOURCE 1
#define _DEFAULT_SOURCE 1
#include "account-check.h"
#include <errno.h>
#include <grp.h>
#include <pthread.h>
#include <pwd.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>

#define STORAGE_SIZE 32768
#define GUARD_SIZE 64
#define GUARD_VALUE 0xa5
#define WORKERS 4
#define ROUNDS 16
#define OPERATIONS 4

enum operation { USER_NAME, USER_ID, GROUP_NAME, GROUP_ID };
static const char *const operation_names[OPERATIONS] = {
    "getpwnam_r", "getpwuid_r", "getgrnam_r", "getgrgid_r"
};

struct guarded_storage {
    /* One array owns both guards and enough space to shift the interior byte
     * buffer through every pointer-alignment offset. Intentional guard faults
     * in native controls remain inside the allocated C object.
     */
    union { void *alignment; unsigned char bytes[STORAGE_SIZE + 2 * GUARD_SIZE + sizeof(void *)]; } block;
    size_t capacity, shift;
};

struct answer {
    struct guarded_storage storage;
    struct passwd user, *user_result;
    struct group group, *group_result;
    int status;
};

static char *data(struct guarded_storage *storage)
{
    return (char *)storage->block.bytes + GUARD_SIZE + storage->shift;
}

static bool guards_intact(const struct guarded_storage *storage)
{
    for (size_t index = 0; index < GUARD_SIZE; ++index)
        if (storage->block.bytes[storage->shift + index] != GUARD_VALUE ||
            storage->block.bytes[GUARD_SIZE + storage->shift + storage->capacity + index] != GUARD_VALUE)
            return false;
    return true;
}

static bool span(const struct guarded_storage *storage, const void *pointer, size_t size, size_t *offset)
{
    uintptr_t base = (uintptr_t)(storage->block.bytes + GUARD_SIZE + storage->shift);
    uintptr_t address = (uintptr_t)pointer;
    /* Integer differences avoid relational comparisons between unrelated C
     * pointers. Dereferences below use only the validated caller-owned array.
     */
    if (!pointer || address < base || address - base > storage->capacity ||
        size > storage->capacity - (address - base)) return false;
    *offset = (size_t)(address - base);
    return true;
}

static bool text_matches(const struct guarded_storage *storage, const char *pointer, const char *expected)
{
    size_t offset;
    if (!span(storage, pointer, 1, &offset)) return false;
    const unsigned char *start = storage->block.bytes + GUARD_SIZE + storage->shift + offset;
    const unsigned char *end = memchr(start, 0, storage->capacity - offset);
    size_t length = strlen(expected);
    return end && (size_t)(end - start) == length && !memcmp(start, expected, length);
}

static bool public_fields(const struct answer *answer, enum operation operation,
    const char *const names[4], uid_t uid, gid_t gid, unsigned user_index)
{
    if (answer->status != 0) return false;
    if (operation == USER_NAME || operation == USER_ID) {
        char home[160];
        snprintf(home, sizeof(home), "/Users/%s", names[user_index]);
        return answer->user_result == &answer->user &&
            answer->user.pw_uid == uid + user_index && answer->user.pw_gid == gid &&
            text_matches(&answer->storage, answer->user.pw_name, names[user_index]) &&
            text_matches(&answer->storage, answer->user.pw_dir, home) &&
            text_matches(&answer->storage, answer->user.pw_shell,
                user_index == 2 ? "/usr/bin/false" : "/bin/sh");
    }
    size_t offset;
    if (answer->group_result != &answer->group || answer->group.gr_gid != gid ||
        !text_matches(&answer->storage, answer->group.gr_name, names[0]) ||
        (uintptr_t)answer->group.gr_mem % __alignof__(char *) != 0 ||
        !span(&answer->storage, answer->group.gr_mem, 4 * sizeof(char *), &offset)) return false;
    unsigned seen[3] = {0};
    for (unsigned index = 0; index < 4; ++index) {
        char *member;
        /* The array span is checked before copying a pointer, and memcpy also
         * avoids an unchecked alignment assumption about a backend result.
         */
        memcpy(&member, answer->storage.block.bytes + GUARD_SIZE + answer->storage.shift + offset + index * sizeof(member), sizeof(member));
        if (index == 3) return member == NULL && seen[0] == 1 && seen[1] == 1 && seen[2] == 1;
        for (unsigned expected = 0; expected < 3; ++expected)
            if (text_matches(&answer->storage, member, names[expected])) ++seen[expected];
    }
    return false;
}

static void query_shifted(struct answer *answer, enum operation operation,
    const char *const names[4], uid_t uid, gid_t gid, unsigned user_index, size_t capacity, size_t shift)
{
    memset(answer, 0, sizeof(*answer));
    memset(answer->storage.block.bytes, GUARD_VALUE, sizeof(answer->storage.block.bytes));
    answer->storage.capacity = capacity;
    answer->storage.shift = shift;
    switch (operation) {
    case USER_NAME:
        answer->status = getpwnam_r(names[user_index], &answer->user, data(&answer->storage), capacity, &answer->user_result);
        break;
    case USER_ID:
        answer->status = getpwuid_r(uid + user_index, &answer->user, data(&answer->storage), capacity, &answer->user_result);
        break;
    case GROUP_NAME:
        answer->status = getgrnam_r(names[0], &answer->group, data(&answer->storage), capacity, &answer->group_result);
        break;
    case GROUP_ID:
        answer->status = getgrgid_r(gid, &answer->group, data(&answer->storage), capacity, &answer->group_result);
        break;
    }
}

static void query(struct answer *answer, enum operation operation,
    const char *const names[4], uid_t uid, gid_t gid, unsigned user_index, size_t capacity)
{
    query_shifted(answer, operation, names, uid, gid, user_index, capacity, 0);
}

static void operation_check(bool passed, enum operation operation, const char *description)
{
    char message[192];
    snprintf(message, sizeof(message), "%s %s", operation_names[operation], description);
    account_check(passed, message);
}

void account_reentrant_buffers(const char *const names[4], uid_t uid, gid_t gid)
{
    struct answer answer;
    /* Both positive lengths are smaller than every staged fixture name plus
     * its terminator. All pointers remain valid; zero-size/null calls are not
     * used to infer an undocumented invalid-argument contract.
     */
    const size_t small_sizes[] = {1, sizeof(void *)};
    for (enum operation operation = USER_NAME; operation <= GROUP_ID; ++operation) {
        bool established = true, ranges = true, guards = true, retries = true, alignment = true;
        unsigned users = operation <= USER_ID ? 3 : 1;
        for (unsigned user_index = 0; user_index < users; ++user_index) {
            query(&answer, operation, names, uid, gid, user_index, STORAGE_SIZE);
            bool positive = public_fields(&answer, operation, names, uid, gid, user_index) && guards_intact(&answer.storage);
            established = established && positive;
            if (!positive) continue;
            /* Each offset is a valid caller-owned char buffer. Successful
             * group results must still return an aligned char ** vector.
             */
            for (size_t shift = 0; shift < __alignof__(char *); ++shift) {
                query_shifted(&answer, operation, names, uid, gid, user_index, STORAGE_SIZE, shift);
                alignment = alignment && public_fields(&answer, operation, names, uid, gid, user_index) &&
                    guards_intact(&answer.storage);
            }
            for (unsigned size = 0; size < sizeof(small_sizes) / sizeof(small_sizes[0]); ++size) {
                query(&answer, operation, names, uid, gid, user_index, small_sizes[size]);
                ranges = ranges && answer.status == ERANGE;
                guards = guards && guards_intact(&answer.storage);
                /* Error outputs and bytes inside the supplied buffer are
                 * unspecified here and are deliberately not examined.
                 */
                query(&answer, operation, names, uid, gid, user_index, STORAGE_SIZE);
                retries = retries && public_fields(&answer, operation, names, uid, gid, user_index) &&
                    guards_intact(&answer.storage);
            }
        }
        operation_check(established, operation, "establishes each existing record in caller-owned storage");
        operation_check(established && alignment, operation, "returns valid caller storage at every base alignment");
        operation_check(established && ranges, operation, "returns ERANGE for both insufficient nonzero buffer sizes");
        operation_check(established && guards, operation, "preserves both guards outside each short supplied buffer");
        operation_check(established && retries, operation, "succeeds with bounded public fields when retried with full storage");
    }
}

struct cohort;
struct worker {
    struct cohort *cohort;
    unsigned index, completed[OPERATIONS], failed[OPERATIONS];
    bool synchronized;
    struct answer answers[OPERATIONS];
};

struct cohort {
    pthread_mutex_t mutex;
    pthread_cond_t condition;
    struct timespec deadline;
    unsigned arrived, generation;
    bool stopped;
    const char *const *names;
    uid_t uid;
    gid_t gid;
    struct worker workers[WORKERS];
};

static bool rendezvous(struct cohort *cohort)
{
    if (pthread_mutex_lock(&cohort->mutex) != 0) return false;
    unsigned generation = cohort->generation;
    if (!cohort->stopped && ++cohort->arrived == WORKERS) {
        cohort->arrived = 0;
        ++cohort->generation;
        if (pthread_cond_broadcast(&cohort->condition) != 0) cohort->stopped = true;
    }
    while (!cohort->stopped && generation == cohort->generation) {
        if (pthread_cond_timedwait(&cohort->condition, &cohort->mutex, &cohort->deadline) != 0) {
            cohort->stopped = true;
            (void)pthread_cond_broadcast(&cohort->condition);
        }
    }
    bool okay = !cohort->stopped;
    return pthread_mutex_unlock(&cohort->mutex) == 0 && okay;
}

static void stop_workers(struct cohort *cohort)
{
    if (pthread_mutex_lock(&cohort->mutex) != 0) return;
    cohort->stopped = true;
    (void)pthread_cond_broadcast(&cohort->condition);
    (void)pthread_mutex_unlock(&cohort->mutex);
}

static void *concurrent_worker(void *opaque)
{
    struct worker *worker = opaque;
    struct cohort *cohort = worker->cohort;
    if (!rendezvous(cohort)) return NULL;
    for (unsigned round = 0; round < ROUNDS; ++round) {
        unsigned user_index = (worker->index + round) % 3;
        for (enum operation operation = USER_NAME; operation <= GROUP_ID; ++operation) {
            query(&worker->answers[operation], operation, cohort->names, cohort->uid, cohort->gid, user_index, STORAGE_SIZE);
            if (!rendezvous(cohort)) return NULL;
        }
        /* All four callers have completed all four APIs before any retained
         * result is inspected. Each API has separate caller storage. Another
         * rendezvous prevents reuse during a peer's inspection.
         */
        for (enum operation operation = USER_NAME; operation <= GROUP_ID; ++operation) {
            ++worker->completed[operation];
            if (!public_fields(&worker->answers[operation], operation, cohort->names, cohort->uid, cohort->gid, user_index) ||
                !guards_intact(&worker->answers[operation].storage)) ++worker->failed[operation];
        }
        if (!rendezvous(cohort)) return NULL;
    }
    worker->synchronized = true;
    return NULL;
}

void account_reentrant_concurrent(const char *const names[4], uid_t uid, gid_t gid)
{
    struct cohort *cohort = calloc(1, sizeof(*cohort));
    struct timeval now;
    bool ready = cohort && gettimeofday(&now, NULL) == 0;
    account_check(ready, "the bounded concurrent caller cohort and deadline are initialized");
    if (!ready) { free(cohort); return; }
    cohort->names = names;
    cohort->uid = uid;
    cohort->gid = gid;
    cohort->deadline.tv_sec = now.tv_sec + 30;
    cohort->deadline.tv_nsec = now.tv_usec * 1000;
    ready = pthread_mutex_init(&cohort->mutex, NULL) == 0;
    account_check(ready, "the concurrent caller mutex is initialized");
    if (!ready) { free(cohort); return; }
    ready = pthread_cond_init(&cohort->condition, NULL) == 0;
    account_check(ready, "the concurrent caller condition is initialized");
    if (!ready) { (void)pthread_mutex_destroy(&cohort->mutex); free(cohort); return; }
    pthread_t threads[WORKERS];
    unsigned started = 0;
    for (; started < WORKERS; ++started) {
        cohort->workers[started].cohort = cohort;
        cohort->workers[started].index = started;
        if (pthread_create(&threads[started], NULL, concurrent_worker, &cohort->workers[started]) != 0) break;
    }
    account_check(started == WORKERS, "all four independent concurrent callers are created");
    if (started != WORKERS) stop_workers(cohort);
    bool joined = true;
    for (unsigned index = 0; index < started; ++index)
        if (pthread_join(threads[index], NULL) != 0) joined = false;
    account_check(joined, "every created concurrent caller is joined before aggregation");
    /* A failed join cannot justify reading or freeing a possibly live worker's
     * storage. Leave it alive until this failing fixture process exits.
     */
    if (!joined) return;
    bool synchronized = started == WORKERS;
    for (unsigned index = 0; index < started; ++index)
        synchronized = synchronized && cohort->workers[index].synchronized;
    account_check(synchronized, "all concurrent rounds complete within the rendezvous deadline");
    for (enum operation operation = USER_NAME; operation <= GROUP_ID; ++operation) {
        unsigned completed = 0, failed = 0;
        for (unsigned index = 0; index < started; ++index) {
            completed += cohort->workers[index].completed[operation];
            failed += cohort->workers[index].failed[operation];
        }
        operation_check(synchronized && completed == WORKERS * ROUNDS && failed == 0,
            operation, "retains independent bounded public results across 64 calls from four threads");
    }
    bool condition_destroyed = pthread_cond_destroy(&cohort->condition) == 0;
    bool mutex_destroyed = pthread_mutex_destroy(&cohort->mutex) == 0;
    account_check(condition_destroyed && mutex_destroyed, "the joined caller synchronization objects are released");
    free(cohort);
}
