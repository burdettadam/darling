#include <cstdint>
#include <charconv>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

extern "C" int check_pam_published_store(int, uint64_t, uid_t, gid_t, int, const char*, const char*);
extern "C" int check_pam_writable_store(int, uint64_t, uid_t, gid_t, int);

static int readOnlyDirectory(const char* descriptor)
{
    int fd = -1;
    const auto end = descriptor + std::strlen(descriptor);
    const auto parsed = std::from_chars(descriptor, end, fd);
    struct stat info{};
    const int flags = fcntl(fd, F_GETFL);
    if (parsed.ec != std::errc{} || parsed.ptr != end || fd <= STDERR_FILENO ||
        flags < 0 || (flags & (O_ACCMODE | O_PATH)) != O_RDONLY || fstat(fd, &info) || !S_ISDIR(info.st_mode))
        return -1;
    return fd;
}

int main(int argc, char** argv)
{
    const bool seedPath = argc == 6 && !std::strcmp(argv[1], "seed");
    const bool seedHeld = argc == 6 && !std::strcmp(argv[1], "seed-fd");
    const bool resumePath = argc == 3 && !std::strcmp(argv[1], "resume");
    const bool resumeHeld = argc == 3 && !std::strcmp(argv[1], "resume-fd");
    if (!seedPath && !seedHeld && !resumePath && !resumeHeld)
        return 2;
    int scope = seedHeld || resumeHeld ? readOnlyDirectory(argv[2]) :
        open(argv[2], O_PATH | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    struct statx info{};
    if (scope < 0 || statx(scope, "", AT_EMPTY_PATH, STATX_MNT_ID, &info) ||
        !(info.stx_mask & STATX_MNT_ID))
        return 2;
    int result;
    if (seedPath || seedHeld) {
        int catalog = seedHeld ? readOnlyDirectory(argv[3]) :
            open(argv[3], O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        if (catalog < 0 || catalog == scope)
            return 2;
        if (seedHeld) {
            struct stat projected{};
            if (fstat(catalog, &projected) || projected.st_uid || projected.st_gid ||
                projected.st_mode != (S_IFDIR | 0555) ||
                faccessat(catalog, ".", W_OK, AT_EACCESS) == 0 || errno != EACCES)
                return 2;
        }
        result = check_pam_published_store(scope, info.stx_mnt_id, getuid(), getgid(),
            catalog, argv[4], argv[5]);
        close(catalog);
    } else {
        result = check_pam_writable_store(scope, info.stx_mnt_id, getuid(), getgid(), 1);
    }
    close(scope);
    std::printf("%d\n", result);
    return result ? 1 : 0;
}
