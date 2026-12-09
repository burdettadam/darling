/* A disposable policy-test command; it never changes its own identity. */
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

#if defined(DARLING_POLICY_PUBLIC_DIRECTORY) && \
    (!defined(DARLING_POLICY_PUBLIC_FILE_READ) || \
     !defined(DARLING_POLICY_STARTUP_PIPE_STREAMS) || \
     !defined(DARLING_POLICY_READONLY_STAT) || !defined(DARLING_POLICY_MACH_VM))
#error "Directory acceptance requires the composed file, stream, stat and Mach VM profiles"
#endif

#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
#include <sys/param.h>
#endif

#ifdef DARLING_POLICY_PUBLIC_FILE_READ
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdlib.h>
#include <sys/uio.h>

static const char file_contents[] = "explicitly declared private configuration\n";
static int shared_file_read;
#endif

#ifdef DARLING_POLICY_MACH_VM
#include <mach/mach.h>
#include <mach/mach_vm.h>
#include <mach/memory_object_types.h>

/* Public named-entry mapping exercises the guest S2C provider. Self-task
 * vm_allocate/protect/deallocate alone use native fast paths in Darling.
 * See initial-macho/README.md for the source trace and coverage boundary. */
static int shared_memory_command(void)
{
    const mach_vm_size_t page = vm_page_size;
    mach_vm_address_t first = 0, second = 0;
    memory_object_size_t size = page;
    mach_port_t entry = MACH_PORT_NULL;
    int first_mapped = 0, second_mapped = 0;
#ifdef DARLING_POLICY_PUBLIC_FILE_READ
    int file = -1;
#endif
    const char *failure = NULL;
    const vm_prot_t access = VM_PROT_READ | VM_PROT_WRITE;

#define VM_REQUIRE(condition, label) \
    do { if (!(condition)) { failure = label; goto cleanup; } } while (0)

    VM_REQUIRE(page >= 4096 && page <= 1024 * 1024 && !(page & (page - 1)),
        "bounded power-of-two page size");
    VM_REQUIRE(mach_make_memory_entry_64(mach_task_self(), &size, 0,
        access | MAP_MEM_NAMED_CREATE, &entry, MACH_PORT_NULL) == KERN_SUCCESS &&
        entry != MACH_PORT_NULL && size == page, "create one-page named entry");

    /* Two-page alignment makes the production server reserve extra space
     * and invoke S2C munmap to trim the unused part of that reservation. */
    const mach_vm_offset_t mask = 2 * page - 1;
    VM_REQUIRE(mach_vm_map(mach_task_self(), &first, page, mask, VM_FLAGS_ANYWHERE,
        entry, 0, FALSE, access, access, VM_INHERIT_NONE) == KERN_SUCCESS,
        "map aligned named entry");
    first_mapped = 1;
    VM_REQUIRE(!(first & mask), "requested mapping alignment");
    VM_REQUIRE(mach_vm_map(mach_task_self(), &second, page, 0, VM_FLAGS_ANYWHERE,
        entry, 0, FALSE, access, access, VM_INHERIT_NONE) == KERN_SUCCESS,
        "map second view of named entry");
    second_mapped = 1;
    VM_REQUIRE(first != second, "distinct shared views");

    volatile unsigned char *left = (volatile unsigned char *)first;
    volatile unsigned char *right = (volatile unsigned char *)second;
    for (mach_vm_size_t index = 0; index < page; ++index)
        VM_REQUIRE(left[index] == 0 && right[index] == 0, "zero-filled shared views");
    for (mach_vm_size_t index = 0; index < page; ++index)
        left[index] = (unsigned char)(index * 37 + 11);
    for (mach_vm_size_t index = 0; index < page; ++index)
        VM_REQUIRE(right[index] == (unsigned char)(index * 37 + 11), "shared written contents");
    right[0] = 0xa5;
    right[page - 1] = 0x5a;
    VM_REQUIRE(left[0] == 0xa5 && left[page - 1] == 0x5a, "shared reverse writes");

#ifdef DARLING_POLICY_PUBLIC_FILE_READ
    file = open("/private/config", O_RDONLY);
    VM_REQUIRE(file >= 0 && read(file, (void*)first, sizeof(file_contents) - 1) ==
        (ssize_t)(sizeof(file_contents) - 1), "file data into shared named mapping");
    VM_REQUIRE(!memcmp((const void*)second, file_contents, sizeof(file_contents) - 1),
        "file delivery is visible in the second shared view");
    VM_REQUIRE(close(file) == 0, "close shared mapping source"); file = -1;
    shared_file_read = 1;
#endif

cleanup:
#ifdef DARLING_POLICY_PUBLIC_FILE_READ
    if (file >= 0) close(file);
#endif
    if (second_mapped && mach_vm_deallocate(mach_task_self(), second, page) != KERN_SUCCESS && !failure)
        failure = "release second mapping";
    if (first_mapped && mach_vm_deallocate(mach_task_self(), first, page) != KERN_SUCCESS && !failure)
        failure = "release first mapping";
    if (entry != MACH_PORT_NULL && mach_port_deallocate(mach_task_self(), entry) != KERN_SUCCESS && !failure)
        failure = "release named-entry port";
    if (failure) {
        fprintf(stderr, "FAIL public Mach VM command: %s\n", failure);
        return 1;
    }
    puts("MACH_VM_SHARED_MAP zero_fill=1 shared_writes=1 aligned=1 mappings_released=1 port_released=1");
    return fflush(stdout) == 0 ? 0 : 1;
#undef VM_REQUIRE
}
#endif

#ifdef DARLING_POLICY_READONLY_STAT
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>

/* The isolated build exports fixed-path hooks for both stat layouts and
 * separately opts public stat/lstat into authenticated pathname dispatch.
 * The ordinary Mach-O caller also checks the exported libc entry points. */
