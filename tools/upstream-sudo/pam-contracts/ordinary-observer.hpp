#pragma once

#include <cerrno>
#include <linux/capability.h>
#include <sys/fsuid.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace DarlingSudoObserver {

inline int checkOrdinaryCaller(uid_t uid, gid_t gid)
{
    uid_t real, effective, saved;
    gid_t realGroup, effectiveGroup, savedGroup;
    if (getresuid(&real, &effective, &saved) || getresgid(&realGroup, &effectiveGroup, &savedGroup))
        return -errno;
    // Linux's invalid all-ones ID returns the current filesystem ID unchanged.
    if (real != uid || effective != uid || saved != uid ||
        realGroup != gid || effectiveGroup != gid || savedGroup != gid ||
        static_cast<uid_t>(setfsuid(static_cast<uid_t>(-1))) != uid ||
        static_cast<gid_t>(setfsgid(static_cast<gid_t>(-1))) != gid)
        return -EPERM;

    int groups = getgroups(0, nullptr);
    if (groups < 0)
        return -errno;
    if (groups != 0)
        return -EPERM;

    int noNewPrivileges = prctl(PR_GET_NO_NEW_PRIVS, 0UL, 0UL, 0UL, 0UL);
    if (noNewPrivileges < 0)
        return -errno;
    if (noNewPrivileges != 1)
        return -EPERM;

    struct __user_cap_header_struct header{_LINUX_CAPABILITY_VERSION_3, 0};
    struct __user_cap_data_struct capabilities[2]{};
    if (syscall(SYS_capget, &header, capabilities) < 0)
        return -errno;
    for (const auto& part : capabilities)
        if (part.effective || part.permitted || part.inheritable)
            return -EPERM;
    return 0;
}

} // namespace DarlingSudoObserver
