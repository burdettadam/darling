/* Native Linux half of the guest privilege regression. Never install set-ID. */
#define _GNU_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "contract-ids.h"

static int compare_gid(const void *left, const void *right)
{
    gid_t a = *(const gid_t *)left, b = *(const gid_t *)right;
    return (a > b) - (a < b);
}

/* The optional list is native getgroups(), not id(1)'s combined primary list. */
static int check_groups(const char *expected_text)
{
    size_t expected_count = 0;
    char *copy = strdup(expected_text), *item, *comma;
    gid_t *expected = calloc(strlen(expected_text) + 1, sizeof(gid_t));
    int count = getgroups(0, NULL), actual_count, ok = 0;
    gid_t *actual = count >= 0 ? calloc((size_t)count + 1, sizeof(gid_t)) : NULL;

    if (!copy || !expected || !actual) {
        fprintf(stderr, "FAIL: native group query/allocation failed\n");
        goto done;
    }
    if (strcmp(copy, "none") != 0) {
        item = copy;
        do {
            comma = strchr(item, ',');
            if (comma) *comma = '\0';
            expected[expected_count++] = (gid_t)id_argument(item);
            item = comma ? comma + 1 : NULL;
        } while (item);
    }
    actual_count = getgroups(count, actual);
    if (actual_count != count || expected_count != (size_t)count) goto done;
    qsort(expected, expected_count, sizeof(*expected), compare_gid);
    qsort(actual, (size_t)count, sizeof(*actual), compare_gid);
    ok = memcmp(expected, actual, expected_count * sizeof(*actual)) == 0;
done:
    printf("%s: native supplementary-group multiset is unchanged (expected=%zu observed=%d)\n",
        ok ? "PASS" : "FAIL", expected_count, count);
    free(actual);
    free(expected);
    free(copy);
    return ok;
}

int main(int argc, char **argv)
{
    uid_t ruid, euid, suid, expected_uid;
    gid_t rgid, egid, sgid, expected_gid;
    int ok;
    if (argc != 3 && argc != 4) {
        fprintf(stderr, "Usage: %s HOST_UID HOST_GID [HOST_GROUPS]\n", argv[0]);
        return 2;
    }
    expected_uid = (uid_t)id_argument(argv[1]);
    expected_gid = (gid_t)id_argument(argv[2]);
    if (getresuid(&ruid, &euid, &suid) || getresgid(&rgid, &egid, &sgid)) {
        perror("FAIL: getresuid/getresgid");
        return 1;
    }
    ok = ruid == expected_uid && euid == expected_uid && suid == expected_uid &&
         rgid == expected_gid && egid == expected_gid && sgid == expected_gid;
    printf("%s: native IDs ruid=%ju euid=%ju suid=%ju rgid=%ju egid=%ju sgid=%ju\n",
        ok ? "PASS" : "FAIL", (uintmax_t)ruid, (uintmax_t)euid, (uintmax_t)suid,
        (uintmax_t)rgid, (uintmax_t)egid, (uintmax_t)sgid);
    if (argc == 4 && !check_groups(argv[3])) ok = 0;
    return ok ? 0 : 1;
}
