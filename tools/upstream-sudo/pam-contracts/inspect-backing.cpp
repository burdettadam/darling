#include <darlingserver/guest-metadata.hpp>
#include <cerrno>
#include <cstdio>
#include <dirent.h>
#include <fcntl.h>
#include <memory>
#include <openssl/sha.h>
#include <sys/stat.h>
#include <unistd.h>

using DarlingServer::Filesystem::DeclaredObject;
using DarlingServer::Filesystem::DeclarationGeneration;
using DarlingServer::Filesystem::FinalSymlink;
using DarlingServer::Filesystem::GuestMetadataDeclaration;
using DarlingServer::Filesystem::InstallationDeclarations;
using DarlingServer::Filesystem::MountDomain;
using DarlingServer::Filesystem::NativeMetadata;
using DarlingServer::Filesystem::Object;

struct pam_stat_expectation {
    const char* path;
    uid_t uid;
    gid_t gid;
    mode_t mode;
};
#include "pam-live-account-expectations.h"

#ifdef PAM_NATIVE_VOLUMES
#include <linux/mount.h>
#include <linux/openat2.h>
#include <sched.h>
#include <sys/syscall.h>

// A bind mount has its own mount ID but must expose the exact object held
// by the root-owned registry. No name here comes from the guest.
static int inspectNativeVolumes(int merged, int upper)
{
    using DarlingServer::FD;
    struct stat prefix{}, root{};
    if (fstat(upper, &prefix) || fstat(merged, &root)) return -errno;
    const std::string key = std::to_string(prefix.st_uid) + "-" + std::to_string(prefix.st_dev) +
        "-" + std::to_string(prefix.st_ino) + ".";
    FD registry(open("/run/darling-volumes", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    struct stat parent{};
    if (!registry || fstat(registry.fd(), &parent)) return -errno;
    if (parent.st_uid || parent.st_gid || parent.st_mode != (S_IFDIR | 0700)) return -EPERM;
    unsigned mounts = 0, privateFiles = 0;
    for (const auto& row : pam_stat_expectations) {
        const std::string_view path(row.path);
        const char* volume = nullptr;
        if (path.substr(0, 6) == "Users/") volume = "homes";
        else if (path == "private/etc/passwd" || path == "private/etc/group") volume = "accounts";
        else if (path.substr(0, 18) == "private/etc/pam.d/") volume = "pam";
        struct open_how how{};
        how.flags = O_PATH | O_CLOEXEC;
        how.resolve = RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS;
        if (!volume) how.resolve |= RESOLVE_NO_XDEV;
        FD live(syscall(SYS_openat2, merged, row.path, &how, sizeof(how)));
        struct stat actual{};
        if (!live || fstat(live.fd(), &actual)) return -errno;
        if (actual.st_uid != row.uid || actual.st_gid != row.gid || actual.st_mode != row.mode)
            return -ESTALE;
        if (!volume) {
            if (row.mode != (S_IFREG | 0600) || actual.st_dev != root.st_dev || actual.st_nlink != 1)
                return -ESTALE;
            ++privateFiles;
            continue;
        }
        FD directory(openat(registry.fd(), (key + volume).c_str(), O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
        struct stat base{}, expected{};
        if (!directory || fstat(directory.fd(), &base)) return -errno;
        if (base.st_uid || base.st_gid || base.st_mode != (S_IFDIR | 0700) ||
            base.st_dev == parent.st_dev || base.st_dev == root.st_dev) return -EPERM;
        how.resolve |= RESOLVE_NO_XDEV;
        FD source(syscall(SYS_openat2, directory.fd(), row.path + path.rfind('/') + 1, &how, sizeof(how)));
        if (!source || fstat(source.fd(), &expected)) return -errno;
        if (actual.st_dev != expected.st_dev || actual.st_ino != expected.st_ino) return -ESTALE;
        ++mounts;
    }
    if (mounts != 7 || privateFiles != 3) return -ESTALE;
    std::puts("PAM_NATIVE_VOLUMES registered=7 private=3");
    return 0;
}
#endif

static int metadata(int fd, NativeMetadata& output)
{
    Object object;
    if (int error = Object::pin(fd, object))
        return error;
    return object.metadata(output);
}

static std::string hex(const DeclarationGeneration& digest)
{
    static constexpr char digits[] = "0123456789abcdef";
    std::string result;
    for (auto byte : digest) {
        result += digits[byte >> 4];
        result += digits[byte & 15];
    }
    return result;
}

static int matchReceipt(int receipt, uint64_t mount, std::string_view expected)
{
    NativeMetadata info{};
    if (int error = metadata(receipt, info))
        return error;
    if (info.mountId != mount)
        return -EXDEV;
    if (info.mode != (S_IFREG | 0600) || info.owner || info.group || info.links != 1)
        return -EPERM;
    char buffer[512];
    ssize_t size;
    do {
        size = pread(receipt, buffer, sizeof(buffer), 0);
    } while (size < 0 && errno == EINTR);
    if (size < 0)
        return -errno;
    return std::string_view(buffer, size) == expected ? 0 : -ESTALE;
}

static int checkReceipt(int receipt, int upper, int work, int journal, int catalogs, const char* source, const char* run,
    const InstallationDeclarations& mounted, const std::string& upperIdentities)
{
    NativeMetadata upperInfo{};
    if (int error = metadata(upper, upperInfo))
        return error;
    for (int directory : {work, journal, catalogs}) {
        NativeMetadata info{};
        if (int error = metadata(directory, info))
            return error;
        if (info.mountId != upperInfo.mountId)
            return -EXDEV;
    }
    const auto* declarations = mounted.generation();
    const auto* payloads = mounted.payloadGeneration();
    if (!declarations || !payloads)
        return -ENODATA;
    struct stat prefix{};
    if (fstat(upper, &prefix))
        return -errno;
    static_assert(DeclarationGeneration{}.size() == SHA256_DIGEST_LENGTH);
    DeclarationGeneration identities{};
    if (!SHA256(reinterpret_cast<const unsigned char*>(upperIdentities.data()), upperIdentities.size(), identities.data()))
        return -EIO;
    std::string expected = std::string("darling-pam-mount-observation 2\n") + source + "\n" + run + "\n" +
        std::to_string(prefix.st_dev) + "\n" + std::to_string(prefix.st_ino) + "\n" +
        hex(*declarations) + "\n" + hex(*payloads) + "\n" + hex(identities) + "\n";
    return matchReceipt(receipt, upperInfo.mountId, expected);
}

static int checkEmptyDirectory(const Object& object)
{
    int fd = openat(object.descriptor(), ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (fd < 0)
        return -errno;
    std::unique_ptr<DIR, int(*)(DIR*)> listing(fdopendir(fd), closedir);
    if (!listing) {
        const int error = -errno;
        close(fd);
        return error;
    }
    for (;;) {
        errno = 0;
        const dirent* entry = readdir(listing.get());
        if (!entry)
            return -errno;
        const std::string_view name(entry->d_name);
        if (name != "." && name != "..")
            return -ENOTEMPTY;
    }
}

static int checkDirectoryUnchanged(const Object& object, const struct stat& before)
{
    struct stat after{};
    if (fstat(object.descriptor(), &after))
        return -errno;
    return before.st_dev == after.st_dev && before.st_ino == after.st_ino &&
           before.st_mode == after.st_mode && before.st_uid == after.st_uid && before.st_gid == after.st_gid &&
           before.st_nlink == after.st_nlink &&
           before.st_mtim.tv_sec == after.st_mtim.tv_sec && before.st_mtim.tv_nsec == after.st_mtim.tv_nsec &&
           before.st_ctim.tv_sec == after.st_ctim.tv_sec && before.st_ctim.tv_nsec == after.st_ctim.tv_nsec
        ? 0 : -ESTALE;
}

static int inspectHome(int receipt, int upper, int catalogs, uint64_t upperMount, const char* source, const char* run,
    const MountDomain& domain, const InstallationDeclarations& mounted, const InstallationDeclarations& native)
{
    if (receipt < 0)
        return -ENODATA;
    DeclaredObject liveHome, upperHome;
    if (int error = mounted.bind(pam_valid_home, liveHome))
        return error;
    if (int error = native.bind(pam_valid_home, upperHome))
        return error;
    const auto& value = liveHome.declaration();
    struct stat prefix{}, directory{}, live{};
    if (fstat(upper, &prefix) || fstat(upperHome.object().descriptor(), &directory) ||
        fstat(liveHome.object().descriptor(), &live))
        return -errno;
    char mode[5];
    if (std::snprintf(mode, sizeof(mode), "%04o", static_cast<unsigned>(value.mode)) != 4)
        return -ESTALE;
    const std::string expected = std::string("darling-pam-stopped-home 1\n") + source + "\n" + run + "\n" +
        std::to_string(prefix.st_dev) + "\n" + std::to_string(prefix.st_ino) + "\n" +
        hex(*mounted.generation()) + "\n" + pam_valid_home + "\n" + std::to_string(value.uid) + "\n" +
        std::to_string(value.gid) + "\n" + mode + "\n" + std::to_string(directory.st_dev) + "\n" +
        std::to_string(directory.st_ino) + "\n";
    if (int error = matchReceipt(receipt, upperMount, expected))
        return error;
    if (int error = checkEmptyDirectory(upperHome.object()))
        return error;
    if (int error = checkEmptyDirectory(liveHome.object()))
        return error;
    Object current;
    if (int error = domain.openAt(domain.root(), pam_valid_home, FinalSymlink::NoFollow, current))
        return error;
    bool same = false;
    if (int error = liveHome.matches(current.descriptor(), same))
        return error;
    if (!same)
        return -ESTALE;
    InstallationDeclarations currentUpper;
    if (int error = InstallationDeclarations::snapshotAt(upper, catalogs, currentUpper))
        return error;
    DeclaredObject currentUpperHome;
    if (int error = currentUpper.bind(pam_valid_home, currentUpperHome))
        return error;
    if (int error = upperHome.matches(currentUpperHome.object().descriptor(), same))
        return error;
    if (!same || !currentUpper.generation() || *currentUpper.generation() != *native.generation())
        return -ESTALE;
    if (int error = checkDirectoryUnchanged(upperHome.object(), directory))
        return error;
    return checkDirectoryUnchanged(liveHome.object(), live);
}

// Read-only control for the direct PAM fixture. The caller supplies already
// checked roots and retains them until this call finishes.
extern "C" int inspect_pam_backing(int nsfd, int merged, int upper, int work, int journal, int catalogs, int receipt, int homeReceipt,
    const char* source, const char* run, const char* controlPath)
try
{
    if (!controlPath || !*controlPath)
        return -EINVAL;

#ifdef PAM_NATIVE_VOLUMES
    if (int error = inspectNativeVolumes(merged, upper)) return error;
    // Check the underlying single-mount catalog separately. Never attach
    // this nonrecursive clone or pass it to the ordinary guest.
    // open_tree checks the source against the calling thread's mount
    // namespace. Both namespace descriptors and the overlay are pinned.
    // Perform only the descriptor-based clone in the server namespace.
    DarlingServer::FD original(open("/proc/self/ns/mnt", O_RDONLY | O_CLOEXEC));
    if (!original || setns(nsfd, CLONE_NEWNS) < 0) {
        const int error = errno;
        std::fprintf(stderr, "PAM overlay namespace selection failed (%d)\n", error);
        return -error;
    }
    const int cloneFd = syscall(SYS_open_tree, merged, "",
        AT_EMPTY_PATH | OPEN_TREE_CLONE | OPEN_TREE_CLOEXEC);
    const int cloneError = errno;
    if (setns(original.fd(), CLONE_NEWNS) < 0) _exit(125);
    if (cloneFd < 0) {
        std::fprintf(stderr, "PAM overlay clone failed (%d)\n", cloneError);
        return -cloneError;
    }
    DarlingServer::FD overlay(cloneFd);
    merged = overlay.fd();
    constexpr const char* scope = "OVERLAY";
#else
    (void)nsfd;
    constexpr const char* scope = "LIVE";
#endif
    MountDomain domain;
    if (int error = MountDomain::capture(merged, domain)) {
        std::fprintf(stderr, "PAM mount capture failed (%d)\n", error);
        return error;
    }

    InstallationDeclarations mounted;
    if (int error = InstallationDeclarations::snapshotAt(domain.root().descriptor(), catalogs, mounted)) {
        std::fprintf(stderr, "PAM mounted snapshot failed (%d)\n", error);
        return error;
    }
    InstallationDeclarations native;
    if (int error = InstallationDeclarations::snapshotAt(upper, catalogs, native)) {
        std::fprintf(stderr, "PAM upper snapshot failed (%d)\n", error);
        return error;
    }
    if (mounted.state() != InstallationDeclarations::State::Snapshot ||
        native.state() != InstallationDeclarations::State::Snapshot)
        return -EINVAL;
    // The native upper is a directory on its containing filesystem, so it
    // cannot itself be captured as a MountDomain. The second snapshot uses
    // the same receipt and is used solely to hold the wrong-view control.
    if (!native.generation() || !native.payloadGeneration() ||
        *native.generation() != *mounted.generation() || *native.payloadGeneration() != *mounted.payloadGeneration())
        return -ESTALE;
    NativeMetadata liveInfo{}, upperInfo{};
    if (int error = domain.root().metadata(liveInfo))
        return error;
    if (int error = metadata(upper, upperInfo))
        return error;
    if (liveInfo.mountId == upperInfo.mountId)
        return -EXDEV;

    constexpr size_t expectedCount = sizeof(pam_stat_expectations) / sizeof(pam_stat_expectations[0]);
    static_assert(expectedCount == 10, "the direct PAM observer must cover all ten account declarations");
    if (mounted.catalogCount() != 1 || native.catalogCount() != 1 ||
        mounted.size() != expectedCount || native.size() != expectedCount)
        return -ESTALE;

    const auto snapshot = mounted.snapshot();
    std::string upperIdentities;
    for (const auto& expected : pam_stat_expectations) {
        Object object;
        if (int error = domain.openAt(domain.root(), expected.path, FinalSymlink::NoFollow, object))
            return error;
        DeclaredObject declared;
        if (int error = mounted.lookup(object.descriptor(), snapshot, declared))
            return error;
        const auto& value = declared.declaration();
        const auto kind = S_ISDIR(expected.mode) ? GuestMetadataDeclaration::Kind::Directory
                                               : GuestMetadataDeclaration::Kind::File;
        if (declared.protectedInput() || value.path != expected.path || value.component != "accounts" ||
            value.kind != kind || value.uid != expected.uid || value.gid != expected.gid ||
            value.mode != (expected.mode & 07777))
            return -ESTALE;

        DeclaredObject upperObject, unexpected;
        if (int error = native.bind(expected.path, upperObject))
            return error;
        const int descriptor = upperObject.object().descriptor();
        struct stat upperObjectInfo{};
        if (fstat(descriptor, &upperObjectInfo))
            return -errno;
        upperIdentities += std::string(expected.path) + "\t" + std::to_string(upperObjectInfo.st_dev) + "\t" +
            std::to_string(upperObjectInfo.st_ino) + "\n";
        const int result = mounted.lookup(descriptor, snapshot, unexpected);
        if (result != -ENOENT)
            return result ? result : -ESTALE;
    }

    if (int error = checkReceipt(receipt, upper, work, journal, catalogs, source, run, mounted, upperIdentities))
        return error;

    Object control;
    if (int error = domain.openAt(domain.root(), controlPath, FinalSymlink::NoFollow, control))
        return error;
    DeclaredObject unused;
    const int result = mounted.lookup(control.descriptor(), snapshot, unused);
    if (result != -ENOENT)
        return result ? result : -ESTALE;
    std::printf("PAM_%s_CATALOG rows=%zu upper_refusals=%zu unlisted_refusals=1\n", scope, expectedCount, expectedCount);
    const int home = inspectHome(homeReceipt, upper, catalogs, upperInfo.mountId, source, run, domain, mounted, native);
    std::printf("PAM_%s_HOME status=%d\n", scope, home);
    return 0;
}
catch (const std::bad_alloc&)
{
    return -ENOMEM;
}
