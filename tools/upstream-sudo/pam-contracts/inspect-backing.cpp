#include <darlingserver/guest-metadata.hpp>
#include <cerrno>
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
    const InstallationDeclarations& mounted)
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
    std::string expected = std::string("darling-pam-mount-observation 1\n") + source + "\n" + run + "\n" +
        std::to_string(prefix.st_dev) + "\n" + std::to_string(prefix.st_ino) + "\n" +
        hex(*declarations) + "\n" + hex(*payloads) + "\n";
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
    if (int error = checkReceipt(receipt, upper, work, journal, catalogs, source, run, mounted))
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

    constexpr auto servicePath = "private/etc/pam.d/darling-sudo-test";
    Object service;
    if (int error = domain.openAt(domain.root(), servicePath, FinalSymlink::NoFollow, service))
        return error;
    DeclaredObject declared;
    if (int error = mounted.lookup(service.descriptor(), mounted.snapshot(), declared))
        return error;
    const auto& value = declared.declaration();
    if (declared.protectedInput() || value.path != servicePath || value.component != "accounts" ||
        value.kind != GuestMetadataDeclaration::Kind::File || value.uid || value.gid || value.mode != 0644)
        return -ESTALE;

    Object control;
    if (int error = domain.openAt(domain.root(), controlPath, FinalSymlink::NoFollow, control))
        return error;
    DeclaredObject unused;
    int result = mounted.lookup(control.descriptor(), mounted.snapshot(), unused);
    if (result != -ENOENT)
        return result ? result : -ESTALE;

    DeclaredObject upperObject;
    if (int error = native.bind(servicePath, upperObject))
        return error;
    result = mounted.lookup(upperObject.object().descriptor(), mounted.snapshot(), unused);
    return result == -ENOENT ? 0 : result ? result : -ESTALE;
}
catch (const std::bad_alloc&)
{
    return -ENOMEM;
}
