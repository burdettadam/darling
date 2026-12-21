#ifndef DARLING_CREDENTIAL_BOUNDARY_PROTOCOL_H
#define DARLING_CREDENTIAL_BOUNDARY_PROTOCOL_H

#include <stdint.h>
#include <sys/types.h>

/* Fixed-width, big-endian records. No native structs cross the socket. */
#define CB_MAGIC 0x44434231u
#define CB_VERSION 1u
#define CB_GROUPS 32u
#define CB_WORDS (12u + CB_GROUPS)
#define CB_NONCE 64u
#define CB_SIZE (CB_WORDS * 4u + CB_NONCE)

enum cb_kind {
    CB_MAIN = 1, CB_CHILD_CHANNEL = 2, CB_WORKER = 3,
    CB_CHANGED = 4, CB_CHILD = 5, CB_PARENT = 6, CB_ERROR = 7
};
enum cb_field {
    CB_F_MAGIC, CB_F_VERSION, CB_F_KIND, CB_F_ERROR,
    CB_F_PID, CB_F_TID, CB_F_RUID, CB_F_EUID, CB_F_RGID, CB_F_EGID,
    CB_F_COUNT, CB_F_DETAIL, CB_F_GROUPS
};
enum cb_error_stage {
    CB_E_ENTRY = 1, CB_E_GROUP_SETUP, CB_E_THREAD, CB_E_PROTOCOL,
    CB_E_FORK, CB_E_MUTATION, CB_E_WAIT, CB_E_FINAL
};

struct cb_observation {
    uint32_t pid, tid, ruid, euid, rgid, egid;
    int count;
    gid_t groups[CB_GROUPS];
};

/* This implementation is in a separate POSIX-only translation unit. */
int cb_installed_groups(int capacity, gid_t *groups);

#endif
