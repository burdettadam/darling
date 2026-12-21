#include IMAGE_GENERATION_SOURCE
#include <cstdio>
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const int expectedInvalid = std::stoi(argv[1]);
    int invalid = DarlingServer::Filesystem::erofsMount(-1);
    int fd = open(".", O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (fd < 0) return 3;
    struct statfs native{};
    if (fstatfs(fd, &native) < 0) { close(fd); return 4; }
    int wrongFilesystem = DarlingServer::Filesystem::erofsMount(fd);
    close(fd);
    std::printf("invalid_fd=%d expected_invalid_fd=%d wrong_filesystem=%d native_magic=%lx\n", invalid, expectedInvalid, wrongFilesystem, static_cast<unsigned long>(native.f_type));
    return invalid == expectedInvalid && native.f_type != EROFS_SUPER_MAGIC_V1 && wrongFilesystem == -ENOTSUP ? 0 : 1;
}
