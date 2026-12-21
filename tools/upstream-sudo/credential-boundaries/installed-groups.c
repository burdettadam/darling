#define _POSIX_C_SOURCE 200809L
#include <unistd.h>
#include "protocol.h"

#if defined(_DARWIN_C_SOURCE) || defined(_DARWIN_UNLIMITED_GETGROUPS)
#error The child must observe installed groups, not directory group discovery
#endif

int cb_installed_groups(int capacity, gid_t *groups)
{
    return getgroups(capacity, groups);
}
