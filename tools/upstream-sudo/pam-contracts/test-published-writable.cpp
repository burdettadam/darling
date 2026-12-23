#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

extern "C" int check_pam_published_store(int, uint64_t, uid_t, gid_t, int, const char*, const char*);
extern "C" int check_pam_writable_store(int, uint64_t, uid_t, gid_t, int);

int main(int argc, char** argv)
{
    const bool seed = argc == 6 && !std::strcmp(argv[1], "seed");
    const bool resume = argc == 3 && !std::strcmp(argv[1], "resume");
    if (!seed && !resume)
        return 2;
    int scope = open(argv[2], O_PATH | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    struct statx info{};
    if (scope < 0 || statx(scope, "", AT_EMPTY_PATH, STATX_MNT_ID, &info) ||
        !(info.stx_mask & STATX_MNT_ID))
        return 2;
    int result;
    if (seed) {
        int catalog = open(argv[3], O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        if (catalog < 0)
            return 2;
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