static int readonly_stat_command(void)
{
    _Static_assert(sizeof(struct stat) == 144 && sizeof(((struct stat*)0)->st_ino) == 8,
        "x86_64 wide Darwin public stat layout");
    int (*probe)(void*) = (int (*)(void*))dlsym(RTLD_DEFAULT, "__darling_test_readonly_stat");
    struct stat first, again;
    if (!probe) {
        fputs("FAIL private Mach-O stat probe symbol\n", stderr);
        return 1;
    }
    memset(&first, 0x6d, sizeof(first));
    memset(&again, 0x6d, sizeof(again));
    int result = probe(&first);
    if (result || first.st_dev != 301 || !first.st_ino || first.st_nlink != 1 ||
        first.st_uid != 999 || first.st_gid != 888 || first.st_mode != S_IFREG ||
        first.st_size != 42 || first.st_blksize != 4096 || first.st_blocks != 8 ||
        first.st_rdev != 0 || first.st_flags != 0 || first.st_gen != 57 ||
        first.st_birthtimespec.tv_sec != 0 || first.st_birthtimespec.tv_nsec != 0) {
        fprintf(stderr, "FAIL private Mach-O stat metadata (result=%d)\n", result);
        return 1;
    }
    if (probe(&again) || again.st_dev != first.st_dev || again.st_ino != first.st_ino ||
        again.st_uid != first.st_uid || again.st_gid != first.st_gid ||
        again.st_mode != first.st_mode || again.st_size != first.st_size) {
        fputs("FAIL private Mach-O stat repeated identity\n", stderr);
        return 1;
    }
    const mach_vm_size_t page = vm_page_size;
    mach_vm_address_t region = 0;
    if (page < sizeof(first) || mach_vm_allocate(mach_task_self(), &region, 2 * page,
            VM_FLAGS_ANYWHERE) != KERN_SUCCESS) {
        fputs("FAIL private Mach-O stat guard allocation\n", stderr);
        return 1;
    }
    unsigned char* bytes = (unsigned char*)region;
    memset(bytes, 0x6d, 2 * page);
    const char* failure = NULL;
    if (mach_vm_protect(mach_task_self(), region + page, page, FALSE, VM_PROT_NONE) != KERN_SUCCESS)
        failure = "protect guard page";
    else if (probe(bytes + page) != -EFAULT)
        failure = "inaccessible output refusal";
    else if (stat("/private/config", (struct stat*)(bytes + page)) != -1 || errno != EFAULT)
        failure = "public inaccessible output refusal";
    else if (probe(bytes + page - 16) != -EFAULT ||
        memcmp(bytes + page - 16, &first, 16) || bytes[page - 17] != 0x6d)
        failure = "short output prefix";
    if (mach_vm_protect(mach_task_self(), region + page, page, FALSE,
            VM_PROT_READ | VM_PROT_WRITE) != KERN_SUCCESS) {
        if (!failure) failure = "restore guard protection";
    } else if (!failure) {
        for (size_t i = 0; i < sizeof(first) - 16; ++i)
            if (bytes[page + i] != 0x6d) { failure = "unwritten suffix"; break; }
    }
    if (mach_vm_deallocate(mach_task_self(), region, 2 * page) != KERN_SUCCESS && !failure)
        failure = "release guard allocation";
    if (failure) {
        fprintf(stderr, "FAIL private Mach-O stat delivery: %s\n", failure);
        return 1;
    }
    int (*native_probe)(void) = (int (*)(void))dlsym(RTLD_DEFAULT, "__darling_test_native_fstat");
    if (!native_probe || native_probe()) {
        fputs("FAIL native pipe fstat dispatch\n", stderr);
        return 1;
    }
    int (*path_probe)(size_t, void*) = (int (*)(size_t, void*))dlsym(RTLD_DEFAULT, "__darling_test_readonly_path_stat");
    struct stat pathname;
    memset(&pathname, 0x6d, sizeof(pathname));
    if (!path_probe || path_probe((size_t)page, &pathname) ||
        pathname.st_dev != first.st_dev || pathname.st_ino != first.st_ino ||
        pathname.st_uid != first.st_uid || pathname.st_gid != first.st_gid ||
        pathname.st_mode != first.st_mode || pathname.st_size != first.st_size ||
        path_probe((size_t)page, NULL) != -EFAULT) {
        fputs("FAIL authenticated Mach-O pathname stat\n", stderr);
        return 1;
    }
    int (*typed_probe)(size_t) = (int (*)(size_t))dlsym(RTLD_DEFAULT, "__darling_test_typed_path_stat");
    if (!typed_probe || typed_probe((size_t)page)) {
        fputs("FAIL authenticated Mach-O typed pathname stat\n", stderr);
        return 1;
    }
    int (*dispatch_probe)(size_t) = (int (*)(size_t))dlsym(RTLD_DEFAULT, "__darling_test_path_stat_dispatch");
    if (!dispatch_probe || dispatch_probe((size_t)page)) {
        fputs("FAIL authenticated Mach-O stat/lstat dispatch\n", stderr);
        return 1;
    }
    struct stat regular, directory, literal, followed;
    if (stat("/private/config", &regular) || stat("/private", &directory) ||
        lstat("/config-link", &literal) || stat("/config-link", &followed) ||
        regular.st_dev != first.st_dev || regular.st_ino != first.st_ino ||
        regular.st_uid != first.st_uid || regular.st_gid != first.st_gid ||
        regular.st_mode != first.st_mode || regular.st_size != first.st_size ||
        !S_ISDIR(directory.st_mode) || directory.st_dev != regular.st_dev ||
        !S_ISLNK(literal.st_mode) || literal.st_dev != regular.st_dev ||
        literal.st_ino == regular.st_ino || !S_ISREG(followed.st_mode) ||
        followed.st_dev != regular.st_dev || followed.st_ino != regular.st_ino) {
        fputs("FAIL exported Mach-O stat/lstat metadata\n", stderr);
        return 1;
    }
    memcpy(&again, &regular, sizeof(again));
    errno = 0;
    if (stat("/private/missing", &again) != -1 || errno != ENOENT ||
        memcmp(&again, &regular, sizeof(again))) {
        fputs("FAIL exported Mach-O stat missing-path refusal\n", stderr);
        return 1;
    }
    int (*cwd_probe)(size_t) = (int (*)(size_t))dlsym(RTLD_DEFAULT, "__darling_test_cwd_path_stat");
    if (!cwd_probe || cwd_probe((size_t)page)) {
        fputs("FAIL authenticated Mach-O cwd/stat contract\n", stderr);
        return 1;
    }
    if (chdir("/private") || stat("config", &again) ||
        again.st_dev != regular.st_dev || again.st_ino != regular.st_ino ||
        lstat("../config-link", &again) || again.st_ino != literal.st_ino ||
        stat("../config-link", &again) || again.st_ino != regular.st_ino) {
        fputs("FAIL exported Mach-O cwd-relative metadata\n", stderr);
        return 1;
    }
    errno = 0;
    if (chdir("config") != -1 || errno != ENOTDIR) {
        fputs("FAIL exported Mach-O non-directory chdir\n", stderr);
        return 1;
    }
    errno = 0;
    if (chdir("missing") != -1 || errno != ENOENT || stat("config", &again) ||
        again.st_dev != regular.st_dev || again.st_ino != regular.st_ino) {
        fputs("FAIL exported Mach-O failed chdir preserves cwd\n", stderr);
        return 1;
    }
    char native_cwd[256];
    errno = 0;
#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
    if (getcwd(native_cwd, sizeof(native_cwd)) != native_cwd ||
        strcmp(native_cwd, "/private")) {
        fputs("FAIL exported Mach-O nested getcwd\n", stderr);
        return 1;
    }
#else
    /* Directory descriptions remain outside the earlier selected profiles. */
    if (getcwd(native_cwd, sizeof(native_cwd)) != NULL || errno != EOPNOTSUPP) {
        fputs("FAIL exported Mach-O unsupported getcwd refusal\n", stderr);
        return 1;
    }
#endif
    errno = 0;
    int native_file = open("config", O_RDONLY);
#ifdef DARLING_POLICY_PUBLIC_FILE_READ
    if (native_file < 0 || close(native_file)) {
        fputs("FAIL exported Mach-O cwd-relative regular open\n", stderr);
        return 1;
    }
#else
    if (native_file >= 0) close(native_file);
    if (native_file != -1 || errno != EOPNOTSUPP) {
        fputs("FAIL exported Mach-O unsupported open refusal\n", stderr);
        return 1;
    }
#endif
    if (chdir("..") || stat("private/config", &again) ||
        again.st_dev != regular.st_dev || again.st_ino != regular.st_ino || chdir("/")) {
        fputs("FAIL exported Mach-O relative parent chdir\n", stderr);
        return 1;
    }
    puts("MACH_READONLY_STAT device=301 uid=999 gid=888 size=42 generation=57 identity_stable=1 birth_absent=1 guard_fault=1 short_copy=1 legacy_parity=1 alias_survives_close=1 dispatch=1 invalid_fd=1 native_pipe=1 native_alias=1 native_refusals=1 path_stat=1 typed_path_stat=1 path_stat_dispatch=1 cwd_path_stat=1");
    return fflush(stdout) == 0 ? 0 : 1;
}
#endif

