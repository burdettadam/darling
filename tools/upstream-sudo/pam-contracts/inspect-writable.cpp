#include <darlingserver/filesystem-object.hpp>
#include <darlingserver/filesystem-records.hpp>

#include <cerrno>
#include <fcntl.h>
#include <linux/capability.h>
#include <sys/fsuid.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace {

using DarlingServer::FD;
using DarlingServer::Filesystem::NativeMetadata;
using DarlingServer::Filesystem::Object;
using namespace DarlingServer::Filesystem::Records;

int checkOrdinaryCaller(uid_t uid, gid_t gid)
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

int pinFixtureFile(const Object& fixture, const char* name, uint64_t mount, uid_t uid, gid_t gid,
    Object& object, NativeMetadata& metadata)
{
    FD fd(openat(fixture.descriptor(), name, O_PATH | O_NOFOLLOW | O_CLOEXEC));
    if (fd.fd() < 0)
        return -errno;
    if (int error = Object::pin(fd.fd(), object))
        return error;
    if (int error = object.metadata(metadata))
        return error;
    if (metadata.mountId != mount)
        return -EXDEV;
    if (metadata.mode != (S_IFREG | 0600) || metadata.owner != uid ||
        metadata.group != gid || metadata.links != 1)
        return -ESTALE;
    return 0;
}

} // namespace

// The observer supplies a held descriptor for the inert fixture after dropping
// privileges. All identity comparisons stay local to this call.
extern "C" int inspect_pam_writable(int fixtureFd, uint64_t mountedId, uid_t uid, gid_t gid)
{
    if (!mountedId || !uid || !gid)
        return -EINVAL;
    if (int error = checkOrdinaryCaller(uid, gid))
        return error;

    int flags = fcntl(fixtureFd, F_GETFL);
    if (flags < 0)
        return -errno;
    if (!(flags & O_PATH))
        return -EINVAL;

    Object fixture;
    NativeMetadata directory{};
    if (int error = Object::pin(fixtureFd, fixture))
        return error;
    if (int error = fixture.metadata(directory))
        return error;
    if (directory.mountId != mountedId)
        return -EXDEV;
    if (directory.mode != (S_IFDIR | 0700) || directory.owner != uid || directory.group != gid)
        return -ESTALE;

    Object object, control;
    NativeMetadata objectInfo{}, controlInfo{};
    if (int error = pinFixtureFile(fixture, "object", mountedId, uid, gid, object, objectInfo))
        return error;
    if (int error = pinFixtureFile(fixture, "control", mountedId, uid, gid, control, controlInfo))
        return error;
    if (DarlingServer::Filesystem::sameNativeIdentity(objectInfo, controlInfo))
        return -ESTALE;

    constexpr VolumeId volume{'p','a','m','-','f','i','d'};
    constexpr GenerationId generation{1};
    auto capture = [&](const Object& held, Key& key) {
        uint64_t mount = 0;
        if (int error = captureKey(held.descriptor(), volume, generation, NativeHandleProfile::IdentityOnly, key, mount))
            return error;
        return mount == mountedId ? 0 : -EXDEV;
    };

    Key first, repeated, different;
    if (int error = capture(object, first))
        return error;
    if (int error = capture(object, repeated))
        return error;
    if (int error = capture(control, different))
        return error;
    return first == repeated && first != different ? 0 : -ESTALE;
}
