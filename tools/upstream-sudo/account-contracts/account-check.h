#ifndef DARLING_ACCOUNT_CHECK_H
#define DARLING_ACCOUNT_CHECK_H

#include <stdbool.h>
#include <sys/types.h>

struct account_groups {
    int count;
    gid_t *values;
};

void account_check(bool passed, const char *description);
bool account_transaction(const unsigned *failures, const char *service, const char *user,
    const char *caller, int expected);
bool account_groups_read(struct account_groups *groups);
bool account_groups_equal(const struct account_groups *left, const struct account_groups *right);
void account_groups_free(struct account_groups *groups);
void account_directory_user(const char *name, uid_t uid, gid_t gid, const char *home, const char *shell);
void account_directory(const char *const names[4], uid_t uid, gid_t gid);
void account_reentrant_buffers(const char *const names[4], uid_t uid, gid_t gid);
void account_reentrant_concurrent(const char *const names[4], uid_t uid, gid_t gid);

#endif
