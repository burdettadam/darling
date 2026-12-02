/* Observe the installed process list, independently of directory discovery.
 * The public core getgroups API is also used by ../groups/guest-groups.c.
 */
#define _POSIX_C_SOURCE 200809L
#if defined(_DARWIN_C_SOURCE) || defined(_DARWIN_UNLIMITED_GETGROUPS)
#error "The installed-group observation must use the core process getgroups API"
#endif
#include "account-check.h"
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int compare_group(const void *left, const void *right)
{
    gid_t a = *(const gid_t *)left, b = *(const gid_t *)right;
    return (a > b) - (a < b);
}

bool account_groups_read(struct account_groups *groups)
{
    groups->count = getgroups(0, NULL);
    groups->values = NULL;
    if (groups->count < 0 || groups->count > 65536)
        return false;
    groups->values = calloc(groups->count ? (size_t)groups->count : 1, sizeof(gid_t));
    if (groups->values == NULL)
        return false;
    if (getgroups(groups->count, groups->values) != groups->count) {
        account_groups_free(groups);
        return false;
    }
    qsort(groups->values, (size_t)groups->count, sizeof(gid_t), compare_group);
    return true;
}

bool account_groups_equal(const struct account_groups *left, const struct account_groups *right)
{
    return left->values != NULL && right->values != NULL && left->count == right->count &&
        memcmp(left->values, right->values, (size_t)left->count * sizeof(gid_t)) == 0;
}

void account_groups_free(struct account_groups *groups)
{
    free(groups->values);
    groups->values = NULL;
    groups->count = 0;
}