#ifdef DARLING_POLICY_STARTUP_PIPE_STREAMS
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>

/* POSIX pipe, dup and fcntl contracts: aliases share status flags and the
 * underlying pipe, while FD_CLOEXEC belongs to the descriptor slot.
 * https://pubs.opengroup.org/onlinepubs/9699919799/functions/dup.html
 * https://pubs.opengroup.org/onlinepubs/9699919799/functions/fcntl.html */
static int startup_stream_command(void)
{
    static const char expected[] = "Darling startup input\n";
    static const char error_marker[] = "MACH_STARTUP_STDERR\n";
    struct stat streams[3], alias_state;
    char input[sizeof(expected)];
    size_t used = 0;
    int alias = -1, cloexec = -1, replacement = -1;
    int output_open = 1, output_flags = -1;
    const char *failure = NULL;

#define STREAM_REQUIRE(condition, label) \
    do { if (!(condition)) { failure = label; goto cleanup; } } while (0)

    for (int descriptor = 0; descriptor < 3; ++descriptor) {
        STREAM_REQUIRE(fstat(descriptor, &streams[descriptor]) == 0 &&
            S_ISFIFO(streams[descriptor].st_mode), "public standard stream metadata");
        int flags = fcntl(descriptor, F_GETFL);
        STREAM_REQUIRE(flags >= 0 && (flags & O_ACCMODE) == (descriptor ? O_WRONLY : O_RDONLY),
            "standard stream access direction");
        STREAM_REQUIRE(fcntl(descriptor, F_GETFD) == 0, "startup slots survive initial exec");
        for (int previous = 0; previous < descriptor; ++previous)
            STREAM_REQUIRE(streams[previous].st_dev != streams[descriptor].st_dev ||
                streams[previous].st_ino != streams[descriptor].st_ino, "three independent startup channels");
    }
    while (used < sizeof(input)) {
        ssize_t count = read(STDIN_FILENO, input + used, sizeof(input) - used);
        if (count < 0 && errno == EINTR) continue;
        STREAM_REQUIRE(count >= 0, "read startup input");
        if (!count) break;
        used += (size_t)count;
    }
    STREAM_REQUIRE(used == sizeof(expected) - 1 && !memcmp(input, expected, used), "exact stdin payload and EOF");
    STREAM_REQUIRE(read(STDIN_FILENO, input, sizeof(input)) == 0, "stdin EOF persists");
    errno = 0;
    STREAM_REQUIRE(read(STDOUT_FILENO, input, 1) == -1 && errno == EBADF, "write endpoint refuses reads");
    errno = 0;
    STREAM_REQUIRE(write(STDIN_FILENO, expected, 1) == -1 && errno == EBADF, "read endpoint refuses writes");

    alias = dup(STDOUT_FILENO);
    STREAM_REQUIRE(alias >= 3 && fcntl(alias, F_GETFD) == 0 && fstat(alias, &alias_state) == 0 &&
        alias_state.st_dev == streams[1].st_dev && alias_state.st_ino == streams[1].st_ino,
        "ordinary alias preserves pipe identity and clears CLOEXEC");
    cloexec = fcntl(alias, F_DUPFD_CLOEXEC, 16);
    STREAM_REQUIRE(cloexec >= 16 && fcntl(cloexec, F_GETFD) == FD_CLOEXEC && fcntl(alias, F_GETFD) == 0,
        "CLOEXEC is per descriptor slot");
    STREAM_REQUIRE(fcntl(cloexec, F_SETFD, 0) == 0 && fcntl(cloexec, F_GETFD) == 0 &&
        fcntl(cloexec, F_SETFD, FD_CLOEXEC) == 0, "explicit slot flag changes");
    STREAM_REQUIRE(dup2(cloexec, cloexec) == cloexec && fcntl(cloexec, F_GETFD) == FD_CLOEXEC,
        "same-slot dup2 preserves flags");
    replacement = dup(STDERR_FILENO);
    STREAM_REQUIRE(replacement >= 3 && fcntl(replacement, F_SETFD, FD_CLOEXEC) == 0 &&
        dup2(alias, replacement) == replacement && fcntl(replacement, F_GETFD) == 0 &&
        fstat(replacement, &alias_state) == 0 && alias_state.st_dev == streams[1].st_dev &&
        alias_state.st_ino == streams[1].st_ino, "dup2 replaces an admitted slot and clears CLOEXEC");
    STREAM_REQUIRE(close(replacement) == 0, "close replaced slot"); replacement = -1;
    STREAM_REQUIRE(close(cloexec) == 0, "close independent CLOEXEC alias"); cloexec = -1;

    output_flags = fcntl(STDOUT_FILENO, F_GETFL);
    STREAM_REQUIRE(output_flags >= 0 && !(output_flags & O_NONBLOCK) &&
        fcntl(alias, F_SETFL, output_flags | O_NONBLOCK) == 0 &&
        (fcntl(STDOUT_FILENO, F_GETFL) & O_NONBLOCK), "aliases share nonblocking status");
    STREAM_REQUIRE(fcntl(STDOUT_FILENO, F_SETFL, output_flags) == 0 &&
        !(fcntl(alias, F_GETFL) & O_NONBLOCK), "shared status restoration");
    errno = 0;
    STREAM_REQUIRE(lseek(alias, 0, SEEK_SET) == -1 && errno == ESPIPE, "pipe is not seekable");
    STREAM_REQUIRE(close(STDOUT_FILENO) == 0, "close original output slot"); output_open = 0;
    STREAM_REQUIRE(fstat(alias, &alias_state) == 0 && alias_state.st_ino == streams[1].st_ino &&
        dup2(alias, STDOUT_FILENO) == STDOUT_FILENO, "owned pipe alias survives original close");
    output_open = 1;
    STREAM_REQUIRE(close(alias) == 0, "close final temporary output alias"); alias = -1;
    STREAM_REQUIRE(close(STDIN_FILENO) == 0, "close input endpoint");
    errno = 0;
    STREAM_REQUIRE(read(STDIN_FILENO, input, 1) == -1 && errno == EBADF, "closed input stays invalid");
    used = 0;
    while (used < sizeof(error_marker) - 1) {
        ssize_t count = write(STDERR_FILENO, error_marker + used, sizeof(error_marker) - 1 - used);
        if (count < 0 && errno == EINTR) continue;
        STREAM_REQUIRE(count > 0, "distinct stderr delivery"); used += (size_t)count;
    }

cleanup:
    if (!output_open && alias >= 0) (void)dup2(alias, STDOUT_FILENO);
    if (output_flags >= 0) (void)fcntl(STDOUT_FILENO, F_SETFL, output_flags);
    if (replacement >= 0) close(replacement);
    if (cloexec >= 0) close(cloexec);
    if (alias >= 0) close(alias);
    if (failure) {
        fprintf(stderr, "FAIL public startup streams: %s (errno=%d)\n", failure, errno);
        return 1;
    }
    puts("MACH_STARTUP_STREAMS stdin_payload=1 stdin_eof=1 metadata=1 direction=1 alias=1 dup2=1 cloexec=1 nonblock=1 close=1 stderr=1");
    return fflush(stdout) == 0 ? 0 : 1;
#undef STREAM_REQUIRE
}
#endif

