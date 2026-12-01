/* Native Linux half of the guest privilege regression. Never install set-ID. */
#define _GNU_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#include "contract-ids.h"

int main(int argc, char **argv)
{
    uid_t ruid, euid, suid, expected_uid;
    gid_t rgid, egid, sgid, expected_gid;
    int ok;
    if (argc != 3) {
        fprintf(stderr, "Usage: %s HOST_UID HOST_GID\n", argv[0]);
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
    return ok ? 0 : 1;
}
