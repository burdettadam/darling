#include "ordinary-observer.hpp"

#include <darlingserver/development-copy.hpp>
#include <darlingserver/filesystem-path-resolver.hpp>
#include <darlingserver/metadata-parser.hpp>

#include <algorithm>
#include <cerrno>
#include <dirent.h>
#include <fcntl.h>
#include <memory>
#include <new>
#include <set>
#include <string_view>
#include <sys/stat.h>
#include <unistd.h>

namespace {

using DarlingServer::FD;
using namespace DarlingServer::Filesystem;
using namespace DarlingServer::Filesystem::Records;

constexpr std::string_view beforeBytes = "before\n";
constexpr std::string_view afterBytes = "after!\n";
constexpr std::string_view controlBytes = "control\n";
static_assert(beforeBytes.size() == afterBytes.size());

int checkNative(const Object& object, uint64_t mount, uid_t uid, gid_t gid, mode_t mode)
{
    NativeMetadata metadata{};
    if (int error = object.metadata(metadata))
        return error;
    if (metadata.mountId != mount)
        return -EXDEV;
    if (metadata.mode != mode || metadata.owner != uid || metadata.group != gid ||
        (S_ISREG(mode) && metadata.links != 1))
        return -ESTALE;
    return 0;
}

int pinDirectory(const Object& aperture, const char* name, uint64_t mount, uid_t uid, gid_t gid, Object& output)
{
    FD fd(openat(aperture.descriptor(), name, O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    if (fd.fd() < 0)
        return -errno;
    if (int error = Object::pin(fd.fd(), output))
        return error;
    return checkNative(output, mount, uid, gid, S_IFDIR | 0700);
}

int checkNames(const Object& directory, std::initializer_list<std::string_view> expected)
{
    std::set<std::string_view> missing(expected);
    FD fd(openat(directory.descriptor(), ".", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    if (fd.fd() < 0)
        return -errno;
    DIR* raw = fdopendir(fd.fd());
    if (!raw)
        return -errno;
    fd.extract();
    std::unique_ptr<DIR, int(*)(DIR*)> stream(raw, closedir);
    while (true) {
        errno = 0;
        auto* entry = readdir(stream.get());
        if (!entry) {
            if (errno)
                return -errno;
            return missing.empty() ? 0 : -ENODATA;
        }
        std::string_view name(entry->d_name);
        if (name != "." && name != ".." && missing.erase(name) != 1)
            return -ESTALE;
    }
}

int checkNativeBytes(const Object& object, std::string_view expected)
{
    char bytes[controlBytes.size() + 1];
    if (expected.size() >= sizeof(bytes))
        return -E2BIG;
    ssize_t count;
    do {
        count = pread(object.descriptor(), bytes, expected.size() + 1, 0);
    } while (count < 0 && errno == EINTR);
    if (count < 0)
        return -errno;
    return std::string_view(bytes, static_cast<size_t>(count)) == expected ? 0 : -ESTALE;
}

int checkContents(FilesystemAuthority& authority, const RecordedReference& file, std::string_view expected)
{
    std::vector<uint8_t> bytes;
    if (int error = authority.read(file, 0, expected.size() + 1, bytes))
        return error;
    return std::equal(bytes.begin(), bytes.end(), expected.begin(), expected.end()) ? 0 : -ESTALE;
}

int checkRecorded(FilesystemAuthority& authority, const PathResolver& paths, const OperationCredentials& credentials,
    const char* path, const RecordedReference& file, const Metadata& expected, size_t expectedSize, RecordedStatus& held)
{
    if (int error = authority.status(file, held))
        return error;
    RecordedStatus named{};
    if (int error = paths.status(path, credentials, PathFinalSymlink::Reject, named))
        return error;
    if (!(held.metadata == expected) || !(named.metadata == expected) || held.key != named.key ||
        held.logicalLinks != 1 || named.logicalLinks != 1 || named.nativeSize != expectedSize ||
        held.nativeSize != expectedSize ||
        !held.writableFileNumber || !*held.writableFileNumber || held.writableFileNumber != named.writableFileNumber)
        return -ESTALE;
    return 0;
}

int exercise(FilesystemAuthority& authority, const OperationCredentials& credentials,
    Metadata objectMetadata, const Metadata& controlMetadata, bool resume)
{
    PathContext context;
    if (int error = PathContext::create(authority, context))
        return error;
    PathResolver paths(std::move(context));

    RecordedReference object, control, denied;
    int refusal = paths.open("/control", credentials, DataAccess::ReadWrite, PathFinalSymlink::Reject, denied);
    if (refusal != -EACCES || denied)
        return refusal && refusal != -EACCES ? refusal : -ESTALE;
    if (int error = paths.open("/control", credentials, DataAccess::Read, PathFinalSymlink::Reject, control))
        return error;
    if (int error = paths.open("/object", credentials, resume ? DataAccess::Read : DataAccess::ReadWrite,
        PathFinalSymlink::Reject, object))
        return error;

    RecordedStatus original{}, originalControl{};
    if (int error = checkRecorded(authority, paths, credentials, "/object", object,
        objectMetadata, beforeBytes.size(), original))
        return error;
    if (int error = checkRecorded(authority, paths, credentials, "/control", control,
        controlMetadata, controlBytes.size(), originalControl))
        return error;
    if (original.key == originalControl.key || original.writableFileNumber == originalControl.writableFileNumber)
        return -ESTALE;
    if (int error = checkContents(authority, object, resume ? afterBytes : beforeBytes))
        return error;
    if (int error = checkContents(authority, control, controlBytes))
        return error;

    if (!resume) {
        const std::vector<uint8_t> payload(afterBytes.begin(), afterBytes.end());
        if (int error = authority.write(object, credentials, 0, payload))
            return error;
        if (int error = authority.syncFile(object))
            return error;
        ++objectMetadata.contentRevision;
    }

    RecordedStatus current{}, currentControl{};
    if (int error = checkRecorded(authority, paths, credentials, "/object", object,
        objectMetadata, afterBytes.size(), current))
        return error;
    if (int error = checkRecorded(authority, paths, credentials, "/control", control,
        controlMetadata, controlBytes.size(), currentControl))
        return error;
    if (original.key != current.key || original.writableFileNumber != current.writableFileNumber ||
        originalControl.key != currentControl.key || originalControl.writableFileNumber != currentControl.writableFileNumber)
        return -ESTALE;
    if (int error = checkContents(authority, object, afterBytes))
        return error;
    return checkContents(authority, control, controlBytes);
}

struct CatalogSelection {
    int descriptor;
    const char* declarations;
    const char* payloads;
};

int checkWritableStore(int aperture, uint64_t mount, uid_t uid, gid_t gid, int resume,
    const CatalogSelection* selection)
try {
    if (!mount || !uid || !gid || (resume != 0 && resume != 1) || (selection && resume))
        return -EINVAL;
    if (int error = DarlingSudoObserver::checkOrdinaryCaller(uid, gid))
        return error;

    Object scope, root, stage, store;
    if (int error = Object::pin(aperture, scope))
        return error;
    if (int error = checkNative(scope, mount, uid, gid, S_IFDIR | 0700))
        return error;
    if (int error = checkNames(scope, {"root", "stage", "store"}))
        return error;
    if (int error = pinDirectory(scope, "root", mount, uid, gid, root))
        return error;
    if (int error = pinDirectory(scope, "stage", mount, uid, gid, stage))
        return error;
    if (int error = pinDirectory(scope, "store", mount, uid, gid, store))
        return error;
    if (int error = checkNames(root, {"object", "control"}))
        return error;

    const Metadata rootMetadata{Kind::Directory, uid, gid, 0700, 1};
    const Metadata objectMetadata{Kind::Regular, uid, gid, 0600, resume ? 2u : 1u};
    const Metadata controlMetadata{Kind::Regular, uid, gid, 0400, 1};
    DevelopmentDeclarations expected{};
    expected.seeds = {{"", rootMetadata}, {"object", objectMetadata}, {"control", controlMetadata}};
    WritableObjectPins pins;
    if (int error = pinPrivateDevelopment(root.descriptor(), expected, pins))
        return error;
    for (const auto& name : {"object", "control"})
        if (int error = checkNative(*pins.at(name), mount, uid, gid, S_IFREG | 0600))
            return error;
    if (int error = checkNativeBytes(*pins.at("object"), resume ? afterBytes : beforeBytes))
        return error;
    if (int error = checkNativeBytes(*pins.at("control"), controlBytes))
        return error;

    constexpr VolumeId id{'p','a','m','-','w','r','i','t','a','b','l','e'};
    constexpr GenerationId generation{1};
    const ComponentVolume volume{id, generation, false, NativeHandleProfile::IdentityOnly, true,
        GuestReportingSelection{INT32_MAX, {GuestStatSource::BackingObservation, 0, 0}}};
    FilesystemAuthority authority;
    int error;
    if (selection) {
        expected.subtree = "root";
        if (!MetadataParsing::decodeDigest(selection->declarations, expected.generation) ||
            !MetadataParsing::decodeDigest(selection->payloads, expected.payloadGeneration))
            return -EINVAL;
        InstallationDeclarations snapshot;
        if (int failed = InstallationDeclarations::snapshotAt(scope.descriptor(), selection->descriptor, snapshot))
            return failed;
        error = seedDeclaredDevelopment(root.descriptor(), stage.descriptor(), store.descriptor(),
            volume, expected, snapshot, pins, authority);
    } else if (resume) {
        // A clean reload validates the revised inventory and bytes independently.
        error = FilesystemAuthority::resumeDevelopment(root.descriptor(), stage.descriptor(), store.descriptor(),
            volume, {}, authority, &pins, &expected.seeds);
    } else {
        error = FilesystemAuthority::seedDevelopment(root.descriptor(), stage.descriptor(), store.descriptor(),
            volume, expected.seeds, {}, authority, &pins);
    }
    if (error)
        return error;

    const OperationCredentials credentials{uid, uid, gid, gid, {}, 0077};
    if ((error = exercise(authority, credentials, objectMetadata, controlMetadata, resume != 0)))
        return error;
    if ((error = authority.close()))
        return error;
    if (authority.closeStatus() != CloseStatus::Confirmed)
        return -EIO;
    if ((error = checkNativeBytes(*pins.at("object"), afterBytes)))
        return error;
    return checkNativeBytes(*pins.at("control"), controlBytes);
}
catch (const std::bad_alloc&) {
    return -ENOMEM;
}

} // namespace

// Detached development controls only. No process receives a guest attachment.
extern "C" int check_pam_writable_store(int aperture, uint64_t mount, uid_t uid, gid_t gid, int resume)
{
    return checkWritableStore(aperture, mount, uid, gid, resume, nullptr);
}

// The caller supplies the selected publication digests independently of the
// readable catalog. Catalog bytes can veto the fixture's expected metadata.
extern "C" int check_pam_published_store(int aperture, uint64_t mount, uid_t uid, gid_t gid,
    int catalog, const char* declarations, const char* payloads)
{
    if (catalog < 0 || !declarations || !payloads)
        return -EINVAL;
    const CatalogSelection selection{catalog, declarations, payloads};
    return checkWritableStore(aperture, mount, uid, gid, 0, &selection);
}
