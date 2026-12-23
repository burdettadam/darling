#include <darlingserver/guest-metadata.hpp>
#include <cerrno>
#include <cstdio>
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

static int checkReceipt(int receipt, int upper, int work, int journal, int catalogs, const char* source, const char* run,
    const InstallationDeclarations& mounted, const std::string& upperIdentities)
{
    NativeMetadata upperInfo{}, receiptInfo{};
    if (int error = metadata(upper, upperInfo))
        return error;
    for (int directory : {work, journal, catalogs}) {
        NativeMetadata info{};
        if (int error = metadata(directory, info))
            return error;
        if (info.mountId != upperInfo.mountId)
            return -EXDEV;
    }
    if (int error = metadata(receipt, receiptInfo))
        return error;
    if (upperInfo.mountId != receiptInfo.mountId)
        return -EXDEV;
    if (receiptInfo.mode != (S_IFREG | 0600) || receiptInfo.owner || receiptInfo.group || receiptInfo.links != 1)
        return -EPERM;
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
    char buffer[512];
    ssize_t size;
    do {
        size = pread(receipt, buffer, sizeof(buffer), 0);
    } while (size < 0 && errno == EINTR);
    if (size < 0)
        return -errno;
    return std::string_view(buffer, size) == expected ? 0 : -ESTALE;
}

// Read-only control for the direct PAM fixture. The caller supplies already
// checked roots and retains them until this call finishes.
extern "C" int inspect_pam_backing(int merged, int upper, int work, int journal, int catalogs, int receipt,
    const char* source, const char* run, const char* controlPath)
try
{
    if (!controlPath || !*controlPath)
        return -EINVAL;

    MountDomain domain;
    if (int error = MountDomain::capture(merged, domain))
        return error;

    InstallationDeclarations mounted;
    if (int error = InstallationDeclarations::snapshotAt(domain.root().descriptor(), catalogs, mounted))
        return error;
    InstallationDeclarations native;
    if (int error = InstallationDeclarations::snapshotAt(upper, catalogs, native))
        return error;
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
    std::printf("PAM_LIVE_CATALOG rows=%zu upper_refusals=%zu unlisted_refusals=1\n", expectedCount, expectedCount);
    return 0;
}
catch (const std::bad_alloc&)
{
    return -ENOMEM;
}