#ifdef DARLING_POLICY_PUBLIC_FILE_READ
/* Public read/pread/readv contracts: successful reads advance the shared
 * description by the delivered count; positional reads leave it unchanged.
 * The pattern is authored by this fixture, independently of file delivery.
 * https://pubs.opengroup.org/onlinepubs/9699919799/functions/read.html
 * https://pubs.opengroup.org/onlinepubs/9699919799/functions/readv.html */
static int regular_file_command(void)
{
    enum { large_size = 131089, vector_count = 1024, vector_width = 128 };
    const mach_vm_size_t page = vm_page_size;
    mach_vm_address_t region = 0, unmapped = 0;
    int file = -1, alias = -1, cloexec = -1, duplicate = -1, replacement = -1, large = -1;
    unsigned char *heap = NULL, *guard = NULL;
    struct iovec *vectors = NULL;
    struct stat state, alias_state;
    char buffer[64], suffix[8];
    const char *failure = NULL;
    ssize_t first_count = -1, alias_count = -1, positional_count = -1, zero_count = -1;
    ssize_t partial_count = -1, vector_partial = -1, large_count = -1, vector_bytes = -1, tail_count = -1;
    off_t shared_offset = -1, positional_offset = -1, partial_offset = -1, vector_offset = -1;

#define FILE_REQUIRE(condition, label) \
    do { if (!(condition)) { failure = label; goto cleanup; } } while (0)

    FILE_REQUIRE(shared_file_read, "shared named mapping received file bytes");
    file = open("/private/config", O_RDONLY);
    cloexec = open("/config-link", O_RDONLY | O_CLOEXEC);
    FILE_REQUIRE(file >= 0 && cloexec >= 0 && fcntl(file, F_GETFD) == 0 &&
        fcntl(cloexec, F_GETFD) == FD_CLOEXEC, "plain and CLOEXEC open preserve requested slot flags");
    FILE_REQUIRE(fstat(file, &state) == 0 && fstat(cloexec, &alias_state) == 0 &&
        S_ISREG(state.st_mode) && state.st_size == sizeof(file_contents) - 1 &&
        state.st_dev == 301 && state.st_uid == 999 && state.st_gid == 888 &&
        state.st_dev == alias_state.st_dev && state.st_ino == alias_state.st_ino &&
        (fcntl(file, F_GETFL) & O_ACCMODE) == O_RDONLY, "regular descriptor metadata and access");
    errno = 0;
    duplicate = open("/config-link", O_RDONLY | O_NOFOLLOW);
    FILE_REQUIRE(duplicate == -1 && errno == ELOOP, "NOFOLLOW refuses final symlink");
    first_count = read(file, buffer, 6);
    FILE_REQUIRE(first_count == 6 && !memcmp(buffer, file_contents, 6), "first stack-buffer read");
    alias = dup(file);
    FILE_REQUIRE(alias >= 0 && fcntl(alias, F_GETFD) == 0, "ordinary regular-file alias");
    alias_count = read(alias, buffer, 5);
    shared_offset = lseek(file, 0, SEEK_CUR);
    FILE_REQUIRE(alias_count == 5 && !memcmp(buffer, file_contents + 6, 5) &&
        shared_offset == 11 && lseek(alias, 0, SEEK_CUR) == 11, "aliases share exact delivered offset");
    positional_count = pread(alias, buffer, 4, 2);
    positional_offset = lseek(file, 0, SEEK_CUR);
    FILE_REQUIRE(positional_count == 4 && !memcmp(buffer, file_contents + 2, 4) &&
        positional_offset == 11 && lseek(cloexec, 0, SEEK_CUR) == 0,
        "positional read preserves shared and independently opened offsets");
    zero_count = read(file, NULL, 0);
    struct iovec empty_vector = {NULL, 0};
    FILE_REQUIRE(zero_count == 0 && pread(file, NULL, 0, 0) == 0 &&
        readv(file, &empty_vector, 1) == 0 && lseek(file, 0, SEEK_CUR) == 11,
        "zero byte reads preserve offset with a valid vector count");
    errno = 0;
    FILE_REQUIRE(readv(file, NULL, 0) == -1 && errno == EINVAL &&
        lseek(file, 0, SEEK_CUR) == 11, "zero vector count is outside the public readv contract");
    errno = 0;
    FILE_REQUIRE(pread(file, buffer, 1, -1) == -1 && errno == EINVAL &&
        lseek(file, 0, SEEK_CUR) == 11, "negative positional offset refusal");

    FILE_REQUIRE(page >= 4096 && mach_vm_allocate(mach_task_self(), &region, 2 * page,
        VM_FLAGS_ANYWHERE) == KERN_SUCCESS, "allocate anonymous destination and guard");
    guard = (unsigned char*)region;
    memset(guard, 0x6d, 2 * page);
    FILE_REQUIRE(mach_vm_protect(mach_task_self(), region + page, page, FALSE, VM_PROT_NONE) == KERN_SUCCESS,
        "protect destination suffix");
    partial_count = read(file, guard + page - 8, 16);
    partial_offset = lseek(alias, 0, SEEK_CUR);
    FILE_REQUIRE(partial_count == 8 && partial_offset == 19 &&
        !memcmp(guard + page - 8, file_contents + 11, 8) && guard[page - 9] == 0x6d,
        "partial anonymous delivery advances by its writable prefix");
    errno = 0;
    FILE_REQUIRE(read(file, guard + page, 1) == -1 && errno == EFAULT &&
        lseek(file, 0, SEEK_CUR) == 19, "first destination fault leaves offset unchanged");
    FILE_REQUIRE(mach_vm_protect(mach_task_self(), region, page, FALSE, VM_PROT_READ) == KERN_SUCCESS,
        "read-only destination");
    errno = 0;
    FILE_REQUIRE(read(file, guard, 1) == -1 && errno == EFAULT &&
        lseek(file, 0, SEEK_CUR) == 19 && guard[0] == 0x6d, "read-only destination is not overwritten");
    FILE_REQUIRE(mach_vm_protect(mach_task_self(), region, page, FALSE,
        VM_PROT_READ | VM_PROT_WRITE) == KERN_SUCCESS, "restore anonymous destination");
    memset(buffer, 0x6d, sizeof(buffer)); memset(suffix, 0x6d, sizeof(suffix));
    struct iovec partial_vectors[3] = {{buffer, 4}, {guard + page, 4}, {suffix, sizeof(suffix)}};
    vector_partial = readv(file, partial_vectors, 3);
    vector_offset = lseek(alias, 0, SEEK_CUR);
    FILE_REQUIRE(vector_partial == 4 && vector_offset == 23 &&
        !memcmp(buffer, file_contents + 19, 4) && suffix[0] == 0x6d && suffix[7] == 0x6d,
        "vector fault returns one committed prefix and leaves later vectors untouched");
    errno = 0;
    FILE_REQUIRE(readv(file, (const struct iovec*)(guard + page), 1) == -1 && errno == EFAULT &&
        lseek(file, 0, SEEK_CUR) == 23, "vector metadata fault precedes data delivery");
    struct iovec overflow_vectors[2] = {{buffer, (size_t)LONG_MAX}, {buffer, 1}};
    errno = 0;
    FILE_REQUIRE(readv(file, overflow_vectors, 2) == -1 && errno == EINVAL &&
        lseek(file, 0, SEEK_CUR) == 23, "vector total fits ssize_t");
    FILE_REQUIRE(mach_vm_allocate(mach_task_self(), &unmapped, page, VM_FLAGS_ANYWHERE) == KERN_SUCCESS &&
        mach_vm_deallocate(mach_task_self(), unmapped, page) == KERN_SUCCESS, "retire an anonymous destination");
    errno = 0;
    FILE_REQUIRE(read(file, (void*)unmapped, 1) == -1 && errno == EFAULT &&
        lseek(file, 0, SEEK_CUR) == 23, "unmapped destination fault preserves offset");
    FILE_REQUIRE(lseek(file, 0, SEEK_END) == sizeof(file_contents) - 1 &&
        read(file, guard + page, 1) == 0, "EOF does not touch destination memory");
    FILE_REQUIRE(pread(cloexec, buffer, sizeof(buffer), sizeof(file_contents) - 3) == 2 &&
        !memcmp(buffer, file_contents + sizeof(file_contents) - 3, 2) &&
        lseek(cloexec, 0, SEEK_CUR) == 0, "short positional EOF preserves independent cursor");

    duplicate = fcntl(alias, F_DUPFD_CLOEXEC, 16);
    FILE_REQUIRE(duplicate >= 16 && fcntl(duplicate, F_GETFD) == FD_CLOEXEC &&
        fcntl(alias, F_GETFD) == 0 && dup2(duplicate, duplicate) == duplicate &&
        fcntl(duplicate, F_GETFD) == FD_CLOEXEC, "regular alias CLOEXEC and same-slot dup2");
    FILE_REQUIRE(fcntl(duplicate, F_SETFD, 0) == 0 && fcntl(duplicate, F_GETFD) == 0 &&
        fcntl(duplicate, F_SETFD, FD_CLOEXEC) == 0, "regular descriptor slot flags are mutable");
    replacement = fcntl(STDERR_FILENO, F_DUPFD, 3);
    FILE_REQUIRE(replacement >= 3 && dup2(alias, replacement) == replacement &&
        fcntl(replacement, F_GETFD) == 0 && fstat(replacement, &alias_state) == 0 &&
        alias_state.st_dev == state.st_dev && alias_state.st_ino == state.st_ino,
        "regular alias replaces an admitted pipe slot");
    errno = 0;
    FILE_REQUIRE(write(file, buffer, 1) == -1 && errno == EBADF, "read-only description refuses write");
    FILE_REQUIRE(close(file) == 0, "close original regular slot"); file = -1;
    FILE_REQUIRE(lseek(alias, 0, SEEK_SET) == 0 && read(alias, buffer, 1) == 1 &&
        buffer[0] == file_contents[0] && lseek(replacement, 0, SEEK_CUR) == 1,
        "regular aliases survive original close and share seek");

    large = open("/data/read-witness", O_RDONLY);
    heap = malloc(large_size + 2);
    vectors = calloc(vector_count, sizeof(*vectors));
    FILE_REQUIRE(large >= 0 && heap && vectors, "bounded large-file fixture buffers");
    memset(heap, 0x6d, large_size + 2);
    large_count = read(large, heap + 1, large_size);
    FILE_REQUIRE(large_count == large_size && heap[0] == 0x6d && heap[large_size + 1] == 0x6d &&
        lseek(large, 0, SEEK_CUR) == large_size, "multi-chunk scalar delivery and exact count");
    for (size_t index = 0; index < large_size; ++index)
        FILE_REQUIRE(heap[index + 1] == (unsigned char)((index * 17 + 3) % 251), "large scalar bytes");
    FILE_REQUIRE(lseek(large, 0, SEEK_SET) == 0, "rewind large-file cursor");
    memset(heap + 1, 0x6d, large_size);
    for (size_t index = 0; index < vector_count; ++index) {
        vectors[index].iov_base = heap + 1 + index * vector_width;
        vectors[index].iov_len = vector_width;
    }
    errno = 0;
    FILE_REQUIRE(readv(large, vectors, vector_count + 1) == -1 && errno == EINVAL &&
        lseek(large, 0, SEEK_CUR) == 0, "public vector count bound");
    vector_bytes = readv(large, vectors, vector_count);
    FILE_REQUIRE(vector_bytes == vector_count * vector_width &&
        lseek(large, 0, SEEK_CUR) == vector_count * vector_width, "one call accepts all 1024 vectors");
    tail_count = read(large, heap + 1 + vector_bytes, large_size - vector_bytes);
    FILE_REQUIRE(tail_count == 17 && read(large, buffer, sizeof(buffer)) == 0 &&
        lseek(large, 0, SEEK_CUR) == large_size, "vector read preserves exact remaining tail and EOF");
    for (size_t index = 0; index < large_size; ++index)
        FILE_REQUIRE(heap[index + 1] == (unsigned char)((index * 17 + 3) % 251), "large vector and tail bytes");

cleanup:
    {
        const int remaining[] = {file, alias, cloexec, duplicate, replacement, large};
        for (size_t index = 0; index < sizeof(remaining) / sizeof(remaining[0]); ++index)
            if (remaining[index] >= 0 && close(remaining[index]) && !failure)
                failure = "close remaining regular-file aliases";
    }
    free(vectors); free(heap);
    if (region && mach_vm_deallocate(mach_task_self(), region, 2 * page) != KERN_SUCCESS && !failure)
        failure = "release anonymous read destinations";
    if (failure) {
        fprintf(stderr, "FAIL public regular-file reads: %s (errno=%d)\n", failure, errno);
        return 1;
    }
    printf("MACH_REGULAR_FILE_READ bytes=42 first=%ld alias=%ld offset=%lld positional=%ld positional_offset=%lld zero=%ld partial=%ld partial_offset=%lld vector_partial=%ld vector_offset=%lld large=%ld vectors=1024 vector_bytes=%ld tail=%ld eof=1 fault=1 metadata_fault=1 readonly_fault=1 unmapped_fault=1 aliases=1 cloexec=1 shared_mapping=1 writes_refused=1\n",
        (long)first_count, (long)alias_count, (long long)shared_offset, (long)positional_count,
        (long long)positional_offset, (long)zero_count, (long)partial_count, (long long)partial_offset,
        (long)vector_partial, (long long)vector_offset, (long)large_count, (long)vector_bytes, (long)tail_count);
    return fflush(stdout) == 0 ? 0 : 1;
#undef FILE_REQUIRE
}
#endif

#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
static int same_selected_stat(const struct stat *left, const struct stat *right)
{
    return left->st_dev == right->st_dev && left->st_ino == right->st_ino &&
        left->st_mode == right->st_mode && left->st_uid == right->st_uid &&
        left->st_gid == right->st_gid && left->st_nlink == right->st_nlink &&
        left->st_size == right->st_size;
}

static int selected_cwd_is(const char *expected)
{
    char path[MAXPATHLEN];
    return getcwd(path, sizeof(path)) == path && !strcmp(path, expected);
}

static int directory_nonblock_is(int descriptor, int enabled)
{
    const int flags = fcntl(descriptor, F_GETFL);
    return flags >= 0 && (flags & O_ACCMODE) == O_RDONLY &&
        !!(flags & O_NONBLOCK) == enabled;
}

/* Public contracts: Apple's getcwd(3), fchdir(2), fcntl(2), and the POSIX
 * descriptor-relative open/stat interfaces. F_GETPATH always receives a full
 * MAXPATHLEN buffer; short-buffer checks belong to getcwd's size argument.
 * This root guest proves traversal, not a non-root permission-denial case. */
static int directory_command(void)
{
    int root = -1, directory = -1, data = -1, file = -1;
    int alias = -1, duplicate = -1, cloexec = -1, replacement = -1;
    int scratch = -1, close_probe = -1;
    int failure_errno = 0;
    const char *failure = NULL;
    char path[MAXPATHLEN], short_path[16], untouched[16], contents[sizeof(file_contents)];
    struct stat directory_stat, data_stat, regular_stat, result, literal;
    /* These pinned libsyscall stubs export Mach-O ___pthread_{f,}chdir,
     * with the ordinary dlsym names below and cerror_nocancel handling. */
    int (*thread_fchdir)(int) = (int (*)(int))dlsym(RTLD_DEFAULT, "__pthread_fchdir");
    int (*thread_chdir)(const char*) = (int (*)(const char*))dlsym(RTLD_DEFAULT, "__pthread_chdir");

#define DIR_REQUIRE(condition, label) \
    do { if (!(condition)) { failure = label; failure_errno = errno; goto cleanup; } } while (0)

    DIR_REQUIRE(thread_fchdir && thread_chdir && thread_fchdir(-1) == 0,
        "existing exported thread cwd entry points");
    root = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    directory = open("/private", O_RDONLY);
    data = open("/data", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    DIR_REQUIRE(root >= 0 && directory >= 0 && data >= 0,
        "ordinary and O_DIRECTORY directory opens");
    DIR_REQUIRE(fcntl(directory, F_GETFD) == 0 &&
        fcntl(root, F_GETFD) == FD_CLOEXEC && fcntl(data, F_GETFD) == FD_CLOEXEC,
        "directory open close-on-exec flags");
    DIR_REQUIRE(fstat(directory, &directory_stat) == 0 && S_ISDIR(directory_stat.st_mode) &&
        directory_stat.st_dev != 0 && directory_stat.st_ino != 0 &&
        stat("/private", &result) == 0 && same_selected_stat(&directory_stat, &result) &&
        fstat(data, &data_stat) == 0 && S_ISDIR(data_stat.st_mode),
        "directory descriptor and pathname metadata agree");
    memset(path, 0x6d, sizeof(path));
    DIR_REQUIRE(fcntl(directory, F_GETPATH, path) == 0 && !strcmp(path, "/private") &&
        stat(path, &result) == 0 && same_selected_stat(&directory_stat, &result),
        "direct F_GETPATH identifies the same retained directory");
    errno = 0;
    DIR_REQUIRE(fcntl(directory, F_GETPATH, NULL) == -1 && errno == EFAULT,
        "F_GETPATH rejects an invalid destination");

    alias = dup(directory);
    duplicate = fcntl(directory, F_DUPFD, 16);
    cloexec = fcntl(directory, F_DUPFD_CLOEXEC, 32);
    replacement = open("/data", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    DIR_REQUIRE(alias >= 0 && duplicate >= 16 && cloexec >= 32 && replacement >= 0 &&
        fcntl(alias, F_GETFD) == 0 && fcntl(duplicate, F_GETFD) == 0 &&
        fcntl(cloexec, F_GETFD) == FD_CLOEXEC &&
        fcntl(alias, F_SETFD, FD_CLOEXEC) == 0 && fcntl(directory, F_GETFD) == 0 &&
        dup2(alias, alias) == alias && fcntl(alias, F_GETFD) == FD_CLOEXEC &&
        dup2(alias, replacement) == replacement && fcntl(replacement, F_GETFD) == 0 &&
        fstat(replacement, &result) == 0 && same_selected_stat(&directory_stat, &result),
        "directory aliases share identity and preserve per-slot close-on-exec");
    const int status = fcntl(directory, F_GETFL);
    DIR_REQUIRE(status >= 0 && (status & O_ACCMODE) == O_RDONLY &&
        !(status & O_NONBLOCK) && fcntl(alias, F_SETFL, status | O_NONBLOCK) == 0 &&
        directory_nonblock_is(directory, 1) && directory_nonblock_is(duplicate, 1) &&
        directory_nonblock_is(cloexec, 1) &&
        fcntl(replacement, F_SETFL, status & ~O_NONBLOCK) == 0 &&
        directory_nonblock_is(alias, 0),
        "directory aliases share mutable nonblocking status");

    DIR_REQUIRE(fchdir(directory) == 0 && selected_cwd_is("/private"),
        "exported fchdir and nested getcwd");
    memset(short_path, 0x6d, sizeof(short_path));
    memcpy(untouched, short_path, sizeof(untouched));
    errno = 0;
    DIR_REQUIRE(getcwd(short_path, 0) == NULL && errno == EINVAL &&
        !memcmp(short_path, untouched, sizeof(short_path)), "zero-sized getcwd preserves output");
    errno = 0;
    DIR_REQUIRE(getcwd(short_path, strlen("/private")) == NULL && errno == ERANGE &&
        !memcmp(short_path, untouched, sizeof(short_path)), "short getcwd preserves output");
    DIR_REQUIRE(getcwd(short_path, sizeof("/private")) == short_path &&
        !strcmp(short_path, "/private") &&
        !memcmp(short_path + sizeof("/private"), untouched + sizeof("/private"),
            sizeof(short_path) - sizeof("/private")), "exact getcwd size and untouched suffix");

    file = openat(alias, "config", O_RDONLY | O_CLOEXEC);
    DIR_REQUIRE(file >= 0 && stat("/private/config", &regular_stat) == 0 &&
        fstat(file, &result) == 0 && same_selected_stat(&regular_stat, &result) &&
        read(file, contents, sizeof(contents)) == (ssize_t)(sizeof(file_contents) - 1) &&
        !memcmp(contents, file_contents, sizeof(file_contents) - 1),
        "relative openat retains the expected regular file and bytes");
    DIR_REQUIRE(fstatat(alias, "config", &result, 0) == 0 &&
        same_selected_stat(&regular_stat, &result) &&
        fstatat(AT_FDCWD, "config", &result, 0) == 0 &&
        same_selected_stat(&regular_stat, &result) &&
        fstatat(alias, "../private-link/config", &result, 0) == 0 &&
        same_selected_stat(&regular_stat, &result), "relative fstatat and symlink traversal");
    DIR_REQUIRE(lstat("/config-link", &literal) == 0 &&
        fstatat(alias, "../config-link", &result, AT_SYMLINK_NOFOLLOW) == 0 &&
        S_ISLNK(result.st_mode) && same_selected_stat(&literal, &result) &&
        fstatat(alias, "../config-link", &result, 0) == 0 &&
        same_selected_stat(&regular_stat, &result), "fstatat final symlink follow policy");
    scratch = openat(alias, "../private-link/../private", O_RDONLY | O_DIRECTORY | O_NONBLOCK | O_CLOEXEC);
    DIR_REQUIRE(scratch >= 0 && directory_nonblock_is(scratch, 1) &&
        fstat(scratch, &result) == 0 && same_selected_stat(&directory_stat, &result) &&
        fcntl(scratch, F_GETPATH, path) == 0 && !strcmp(path, "/private"),
        "dotdot and symlink traversal report the object path, not the input spelling");
    DIR_REQUIRE(close(scratch) == 0, "close traversed directory"); scratch = -1;
    scratch = openat(alias, "../private-link/config", O_RDONLY | O_NOFOLLOW);
    DIR_REQUIRE(scratch >= 0 && fstat(scratch, &result) == 0 &&
        same_selected_stat(&regular_stat, &result), "NOFOLLOW permits a non-final directory symlink");
    DIR_REQUIRE(close(scratch) == 0, "close traversed regular file"); scratch = -1;
    errno = 0;
    DIR_REQUIRE((scratch = openat(alias, "../private-link", O_RDONLY | O_NOFOLLOW)) == -1 &&
        errno == ELOOP, "NOFOLLOW refuses the final directory symlink");
    errno = 0;
    DIR_REQUIRE((scratch = openat(alias, "config", O_RDONLY | O_DIRECTORY)) == -1 &&
        errno == ENOTDIR, "O_DIRECTORY refuses a regular file");
    errno = 0;
    DIR_REQUIRE((scratch = openat(alias, "config/child", O_RDONLY)) == -1 && errno == ENOTDIR,
        "relative traversal refuses a non-directory component");
    errno = 0;
    DIR_REQUIRE((scratch = openat(alias, "missing", O_RDONLY)) == -1 && errno == ENOENT,
        "relative traversal reports a missing component");
    errno = 0;
    DIR_REQUIRE((scratch = openat(alias, "", O_RDONLY)) == -1 && errno == ENOENT,
        "relative openat refuses an empty name");
    errno = 0;
    DIR_REQUIRE(fstatat(alias, "", &result, 0) == -1 && errno == ENOENT,
        "relative fstatat refuses an empty name");

    close_probe = fcntl(alias, F_DUPFD_CLOEXEC, 64);
    DIR_REQUIRE(close_probe >= 64, "create a real descriptor for closed-slot controls");
    const int closed = close_probe;
    DIR_REQUIRE(close(close_probe) == 0, "retire the closed-slot control"); close_probe = -1;
    const int invalid_anchors[] = {-1, closed};
    for (size_t index = 0; index < sizeof(invalid_anchors) / sizeof(invalid_anchors[0]); ++index) {
        errno = 0;
        DIR_REQUIRE((scratch = openat(invalid_anchors[index], "config", O_RDONLY)) == -1 &&
            errno == EBADF, "relative openat refuses invalid and closed directory slots");
        errno = 0;
        DIR_REQUIRE(fstatat(invalid_anchors[index], "config", &result, 0) == -1 && errno == EBADF,
            "relative fstatat refuses invalid and closed directory slots");
        errno = 0;
        DIR_REQUIRE(fchdir(invalid_anchors[index]) == -1 && errno == EBADF && selected_cwd_is("/private"),
            "invalid and closed fchdir preserve cwd");
    }
    const int nondirectories[] = {file, STDOUT_FILENO};
    for (size_t index = 0; index < sizeof(nondirectories) / sizeof(nondirectories[0]); ++index) {
        errno = 0;
        DIR_REQUIRE((scratch = openat(nondirectories[index], "config", O_RDONLY)) == -1 &&
            errno == ENOTDIR, "relative openat refuses regular-file and pipe anchors");
        errno = 0;
        DIR_REQUIRE(fstatat(nondirectories[index], "config", &result, 0) == -1 && errno == ENOTDIR,
            "relative fstatat refuses regular-file and pipe anchors");
        errno = 0;
        DIR_REQUIRE(fchdir(nondirectories[index]) == -1 && errno == ENOTDIR && selected_cwd_is("/private"),
            "regular-file and pipe fchdir preserve cwd");
    }
    const int ignored_anchors[] = {-1, closed, file, STDOUT_FILENO};
    for (size_t index = 0; index < sizeof(ignored_anchors) / sizeof(ignored_anchors[0]); ++index) {
        scratch = openat(ignored_anchors[index], "/private/config", O_RDONLY | O_CLOEXEC);
        DIR_REQUIRE(scratch >= 0 && fstat(scratch, &result) == 0 &&
            same_selected_stat(&regular_stat, &result) &&
            fstatat(ignored_anchors[index], "/private/config", &result, 0) == 0 &&
            same_selected_stat(&regular_stat, &result), "absolute at-paths ignore the directory descriptor");
        DIR_REQUIRE(close(scratch) == 0, "close absolute openat result"); scratch = -1;
    }
    DIR_REQUIRE(selected_cwd_is("/private"), "at-path operations preserve process cwd");

    DIR_REQUIRE(close(directory) == 0, "close original directory slot"); directory = -1;
    DIR_REQUIRE(close(duplicate) == 0, "close F_DUPFD directory slot"); duplicate = -1;
    DIR_REQUIRE(close(cloexec) == 0, "close F_DUPFD_CLOEXEC directory slot"); cloexec = -1;
    DIR_REQUIRE(fstat(alias, &result) == 0 && same_selected_stat(&directory_stat, &result) &&
        fcntl(alias, F_GETPATH, path) == 0 && !strcmp(path, "/private") && fchdir(alias) == 0,
        "remaining directory alias survives original and sibling closes");
    DIR_REQUIRE(thread_fchdir(alias) == 0 && fchdir(data) == 0 && selected_cwd_is("/private") &&
        fstatat(AT_FDCWD, "config", &result, 0) == 0 && same_selected_stat(&regular_stat, &result),
        "thread directory override survives a process cwd change");
    errno = 0;
    DIR_REQUIRE(thread_fchdir(file) == -1 && errno == ENOTDIR && selected_cwd_is("/private"),
        "non-directory thread fchdir preserves override");
    errno = 0;
    DIR_REQUIRE(thread_fchdir(closed) == -1 && errno == EBADF && selected_cwd_is("/private"),
        "closed thread fchdir preserves override");
    errno = 0;
    DIR_REQUIRE(thread_chdir("config") == -1 && errno == ENOTDIR && selected_cwd_is("/private"),
        "failed relative thread chdir preserves override");
    DIR_REQUIRE(thread_chdir("..") == 0 && selected_cwd_is("/") &&
        fstatat(AT_FDCWD, "private/config", &result, 0) == 0 && same_selected_stat(&regular_stat, &result) &&
        thread_fchdir(alias) == 0 && selected_cwd_is("/private"),
        "relative thread chdir and descriptor-based restoration");
    DIR_REQUIRE(close(alias) == 0, "close final dup directory slot"); alias = -1;
    DIR_REQUIRE(close(replacement) == 0, "close final dup2 directory slot"); replacement = -1;
    DIR_REQUIRE(selected_cwd_is("/private") && stat("config", &result) == 0 &&
        same_selected_stat(&regular_stat, &result), "thread cwd retains the directory after all its slots close");
    DIR_REQUIRE(thread_fchdir(-1) == 0 && selected_cwd_is("/data") &&
        stat(".", &result) == 0 && same_selected_stat(&data_stat, &result),
        "clearing thread cwd restores the independently changed process cwd");

cleanup:
    if (thread_fchdir && thread_fchdir(-1) && !failure) {
        failure = "clear thread cwd during cleanup"; failure_errno = errno;
    }
    if ((chdir("/") || !selected_cwd_is("/")) && !failure) {
        failure = "restore process cwd during cleanup"; failure_errno = errno;
    }
    {
        const int remaining[] = {root, directory, data, file, alias, duplicate, cloexec,
            replacement, scratch, close_probe};
        for (size_t index = 0; index < sizeof(remaining) / sizeof(remaining[0]); ++index)
            if (remaining[index] >= 0 && close(remaining[index]) && !failure) {
                failure = "close remaining directory-profile slots"; failure_errno = errno;
            }
    }
    if (failure) {
        fprintf(stderr, "FAIL public directory descriptions: %s (errno=%d)\n", failure, failure_errno);
        return 1;
    }
    puts("MACH_DIRECTORY_DESCRIPTIONS open=1 metadata=1 getpath=1 getcwd=1 short=1 openat=1 fstatat=1 fchdir=1 thread_cwd=1 aliases=1 cloexec=1 nonblock=1 absolute=1 nofollow=1 traversal=1 refusals=1 cleanup=1");
    return fflush(stdout) == 0 ? 0 : 1;
#undef DIR_REQUIRE
}
#endif

int main(int argc, char **argv)
{
    int memory = 0;
#ifdef DARLING_POLICY_MACH_VM
    memory = argc == 2 && strcmp(argv[1], "caller-memory") == 0;
#endif
#ifdef DARLING_POLICY_STARTUP_PIPE_STREAMS
    int streams = argc == 2 && strcmp(argv[1], "caller-streams") == 0;
#ifdef DARLING_POLICY_PUBLIC_FILE_READ
    int files = argc == 2 && strcmp(argv[1], "caller-files") == 0;
#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
    const int directories = argc == 2 && strcmp(argv[1], "caller-directories") == 0;
    files = files || directories;
#endif
    streams = streams || files;
#endif
    memory = memory || streams;
#endif
    const char *tag = memory ? "caller" : (argc == 2 ? argv[1] : "");
    if (argc != 2 || (strcmp(tag, "caller") != 0 &&
            strcmp(tag, "allowed") != 0 && strcmp(tag, "denied") != 0)) {
        fputs("FAIL: invalid policy command arguments\n", stderr);
        return 2;
    }
    printf("POLICY_COMMAND tag=%s ruid=%lu euid=%lu rgid=%lu egid=%lu\n",
        tag, (unsigned long)getuid(), (unsigned long)geteuid(),
        (unsigned long)getgid(), (unsigned long)getegid());
    if (fflush(stdout) != 0)
        return 1;
#ifdef DARLING_POLICY_MACH_VM
    if (memory) {
        int result = shared_memory_command();
#ifdef DARLING_POLICY_READONLY_STAT
        if (!result) result = readonly_stat_command();
#endif
#ifdef DARLING_POLICY_STARTUP_PIPE_STREAMS
        if (!result && streams) result = startup_stream_command();
#endif
#ifdef DARLING_POLICY_PUBLIC_FILE_READ
        if (!result && files) result = regular_file_command();
#endif
#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
        if (!result && directories) result = directory_command();
#endif
        return result;
    }
#endif
    return 0;
}
