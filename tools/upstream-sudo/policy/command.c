/* A disposable policy-test command. The opt-in path-query profile changes
 * guest credentials for permission checks and restores them before returning. */
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

#ifdef DARLING_POLICY_DISK_IMAGE_PARSER
#if defined(_DARWIN_C_SOURCE) || defined(_DARWIN_UNLIMITED_GETGROUPS)
#error "Path queries require installed process groups, not directory membership"
#endif
#if !defined(DARLING_POLICY_PUBLIC_PATH_QUERIES) || defined(DARLING_POLICY_SELECTED_FORK) || \
    defined(DARLING_POLICY_ORDINARY_REPLACEMENT) || defined(DARLING_POLICY_REPLACEMENT_TARGET)
#error "Selected disk parser requires the separately bound initial path-query profile"
#endif
/* Linked only by the opt-in qualification caller, never the production sudo. */
extern int darling_selected_disk_parser(void);
#endif

#if (defined(DARLING_POLICY_ORDINARY_REPLACEMENT) || defined(DARLING_POLICY_REPLACEMENT_TARGET)) && !defined(DARLING_POLICY_SELECTED_CHILD_EXEC)
#include <libproc.h>
#include <sys/proc_info.h>
#include <sys/sysctl.h>
#endif

#if defined(DARLING_POLICY_PUBLIC_DIRECTORY) && \
    (!defined(DARLING_POLICY_PUBLIC_FILE_READ) || \
     !defined(DARLING_POLICY_STARTUP_PIPE_STREAMS) || \
     !defined(DARLING_POLICY_READONLY_STAT) || !defined(DARLING_POLICY_MACH_VM))
#error "Directory acceptance requires the composed file, stream, stat and Mach VM profiles"
#endif

#if defined(DARLING_POLICY_PUBLIC_ENUMERATION) && !defined(DARLING_POLICY_PUBLIC_DIRECTORY)
#error "Enumeration acceptance requires the selected directory profile"
#endif

#if defined(DARLING_POLICY_PAM_STAT_FIXTURE) && \
    (!defined(DARLING_POLICY_PUBLIC_ENUMERATION) || defined(DARLING_POLICY_PUBLIC_PATH_QUERIES) || \
     defined(DARLING_POLICY_ORDINARY_REPLACEMENT) || defined(DARLING_POLICY_REPLACEMENT_TARGET))
#error "PAM metadata acceptance requires the isolated read-only initial caller"
#endif

#if defined(DARLING_POLICY_PUBLIC_PATH_QUERIES) && !defined(DARLING_POLICY_PUBLIC_ENUMERATION)
#error "Path-query acceptance requires the selected enumeration profile"
#endif

#if defined(DARLING_POLICY_ORDINARY_REPLACEMENT) && !defined(DARLING_POLICY_PUBLIC_PATH_QUERIES)
#error "Ordinary replacement acceptance requires the composed path-query build"
#endif

#if defined(DARLING_POLICY_REPLACEMENT_CLOSED_STDERR) && \
    !defined(DARLING_POLICY_ORDINARY_REPLACEMENT) && !defined(DARLING_POLICY_REPLACEMENT_TARGET)
#error "Closed-stderr acceptance requires the ordinary caller or replacement target"
#endif

#if defined(DARLING_POLICY_RETURNING_EXEC) && \
    (!defined(DARLING_POLICY_ORDINARY_REPLACEMENT) || defined(DARLING_POLICY_REPLACEMENT_TARGET) || \
     defined(DARLING_POLICY_REPLACEMENT_CLOSED_STDERR))
#error "Returning-exec acceptance requires the ordinary caller with all standard streams open"
#endif

#if defined(DARLING_POLICY_ORDINARY_REPLACEMENT) || defined(DARLING_POLICY_REPLACEMENT_TARGET) || \
    defined(DARLING_POLICY_SELECTED_CHILD_EXEC)
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <sys/stat.h>
#endif

#ifdef DARLING_POLICY_PUBLIC_PATH_QUERIES
#include <grp.h>
#endif

#ifdef DARLING_POLICY_SELECTED_FORK
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/wait.h>
#endif

#ifdef DARLING_POLICY_PUBLIC_ENUMERATION
#include <dirent.h>
#include <stdint.h>
#include <sys/mman.h>
#include <sys/mount.h>
#endif

#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
#include <stdint.h>
#include <sys/attr.h>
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
#if defined(DARLING_POLICY_DISK_GENERATION_B)
#ifndef DARLING_POLICY_DISK_IMAGE_PARSER
#error "Only the selected disk caller can request generation B"
#endif
enum { config_uid = 1000, config_gid = 889 };
#else
enum { config_uid = 999, config_gid = 888 };
#endif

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
        first.st_uid != config_uid || first.st_gid != config_gid || first.st_mode != S_IFREG ||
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
    printf("MACH_READONLY_STAT device=301 uid=%d gid=%d size=42 generation=57 identity_stable=1 birth_absent=1 guard_fault=1 short_copy=1 legacy_parity=1 alias_survives_close=1 dispatch=1 invalid_fd=1 native_pipe=1 native_alias=1 native_refusals=1 path_stat=1 typed_path_stat=1 path_stat_dispatch=1 cwd_path_stat=1\n", config_uid, config_gid);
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
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    /* The later fork/exec case needs the original input pipe at EOF.
     * Keep an alias across the closed-slot test so open cannot reuse fd 0. */
    alias = dup(STDIN_FILENO);
    STREAM_REQUIRE(alias >= 3, "retain startup input for child exec");
#endif
    STREAM_REQUIRE(close(STDIN_FILENO) == 0, "close input endpoint");
    errno = 0;
    STREAM_REQUIRE(read(STDIN_FILENO, input, 1) == -1 && errno == EBADF, "closed input stays invalid");
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    STREAM_REQUIRE(dup2(alias, STDIN_FILENO) == STDIN_FILENO &&
        fstat(STDIN_FILENO, &alias_state) == 0 && S_ISFIFO(alias_state.st_mode) &&
        alias_state.st_dev == streams[0].st_dev && alias_state.st_ino == streams[0].st_ino &&
        fcntl(STDIN_FILENO, F_GETFD) == 0 && read(STDIN_FILENO, input, 1) == 0,
        "restore the original input pipe at EOF");
    STREAM_REQUIRE(close(alias) == 0, "close temporary input alias"); alias = -1;
#endif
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
    int snapshot = -1;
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
        state.st_dev == 301 && state.st_uid == config_uid && state.st_gid == config_gid &&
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
    // Match the disk-image FileReader's descriptor retention and bounded
    // positional-read contract on the selected, read-only authority object.
    snapshot = fcntl(large, F_DUPFD_CLOEXEC, 0);
    FILE_REQUIRE(snapshot >= 0 && fcntl(snapshot, F_GETFD) == FD_CLOEXEC &&
        fstat(snapshot, &state) == 0 && fstat(large, &alias_state) == 0 &&
        S_ISREG(state.st_mode) && state.st_size == large_size &&
        state.st_dev == alias_state.st_dev && state.st_ino == alias_state.st_ino &&
        (fcntl(snapshot, F_GETFL) & O_ACCMODE) == O_RDONLY,
        "snapshot descriptor retains selected object and read-only access");
    FILE_REQUIRE(lseek(large, 7, SEEK_SET) == 7, "set selected snapshot cursor sentinel");
    memset(heap, 0x6d, large_size + 2);
    for (size_t offset = 0; offset < large_size;) {
        size_t request = large_size - offset;
        ssize_t delivered = pread(snapshot, heap + 1 + offset, request, (off_t)offset);
        FILE_REQUIRE(delivered > 0 && (size_t)delivered <= request,
            "bounded selected snapshot positional progress");
        offset += (size_t)delivered;
    }
    FILE_REQUIRE(heap[0] == 0x6d && heap[large_size + 1] == 0x6d &&
        lseek(snapshot, 0, SEEK_CUR) == 7 && lseek(large, 0, SEEK_CUR) == 7 &&
        pread(snapshot, buffer, 1, large_size) == 0,
        "complete selected snapshot preserves bounds and shared cursor");
    for (size_t index = 0; index < large_size; ++index)
        FILE_REQUIRE(heap[index + 1] == (unsigned char)((index * 17 + 3) % 251),
            "selected snapshot exact positional bytes");
    errno = 0;
    FILE_REQUIRE(write(snapshot, buffer, 1) == -1 && errno == EBADF,
        "snapshot alias cannot write");
    FILE_REQUIRE(close(snapshot) == 0, "retire retained snapshot descriptor"); snapshot = -1;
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
        const int remaining[] = {file, alias, cloexec, duplicate, replacement, large, snapshot};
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
    printf("MACH_REGULAR_FILE_READ bytes=42 first=%ld alias=%ld offset=%lld positional=%ld positional_offset=%lld zero=%ld partial=%ld partial_offset=%lld vector_partial=%ld vector_offset=%lld large=%ld vectors=1024 vector_bytes=%ld tail=%ld eof=1 fault=1 metadata_fault=1 readonly_fault=1 unmapped_fault=1 aliases=1 cloexec=1 shared_mapping=1 writes_refused=1 snapshot_pread=1\n",
        (long)first_count, (long)alias_count, (long long)shared_offset, (long)positional_count,
        (long long)positional_offset, (long)zero_count, (long)partial_count, (long long)partial_offset,
        (long)vector_partial, (long long)vector_offset, (long)large_count, (long)vector_bytes, (long)tail_count);
    return fflush(stdout) == 0 ? 0 : 1;
#undef FILE_REQUIRE
}
#endif

#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
/* Always attempt the reset, including when unwinding an earlier failure. */
static int reset_absent_thread_cwd(int (*thread_fchdir)(int))
{
    errno = 0;
    return thread_fchdir(-1) == -1 && errno == EBADF;
}

static int same_selected_stat(const struct stat *left, const struct stat *right)
{
    return left->st_dev == right->st_dev && left->st_ino == right->st_ino &&
        left->st_mode == right->st_mode && left->st_uid == right->st_uid &&
        left->st_gid == right->st_gid && left->st_nlink == right->st_nlink &&
        left->st_size == right->st_size;
}

#ifdef DARLING_POLICY_PAM_STAT_FIXTURE
#include "legacy-stat.h"

struct pam_stat_expectation {
    const char *path;
    uid_t uid;
    gid_t gid;
    mode_t mode;
};

#include "pam-stat-inventory.inc"

static int pam_stat_command(void)
{
    const size_t count = sizeof(pam_stat_expectations) / sizeof(pam_stat_expectations[0]);
    for (size_t index = 0; index < count; ++index) {
        const struct pam_stat_expectation *wanted = &pam_stat_expectations[index];
        struct stat named, held;
        int flags = O_RDONLY | O_CLOEXEC | O_NOFOLLOW;
        if (S_ISDIR(wanted->mode))
            flags |= O_DIRECTORY;
        int fd = open(wanted->path, flags);
        if (fd < 0) {
            fprintf(stderr, "PAM stat fixture could not open row %zu\n", index + 1);
            return 1;
        }
        int matched = !stat(wanted->path, &named) && !fstat(fd, &held) && named.st_ino != 0 &&
            named.st_uid == wanted->uid && named.st_gid == wanted->gid && named.st_mode == wanted->mode &&
            same_selected_stat(&named, &held) &&
            legacy_stat_matches(wanted->path, fd, named.st_dev, wanted->uid, wanted->gid,
                                wanted->mode, named.st_nlink, named.st_size);
        if (close(fd) || !matched) {
            fprintf(stderr, "PAM stat fixture metadata differed at row %zu\n", index + 1);
            return 1;
        }
    }
    printf("MACH_PAM_STAT_INVENTORY rows=%zu\n", count);
    return 0;
}
#endif

/* Darwin sys/attr.h packs fixed attributes in bit order on four-byte
 * boundaries. The 64-bit file ID follows five 32-bit words, then the
 * file group contributes its 32-bit link count. */
static int selected_attributes_match(const char *path, int fd, const struct stat *state)
{
    struct attrlist request = { .bitmapcount = ATTR_BIT_MAP_COUNT,
        .commonattr = ATTR_CMN_DEVID | ATTR_CMN_OWNERID | ATTR_CMN_GRPID |
            ATTR_CMN_ACCESSMASK | ATTR_CMN_FILEID,
        .fileattr = ATTR_FILE_LINKCOUNT };
    uint32_t by_path[8] = {0}, by_fd[8] = {0};
    if (getattrlist(path, &request, by_path, sizeof(by_path), 0) ||
            fgetattrlist(fd, &request, by_fd, sizeof(by_fd), 0))
        return 0;
    uint64_t file_id;
    memcpy(&file_id, &by_path[5], sizeof(file_id));
    if (by_path[0] != sizeof(by_path) || memcmp(by_path, by_fd, sizeof(by_path)) ||
            by_path[1] != (uint32_t)state->st_dev || by_path[2] != state->st_uid ||
            by_path[3] != state->st_gid || (by_path[4] & 07777) != (state->st_mode & 07777) ||
            file_id != state->st_ino || by_path[7] != state->st_nlink) {
        errno = EIO;
        return 0;
    }
    return 1;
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

    DIR_REQUIRE(thread_fchdir && thread_chdir && reset_absent_thread_cwd(thread_fchdir),
        "reset without a thread cwd reports EBADF");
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
    DIR_REQUIRE(selected_attributes_match("/private/config", file, &regular_stat),
        "regular file ownership and identity across stat and attribute calls");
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
    if (thread_fchdir && !reset_absent_thread_cwd(thread_fchdir) && !failure) {
        failure = "thread cwd remains absent during cleanup"; failure_errno = errno;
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

#ifdef DARLING_POLICY_PUBLIC_ENUMERATION
enum { enumeration_members = 102, enumeration_files = 96, enumeration_batch = 8192 };
static const char enumeration_root[] = "/data/enumeration";

struct enumeration_entry {
    uint64_t inode;
    unsigned short length, record_length;
    unsigned char type;
    char name[256];
};
struct enumeration_identity { uint64_t inode; unsigned char type; };
struct enumeration_positions {
    long early, late;
    struct enumeration_entry first, early_next, late_next;
};
union enumeration_base { long legacy; off_t wide; unsigned char bytes[8]; };
static int (*enumeration_legacy)(int, char*, unsigned int, long*);
static ssize_t (*enumeration_wide)(int, void*, size_t, off_t*);

_Static_assert(sizeof(long) == 8 && sizeof(off_t) == 8,
    "Initial enumeration acceptance uses the declared x86_64 base-cookie layouts");

#define ENUM_REQUIRE(condition, label) \
    do { if (!(condition)) { failure = label; saved_errno = errno; goto cleanup; } } while (0)

static ssize_t enumeration_read(int descriptor, int wide, void *buffer, size_t capacity, void *base)
{
    return wide ? enumeration_wide(descriptor, buffer, capacity, (off_t*)base) :
        enumeration_legacy(descriptor, (char*)buffer, (unsigned int)capacity, (long*)base);
}

static off_t enumeration_base_value(const union enumeration_base *base)
{
    off_t value;
    memcpy(&value, base->bytes, sizeof(value));
    return value;
}

static int enumeration_index(const char *name)
{
    if (strlen(name) == 255 && !memcmp(name, "item-", 5) && name[8] == '-') {
        unsigned index = 0;
        for (unsigned at = 5; at < 8; ++at) {
            if (name[at] < '0' || name[at] > '9') return -1;
            index = index * 10 + (unsigned)(name[at] - '0');
        }
        for (unsigned at = 9; at < 255; ++at)
            if (name[at] != 'x') return -1;
        return index < enumeration_files ? (int)index : -1;
    }
    const char *others[] = {".", "..", "empty", "nested", "nested-link", "leaf-link"};
    for (unsigned index = 0; index < sizeof(others) / sizeof(others[0]); ++index)
        if (!strcmp(name, others[index])) return enumeration_files + (int)index;
    return -1;
}

static int enumeration_accept(int descriptor, const struct enumeration_entry *entry,
    struct enumeration_identity *identities, unsigned char *seen)
{
    const int index = enumeration_index(entry->name);
    if (index < 0 || !entry->inode || !entry->length || entry->length > 255 ||
        strlen(entry->name) != entry->length || (seen && seen[index])) return 0;
    const unsigned char type = index < enumeration_files ? DT_REG : index < enumeration_files + 4 ? DT_DIR : DT_LNK;
    if (entry->type != type) return 0;
    if (!identities[index].inode) {
        struct stat state;
        if (fstatat(descriptor, entry->name, &state, AT_SYMLINK_NOFOLLOW) ||
            (uint64_t)state.st_ino != entry->inode ||
            (type == DT_REG && !S_ISREG(state.st_mode)) ||
            (type == DT_DIR && !S_ISDIR(state.st_mode)) ||
            (type == DT_LNK && !S_ISLNK(state.st_mode))) return 0;
        identities[index].inode = entry->inode;
        identities[index].type = type;
    }
    if (identities[index].inode != entry->inode || identities[index].type != type) return 0;
    if (seen) seen[index] = 1;
    return 1;
}

static int enumeration_from_libc(const struct dirent *source, struct enumeration_entry *entry)
{
    const size_t length = strnlen(source->d_name, sizeof(entry->name));
    if (!length || length >= sizeof(entry->name) || source->d_namlen != length) return 0;
    memset(entry, 0, sizeof(*entry));
    entry->inode = source->d_ino; entry->type = source->d_type;
    entry->length = (unsigned short)length; entry->record_length = source->d_reclen;
    memcpy(entry->name, source->d_name, length + 1);
    return 1;
}

static int enumeration_same(const struct enumeration_entry *left, const struct enumeration_entry *right)
{
    return left->inode == right->inode && left->type == right->type &&
        left->length == right->length && !strcmp(left->name, right->name);
}

static int enumeration_decode(const unsigned char *bytes, size_t available, int wide,
    struct enumeration_entry *entry)
{
    const size_t name_offset = wide ? 21 : 8, alignment = wide ? 8 : 4;
    if (available <= name_offset) return 0;
    memset(entry, 0, sizeof(*entry));
    memcpy(&entry->record_length, bytes + (wide ? 16 : 4), 2);
    if (wide) {
        memcpy(&entry->inode, bytes, 8); memcpy(&entry->length, bytes + 18, 2);
        entry->type = bytes[20];
    } else {
        uint32_t inode;
        memcpy(&inode, bytes, 4); entry->inode = inode;
        entry->length = bytes[7]; entry->type = bytes[6];
    }
    if (!entry->record_length || entry->record_length % alignment || entry->record_length > available ||
        !entry->length || entry->length > 255 || name_offset + entry->length + 1 > entry->record_length ||
        bytes[name_offset + entry->length] || memchr(bytes + name_offset, 0, entry->length) ||
        memchr(bytes + name_offset, '/', entry->length)) return 0;
    memcpy(entry->name, bytes + name_offset, entry->length + 1);
    return 1;
}

static int enumeration_batch_members(int descriptor, int wide, const unsigned char *bytes, size_t count,
    struct enumeration_identity *identities, unsigned char *seen, unsigned *members)
{
    size_t offset = 0;
    while (offset < count) {
        struct enumeration_entry entry;
        if (!enumeration_decode(bytes + offset, count - offset, wide, &entry) ||
            !enumeration_accept(descriptor, &entry, identities, seen)) return 0;
        offset += entry.record_length; ++*members;
    }
    return offset == count;
}

static int enumeration_same_batch(const unsigned char *left, size_t left_size,
    const unsigned char *right, size_t right_size, int wide)
{
    size_t a = 0, b = 0;
    while (a < left_size && b < right_size) {
        struct enumeration_entry first, second;
        if (!enumeration_decode(left + a, left_size - a, wide, &first) ||
            !enumeration_decode(right + b, right_size - b, wide, &second) ||
            !enumeration_same(&first, &second)) return 0;
        a += first.record_length; b += second.record_length;
    }
    return a == left_size && b == right_size;
}

static const char *enumeration_libc_scan(DIR *stream, struct enumeration_identity *identities,
    struct enumeration_positions *positions, unsigned *actual)
{
    unsigned char seen[enumeration_members] = {0};
    for (unsigned count = 0; count <= enumeration_members; ++count) {
        if (positions && (count == 7 || count == 70)) {
            const long token = telldir(stream);
            if (token == -1) return "save libc directory position";
            if (count == 7) positions->early = token; else positions->late = token;
        }
        errno = 0;
        const struct dirent *next = readdir(stream);
        if (!next) {
            if (errno || count != enumeration_members) return "libc enumeration count and ordinary EOF";
            for (unsigned index = 0; index < enumeration_members; ++index)
                if (!seen[index]) return "libc enumeration omitted an authored member";
            errno = 0;
            if (readdir(stream) || errno) return "libc repeated EOF preserves errno";
            *actual = count;
            return NULL;
        }
        struct enumeration_entry entry;
        if (!enumeration_from_libc(next, &entry) ||
            !enumeration_accept(dirfd(stream), &entry, identities, seen))
            return "libc names, types and selected stat identities";
        if (positions) {
            if (!count) positions->first = entry;
            if (count == 7) positions->early_next = entry;
            if (count == 70) positions->late_next = entry;
        }
    }
    return "libc enumeration exceeds its authored membership";
}

static int enumeration_next_is(DIR *stream, const struct enumeration_entry *expected)
{
    const struct dirent *next = readdir(stream);
    struct enumeration_entry actual;
    return next && enumeration_from_libc(next, &actual) && enumeration_same(expected, &actual);
}

static const char *enumeration_small_directory(const char *path, int nested)
{
    DIR *stream = opendir(path);
    if (!stream) return "open nested or empty directory through libc";
    unsigned seen = 0, count = 0;
    const char *failure = NULL;
    int saved_errno = 0;
    for (; count < 4; ++count) {
        errno = 0;
        const struct dirent *entry = readdir(stream);
        if (!entry) { ENUM_REQUIRE(errno == 0, "nested or empty directory EOF"); break; }
        const unsigned bit = !strcmp(entry->d_name, ".") ? 1 : !strcmp(entry->d_name, "..") ? 2 :
            nested && !strcmp(entry->d_name, "leaf") ? 4 : 0;
        struct stat state;
        ENUM_REQUIRE(bit && !(seen & bit) && !fstatat(dirfd(stream), entry->d_name, &state, AT_SYMLINK_NOFOLLOW) &&
            entry->d_ino == state.st_ino && entry->d_type == (bit == 4 ? DT_REG : DT_DIR),
            "nested and empty directory membership and identity");
        seen |= bit;
    }
    ENUM_REQUIRE(count == (nested ? 3 : 2) && seen == (nested ? 7 : 3),
        "nested and empty directory exact membership");
cleanup:
    if (closedir(stream) && !failure) { failure = "close nested or empty stream"; saved_errno = errno; }
    if (failure) errno = saved_errno;
    return failure;
}

static const char *enumeration_hardlinks(void)
{
    DIR *stream = opendir("/bin");
    if (!stream) return "open authored hardlink directory";
    uint64_t identity[3] = {0};
    const char *failure = NULL;
    int saved_errno = 0, ended = 0;
    for (unsigned count = 0; count < 4096; ++count) {
        errno = 0;
        const struct dirent *entry = readdir(stream);
        if (!entry) { ENUM_REQUIRE(errno == 0, "hardlink directory EOF"); ended = 1; break; }
        const int index = !strcmp(entry->d_name, "task") ? 0 : !strcmp(entry->d_name, "task-alias") ? 1 :
            !strcmp(entry->d_name, "task-independent") ? 2 : -1;
        if (index >= 0) {
            struct stat state;
            ENUM_REQUIRE(!identity[index] && entry->d_type == DT_REG &&
                !fstatat(dirfd(stream), entry->d_name, &state, 0) && entry->d_ino == state.st_ino &&
                state.st_nlink == (index == 2 ? 1 : 2), "hardlink enumeration agrees with selected stat");
            identity[index] = entry->d_ino;
        }
    }
    ENUM_REQUIRE(ended && identity[0] && identity[0] == identity[1] && identity[2] && identity[0] != identity[2],
        "hardlink aliases and equal-content independent identity");
cleanup:
    if (closedir(stream) && !failure) { failure = "close hardlink directory stream"; saved_errno = errno; }
    if (failure) errno = saved_errno;
    return failure;
}

static void enumeration_close(int *descriptor, const char **failure, int *saved_errno)
{
    if (*descriptor >= 0 && close(*descriptor) && !*failure) {
        *failure = "close owned enumeration descriptor"; *saved_errno = errno;
    }
    *descriptor = -1;
}

static const char *enumeration_raw_scan(int descriptor, int wide,
    struct enumeration_identity *identities)
{
    unsigned char bytes[enumeration_batch + 8], seen[enumeration_members] = {0};
    unsigned members = 0, batches = 0;
    for (unsigned attempt = 0; attempt <= enumeration_members; ++attempt) {
        const off_t before = lseek(descriptor, 0, SEEK_CUR);
        if (before == (off_t)-1) return "query raw directory cookie";
        union enumeration_base base;
        memset(&base, 0x6d, sizeof(base)); memset(bytes, 0x6d, sizeof(bytes));
        const ssize_t count = enumeration_read(descriptor, wide, bytes, enumeration_batch, &base);
        if (count < 0 || count > enumeration_batch || enumeration_base_value(&base) != before)
            return "raw directory count and block-start cookie";
        for (size_t index = (size_t)count; index < sizeof(bytes); ++index)
            if (bytes[index] != 0x6d) return "raw directory output preserves its unused suffix";
        if (!count) {
            if (members != enumeration_members || batches < 4 || lseek(descriptor, 0, SEEK_CUR) != before)
                return "raw multi-batch membership and stable EOF cookie";
            for (unsigned index = 0; index < enumeration_members; ++index)
                if (!seen[index]) return "raw directory omitted an authored member";
            memset(&base, 0x6d, sizeof(base));
            if (enumeration_read(descriptor, wide, NULL, enumeration_batch, &base) != 0 ||
                enumeration_base_value(&base) != before) return "raw EOF does not inspect the data buffer";
            return NULL;
        }
        if (!enumeration_batch_members(descriptor, wide, bytes, (size_t)count, identities, seen, &members) ||
            lseek(descriptor, 0, SEEK_CUR) == before) return "raw ABI projection and advancing complete records";
        ++batches;
    }
    return "raw directory iteration exceeds its authored bound";
}

static int enumeration_retry(int descriptor, int wide, const unsigned char *expected, size_t expected_size)
{
    unsigned char bytes[enumeration_batch];
    union enumeration_base base;
    if (lseek(descriptor, 0, SEEK_CUR) != 0) return 0;
    const ssize_t count = enumeration_read(descriptor, wide, bytes, sizeof(bytes), &base);
    return count > 0 && count <= enumeration_batch && enumeration_base_value(&base) == 0 &&
        enumeration_same_batch(expected, expected_size, bytes, (size_t)count, wide);
}

static const char *enumeration_raw_checks(int wide, struct enumeration_identity *identities)
{
    int descriptor = -1, alias = -1, independent = -1, file = -1, closed = -1;
    unsigned char first[enumeration_batch], second[enumeration_batch], again[enumeration_batch];
    unsigned char seen[enumeration_members] = {0};
    unsigned members = 0;
    unsigned char *guard = MAP_FAILED;
    const long page = sysconf(_SC_PAGESIZE);
    const char *failure = NULL;
    int saved_errno = 0;
    union enumeration_base base;
    struct enumeration_entry first_entry, second_entry;
    descriptor = open(enumeration_root, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    independent = open(enumeration_root, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    ENUM_REQUIRE(descriptor >= 0 && independent >= 0 && (alias = dup(descriptor)) >= 0,
        "open raw directory descriptions and alias");
    const ssize_t first_count = enumeration_read(descriptor, wide, first, sizeof(first), &base);
    ENUM_REQUIRE(first_count > 0 && first_count <= enumeration_batch && enumeration_base_value(&base) == 0 &&
        enumeration_batch_members(descriptor, wide, first, (size_t)first_count, identities, seen, &members),
        "first raw batch has selected record identities");
    const off_t second_cookie = lseek(alias, 0, SEEK_CUR);
    ENUM_REQUIRE(second_cookie != (off_t)-1 && second_cookie != 0 &&
        lseek(descriptor, 0, SEEK_CUR) == second_cookie, "raw aliases share the first advanced cookie");
    const ssize_t second_count = enumeration_read(alias, wide, second, sizeof(second), &base);
    ENUM_REQUIRE(second_count > 0 && second_count <= enumeration_batch &&
        enumeration_base_value(&base) == second_cookie &&
        enumeration_batch_members(alias, wide, second, (size_t)second_count, identities, seen, &members) &&
        lseek(descriptor, 0, SEEK_CUR) == lseek(alias, 0, SEEK_CUR),
        "raw aliases continue without repeated entries");
    ssize_t count = enumeration_read(independent, wide, again, sizeof(again), &base);
    ENUM_REQUIRE(count > 0 && count <= enumeration_batch && enumeration_base_value(&base) == 0 &&
        enumeration_same_batch(first, (size_t)first_count, again, (size_t)count, wide),
        "an independent directory open retains its own starting position");
    ENUM_REQUIRE(lseek(descriptor, second_cookie, SEEK_SET) == second_cookie &&
        lseek(alias, 0, SEEK_CUR) == second_cookie, "restore an issued raw block cookie through an alias");
    count = enumeration_read(descriptor, wide, again, sizeof(again), &base);
    ENUM_REQUIRE(count > 0 && count <= enumeration_batch && enumeration_base_value(&base) == second_cookie &&
        enumeration_same_batch(second, (size_t)second_count, again, (size_t)count, wide),
        "restored raw cookie reproduces its observed batch");
    enumeration_close(&descriptor, &failure, &saved_errno);
    ENUM_REQUIRE(!failure && lseek(alias, 0, SEEK_SET) == 0,
        "remaining raw alias survives the original close and rewinds");
    ENUM_REQUIRE(!(failure = enumeration_raw_scan(alias, wide, identities)), failure);

    ENUM_REQUIRE(enumeration_decode(first, (size_t)first_count, wide, &first_entry) &&
        enumeration_decode(first + first_entry.record_length, (size_t)first_count - first_entry.record_length,
                           wide, &second_entry), "observed complete records for exact-size and fault controls");
    ENUM_REQUIRE(lseek(independent, 0, SEEK_SET) == 0, "rewind independent size-control stream");
    memset(&base, 0x6d, sizeof(base)); memset(again, 0x6d, sizeof(again));
    union enumeration_base untouched_base = base;
    errno = 0;
    ENUM_REQUIRE(enumeration_read(independent, wide, again, first_entry.record_length - 1, &base) == -1 &&
        errno == EINVAL && !memcmp(&base, &untouched_base, sizeof(base)) && again[0] == 0x6d &&
        lseek(independent, 0, SEEK_CUR) == 0, "undersized next record leaves output and cursor unchanged");
    count = enumeration_read(independent, wide, again, first_entry.record_length, &base);
    struct enumeration_entry exact;
    ENUM_REQUIRE(count == first_entry.record_length && enumeration_base_value(&base) == 0 &&
        enumeration_decode(again, (size_t)count, wide, &exact) && enumeration_same(&first_entry, &exact),
        "an exact record-sized buffer returns one complete record");
    const off_t exact_cookie = lseek(independent, 0, SEEK_CUR);
    errno = 0;
    ENUM_REQUIRE(enumeration_read(independent, wide, NULL, 0, &base) == -1 && errno == EINVAL &&
        lseek(independent, 0, SEEK_CUR) == exact_cookie, "zero raw capacity is refused without progress");

    ENUM_REQUIRE(page >= 4096 && page <= 1024 * 1024, "bounded enumeration fault pages");
    guard = mmap(NULL, (size_t)page * 2, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    ENUM_REQUIRE(guard != MAP_FAILED && mprotect(guard + page, (size_t)page, PROT_NONE) == 0,
        "prepare inaccessible enumeration destinations");
    for (unsigned fault = 0; fault < 5; ++fault) {
        ENUM_REQUIRE(lseek(independent, 0, SEEK_SET) == 0, "rewind before a controlled directory fault");
        memset(&base, 0x6d, sizeof(base)); untouched_base = base;
        void *output = again, *base_output = &base;
        if (fault == 0) output = NULL;
        if (fault == 1) output = guard + page - (first_entry.record_length - 1);
        if (fault == 2) {
            const size_t prefix = first_entry.record_length + second_entry.record_length / 2;
            ENUM_REQUIRE(prefix < (size_t)page, "bounded mid-record destination");
            output = guard + page - prefix;
        }
        if (fault == 3) base_output = NULL;
        if (fault == 4) base_output = guard + page - 4;
        errno = 0;
        ENUM_REQUIRE(enumeration_read(independent, wide, output, enumeration_batch, base_output) == -1 &&
            errno == EFAULT && lseek(independent, 0, SEEK_CUR) == 0,
            "data or base-cookie delivery fault preserves the directory cursor");
        if (fault < 3)
            ENUM_REQUIRE(!memcmp(&base, &untouched_base, sizeof(base)),
                "data delivery failure does not attempt the base-cookie write");
        ENUM_REQUIRE(enumeration_retry(independent, wide, first, (size_t)first_count),
            "clean retry after a delivery fault starts at the unchanged record");
    }
    ENUM_REQUIRE(lseek(independent, 0, SEEK_SET) == 0 &&
        mprotect(guard, (size_t)page, PROT_READ) == 0, "prepare read-only enumeration destination");
    memset(&base, 0x6d, sizeof(base)); untouched_base = base;
    errno = 0;
    ENUM_REQUIRE(enumeration_read(independent, wide, guard, enumeration_batch, &base) == -1 && errno == EFAULT &&
        !memcmp(&base, &untouched_base, sizeof(base)) &&
        enumeration_retry(independent, wide, first, (size_t)first_count),
        "read-only enumeration destination refuses delivery without advancing");

    closed = fcntl(independent, F_DUPFD_CLOEXEC, 64);
    ENUM_REQUIRE(closed >= 64 && close(closed) == 0, "prepare a closed raw directory slot");
    const int invalid[] = {-1, closed}; closed = -1;
    for (unsigned index = 0; index < 2; ++index) {
        errno = 0;
        ENUM_REQUIRE(enumeration_read(invalid[index], wide, again, sizeof(again), &base) == -1 && errno == EBADF,
            "raw enumeration refuses invalid and closed descriptors");
    }
    file = open("/private/config", O_RDONLY | O_CLOEXEC);
    ENUM_REQUIRE(file >= 0, "open a regular descriptor for directory refusal");
    errno = 0;
    ENUM_REQUIRE(enumeration_read(file, wide, again, sizeof(again), &base) == -1 && errno == ENOTDIR &&
        lseek(file, 0, SEEK_CUR) == 0, "raw enumeration refuses a regular file without changing its offset");
cleanup:
    enumeration_close(&descriptor, &failure, &saved_errno);
    enumeration_close(&alias, &failure, &saved_errno);
    enumeration_close(&independent, &failure, &saved_errno);
    enumeration_close(&file, &failure, &saved_errno);
    enumeration_close(&closed, &failure, &saved_errno);
    if (guard != MAP_FAILED && munmap(guard, (size_t)page * 2) && !failure) {
        failure = "release enumeration destination pages"; saved_errno = errno;
    }
    if (failure) errno = saved_errno;
    return failure;
}

static int enumeration_filesystem_valid(const struct statfs *value, uint64_t device)
{
    int32_t identity[2];
    if (sizeof(value->f_fsid) != sizeof(identity)) return 0;
    memcpy(identity, &value->f_fsid, sizeof(identity));
    if ((uint64_t)identity[0] != device || identity[1] != 0 || value->f_flags != MNT_RDONLY ||
        value->f_files < enumeration_members || value->f_files == UINT64_MAX ||
        value->f_bsize != UINT32_MAX || value->f_iosize != -1 ||
        value->f_blocks != UINT64_MAX || value->f_bfree != UINT64_MAX ||
        value->f_bavail != UINT64_MAX || value->f_ffree != UINT64_MAX ||
        value->f_owner != (uid_t)-1 || value->f_type != UINT32_MAX || value->f_fssubtype != UINT32_MAX ||
        strnlen(value->f_fstypename, sizeof(value->f_fstypename)) != 8 ||
        strcmp(value->f_fstypename, "recorded") ||
        strnlen(value->f_mntonname, sizeof(value->f_mntonname)) != 1 || strcmp(value->f_mntonname, "/") ||
        strnlen(value->f_mntfromname, sizeof(value->f_mntfromname)) != 41 ||
        memcmp(value->f_mntfromname, "recorded:", 9)) return 0;
    for (unsigned index = 9; index < 41; ++index)
        if (!((value->f_mntfromname[index] >= '0' && value->f_mntfromname[index] <= '9') ||
              (value->f_mntfromname[index] >= 'a' && value->f_mntfromname[index] <= 'f'))) return 0;
    return 1;
}

static int enumeration_same_filesystem(const struct statfs *left, const struct statfs *right)
{
    return left->f_bsize == right->f_bsize && left->f_iosize == right->f_iosize &&
        left->f_blocks == right->f_blocks && left->f_bfree == right->f_bfree &&
        left->f_bavail == right->f_bavail && left->f_files == right->f_files && left->f_ffree == right->f_ffree &&
        !memcmp(&left->f_fsid, &right->f_fsid, sizeof(left->f_fsid)) &&
        left->f_owner == right->f_owner && left->f_type == right->f_type &&
        left->f_flags == right->f_flags && left->f_fssubtype == right->f_fssubtype &&
        !strncmp(left->f_fstypename, right->f_fstypename, sizeof(left->f_fstypename)) &&
        !strncmp(left->f_mntonname, right->f_mntonname, sizeof(left->f_mntonname)) &&
        !strncmp(left->f_mntfromname, right->f_mntfromname, sizeof(left->f_mntfromname));
}

static const char *enumeration_filesystem(void)
{
    int descriptor = -1, alias = -1, file = -1;
    struct statfs expected, actual;
    struct stat state;
    const char *failure = NULL;
    int saved_errno = 0;
    descriptor = open(enumeration_root, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    file = open("/private/config", O_RDONLY | O_CLOEXEC);
    ENUM_REQUIRE(descriptor >= 0 && file >= 0 && (alias = dup(descriptor)) >= 0 &&
        fstat(descriptor, &state) == 0 && fstatfs(descriptor, &expected) == 0 &&
        enumeration_filesystem_valid(&expected, state.st_dev),
        "selected filesystem identity, readonly flags and explicit unavailable metrics");
    const char *paths[] = {"/", enumeration_root, "/data/enumeration/nested", "/data/enumeration/nested-link",
                           "/private/config", "/config-link"};
    for (unsigned index = 0; index < sizeof(paths) / sizeof(paths[0]); ++index)
        ENUM_REQUIRE(statfs(paths[index], &actual) == 0 && enumeration_same_filesystem(&expected, &actual),
            "path statfs agrees across selected directories, files and links");
    ENUM_REQUIRE(fstatfs(file, &actual) == 0 && enumeration_same_filesystem(&expected, &actual) &&
        fstatfs(alias, &actual) == 0 && enumeration_same_filesystem(&expected, &actual),
        "regular and alias descriptors identify the same selected filesystem");
    const int closed = descriptor;
    enumeration_close(&descriptor, &failure, &saved_errno);
    ENUM_REQUIRE(!failure && fstatfs(alias, &actual) == 0 && enumeration_same_filesystem(&expected, &actual),
        "filesystem metadata survives original directory close");
    errno = 0;
    ENUM_REQUIRE(fstatfs(closed, &actual) == -1 && errno == EBADF, "fstatfs refuses a closed descriptor");
    errno = 0;
    ENUM_REQUIRE(fstatfs(-1, &actual) == -1 && errno == EBADF, "fstatfs refuses an invalid descriptor");
    errno = 0;
    ENUM_REQUIRE(fstatfs(alias, NULL) == -1 && errno == EFAULT, "fstatfs rejects an invalid destination");
    errno = 0;
    ENUM_REQUIRE(statfs(NULL, &actual) == -1 && errno == EFAULT, "statfs rejects an invalid pathname");
    errno = 0;
    ENUM_REQUIRE(statfs("/data/enumeration/absent", &actual) == -1 && errno == ENOENT,
        "statfs preserves missing-path errors");
    errno = 0;
    ENUM_REQUIRE(statfs("/private/config/child", &actual) == -1 && errno == ENOTDIR,
        "statfs preserves non-directory traversal errors");
cleanup:
    enumeration_close(&descriptor, &failure, &saved_errno);
    enumeration_close(&alias, &failure, &saved_errno);
    enumeration_close(&file, &failure, &saved_errno);
    if (failure) errno = saved_errno;
    return failure;
}

/* These ordinary libc calls exercise the documented directory and statfs
 * layers above the selected immutable directory syscalls. Raw comparisons use
 * names and identities observed from this generation, never native ordering.
 * Fault controls require an unchanged cursor, not rollback of copied bytes. */
static int enumeration_command(void)
{
    DIR *stream = NULL;
    int descriptor = -1, file = -1;
    struct enumeration_identity identities[enumeration_members] = {{0}};
    struct enumeration_positions positions;
    unsigned actual = 0;
    const char *failure = NULL;
    int saved_errno = 0;
    enumeration_legacy = (int (*)(int, char*, unsigned int, long*))dlsym(RTLD_DEFAULT, "getdirentries");
    enumeration_wide = (ssize_t (*)(int, void*, size_t, off_t*))dlsym(RTLD_DEFAULT, "__getdirentries64");
    ENUM_REQUIRE(enumeration_legacy && enumeration_wide, "existing exported raw directory ABI entry points");
    ENUM_REQUIRE(!(failure = enumeration_filesystem()), failure);

    stream = opendir(enumeration_root);
    ENUM_REQUIRE(stream && dirfd(stream) >= 0 && fcntl(dirfd(stream), F_GETFD) == FD_CLOEXEC,
        "exported opendir and dirfd own a close-on-exec selected directory");
    ENUM_REQUIRE(!(failure = enumeration_libc_scan(stream, identities, &positions, &actual)), failure);
    for (unsigned left = 0; left < enumeration_files; ++left)
        for (unsigned right = 0; right < left; ++right)
            ENUM_REQUIRE(identities[left].inode != identities[right].inode,
                "equal-content authored entries retain distinct file identities");
    seekdir(stream, positions.early);
    ENUM_REQUIRE(enumeration_next_is(stream, &positions.early_next),
        "seekdir restores an early token after multiple refills");
    seekdir(stream, positions.late);
    ENUM_REQUIRE(enumeration_next_is(stream, &positions.late_next),
        "seekdir restores a later refill token on the same stream");
    rewinddir(stream);
    ENUM_REQUIRE(enumeration_next_is(stream, &positions.first), "rewinddir returns to the observed first entry");
    rewinddir(stream);
    ENUM_REQUIRE(!(failure = enumeration_libc_scan(stream, identities, NULL, &actual)), failure);
    int owned = dirfd(stream);
    int result = closedir(stream); stream = NULL;
    ENUM_REQUIRE(result == 0, "closedir releases its directory stream");
    errno = 0;
    ENUM_REQUIRE(fcntl(owned, F_GETFD) == -1 && errno == EBADF, "closedir closes its owned descriptor");

    descriptor = open(enumeration_root, O_RDONLY | O_DIRECTORY);
    ENUM_REQUIRE(descriptor >= 0 && fcntl(descriptor, F_GETFD) == 0,
        "prepare an ordinary non-cloexec descriptor for fdopendir");
    owned = descriptor;
    stream = fdopendir(descriptor);
    ENUM_REQUIRE(stream != NULL, "exported fdopendir accepts a selected directory");
    descriptor = -1;
    ENUM_REQUIRE(dirfd(stream) == owned && fcntl(owned, F_GETFD) == FD_CLOEXEC,
        "fdopendir transfers its descriptor and sets close-on-exec");
    ENUM_REQUIRE(!(failure = enumeration_libc_scan(stream, identities, NULL, &actual)), failure);
    result = closedir(stream); stream = NULL;
    ENUM_REQUIRE(result == 0, "closedir releases the transferred stream");
    errno = 0;
    ENUM_REQUIRE(fcntl(owned, F_GETFD) == -1 && errno == EBADF,
        "closedir closes the fdopendir-owned descriptor");

    ENUM_REQUIRE(!(failure = enumeration_small_directory("/data/enumeration/empty", 0)), failure);
    ENUM_REQUIRE(!(failure = enumeration_small_directory("/data/enumeration/nested", 1)), failure);
    ENUM_REQUIRE(!(failure = enumeration_small_directory("/data/enumeration/nested-link", 1)), failure);
    ENUM_REQUIRE(!(failure = enumeration_hardlinks()), failure);
    ENUM_REQUIRE(!(failure = enumeration_raw_checks(1, identities)), failure);
    ENUM_REQUIRE(!(failure = enumeration_raw_checks(0, identities)), failure);

    file = open("/private/config", O_RDONLY | O_CLOEXEC);
    ENUM_REQUIRE(file >= 0, "open a non-directory fdopendir operand");
    errno = 0;
    stream = fdopendir(file);
    if (stream) file = -1;
    ENUM_REQUIRE(!stream && errno == ENOTDIR && fcntl(file, F_GETFD) >= 0,
        "failed fdopendir preserves caller ownership of a non-directory");
    errno = 0;
    stream = fdopendir(-1);
    ENUM_REQUIRE(!stream && errno == EBADF, "fdopendir refuses an invalid descriptor");
    errno = 0;
    stream = opendir("/private/config");
    ENUM_REQUIRE(!stream && errno == ENOTDIR, "opendir refuses a regular file");
    errno = 0;
    stream = opendir("/data/enumeration/absent");
    ENUM_REQUIRE(!stream && errno == ENOENT, "opendir preserves missing-path errors");
cleanup:
    if (stream && closedir(stream) && !failure) { failure = "close remaining directory stream"; saved_errno = errno; }
    enumeration_close(&descriptor, &failure, &saved_errno);
    enumeration_close(&file, &failure, &saved_errno);
    if (failure) {
        fprintf(stderr, "FAIL public directory enumeration: %s (errno=%d)\n", failure, saved_errno);
        return 1;
    }
    printf("MACH_DIRECTORY_ENUMERATION entries=%u libc=1 fdopendir=1 nested=1 empty=1 types=1 hardlinks=1 multi_batch=1 cookies=1 aliases=1 independent=1 abi=1 statfs=1 faults=1 eof=1 cleanup=1\n", actual);
    return fflush(stdout) == 0 ? 0 : 1;
}
#undef ENUM_REQUIRE
#endif

#ifdef DARLING_POLICY_PUBLIC_PATH_QUERIES
/* These are exported libc calls. Public readlink/access contracts and the
 * pinned XNU faccessat manual define their count, credential and flag rules.
 * This profile makes no claim about fault-copy atomicity or fault precedence. */
static int path_query_link_matches(int relative, int descriptor, const char *path,
        const char *target, size_t capacity)
{
    unsigned char output[64];
    size_t copied = strlen(target);
    if (copied > capacity) copied = capacity;
    if (copied + 2 > sizeof(output)) return 0;
    memset(output, 0x6d, sizeof(output));
    ssize_t (*plain)(const char*, char*, size_t) = readlink;
    ssize_t (*at)(int, const char*, char*, size_t) = readlinkat;
    ssize_t count = relative ? at(descriptor, path, (char*)output + 1, capacity) :
        plain(path, (char*)output + 1, capacity);
    if (count != (ssize_t)copied || output[0] != 0x6d || memcmp(output + 1, target, copied)) return 0;
    for (size_t index = copied + 1; index < sizeof(output); ++index)
        if (output[index] != 0x6d) return 0;
    return 1;
}

static int path_query_command(void)
{
    int root = -1, directory = -1, alias = -1, file = -1, scratch = -1;
    int saved_errno = 0, credentials_started = 0, group_count = 0;
    const char *failure = NULL;
    gid_t original_groups[64], group = 503, observed_groups[4];
    char names[5][256], paths[5][MAXPATHLEN], output[64];
    char *guard = MAP_FAILED;
    const long page = sysconf(_SC_PAGESIZE);
    int (*thread_fchdir)(int) = (int (*)(int))dlsym(RTLD_DEFAULT, "__pthread_fchdir");
    int (*thread_chdir)(const char*) = (int (*)(const char*))dlsym(RTLD_DEFAULT, "__pthread_chdir");
    ssize_t (*plain)(const char*, char*, size_t) = readlink;
    ssize_t (*at)(int, const char*, char*, size_t) = readlinkat;
    int (*permission)(const char*, int) = access;
    int (*permission_at)(int, const char*, int, int) = faccessat;

#define QUERY_REQUIRE(condition, label) \
    do { if (!(condition)) { failure = label; saved_errno = errno; goto cleanup; } } while (0)

    QUERY_REQUIRE(getuid() == 0 && geteuid() == 0 && getgid() == 0 && getegid() == 0,
        "initial guest identities before path-query checks");
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    QUERY_REQUIRE(issetugid() == 0, "clean identity before path-query credential changes");
#endif
    group_count = getgroups(0, NULL);
    QUERY_REQUIRE(group_count >= 0 && group_count <= 64 &&
        getgroups(group_count, original_groups) == group_count, "retain bounded original guest groups");
    QUERY_REQUIRE(thread_fchdir && thread_chdir && reset_absent_thread_cwd(thread_fchdir),
        "reset without a thread cwd reports EBADF");
    root = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    directory = open(enumeration_root, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    file = open("/bin/task", O_RDONLY | O_CLOEXEC);
    QUERY_REQUIRE(root >= 0 && directory >= 0 && file >= 0 && (alias = dup(directory)) >= 0,
        "capture directory aliases and a regular-file anchor");
    QUERY_REQUIRE(close(directory) == 0, "close original query directory"); directory = -1;

    const size_t capacities[] = {0, 3, 8, 32};
    for (size_t index = 0; index < sizeof(capacities) / sizeof(capacities[0]); ++index) {
        QUERY_REQUIRE(path_query_link_matches(0, AT_FDCWD, "/link", "bin/task", capacities[index]) &&
            path_query_link_matches(1, alias, "../..//link", "bin/task", capacities[index]),
            "link output is counted, truncated and never NUL-terminated");
    }
    QUERY_REQUIRE(path_query_link_matches(1, alias, "leaf-link", "nested/leaf", (size_t)INT_MAX + 1) &&
        plain("/link", NULL, 0) == 0 && at(alias, "nested-link", NULL, 0) == 0,
        "readlinkat size_t counts and zero-copy requests");
    errno = 0;
    QUERY_REQUIRE(at(alias, "nested-link", output, SIZE_MAX) == -1 && errno == EINVAL,
        "selected readlinkat refuses its implementation-defined oversized range");
    QUERY_REQUIRE(path_query_link_matches(0, AT_FDCWD, "/path-query-dangling", "data/path-query-absent", 63),
        "readlink retains a dangling final link");
    errno = 0;
    QUERY_REQUIRE(plain("/private/config", output, sizeof(output)) == -1 && errno == EINVAL,
        "readlink rejects a non-link");
    errno = 0;
    QUERY_REQUIRE(at(alias, "missing", output, sizeof(output)) == -1 && errno == ENOENT,
        "readlinkat reports missing entries");
    errno = 0;
    QUERY_REQUIRE(plain("/private/config/child", output, sizeof(output)) == -1 && errno == ENOTDIR,
        "readlink preserves non-directory traversal errors");
    errno = 0;
    QUERY_REQUIRE(plain("/private/config", NULL, 0) == -1 && errno == EINVAL,
        "zero count still checks the final object type");

    scratch = fcntl(alias, F_DUPFD_CLOEXEC, 64);
    QUERY_REQUIRE(scratch >= 64, "allocate a closed-slot anchor control");
    const int closed = scratch;
    QUERY_REQUIRE(close(scratch) == 0, "retire closed-slot anchor"); scratch = -1;
    const int invalid[] = {-1, -100, closed};
    for (size_t index = 0; index < sizeof(invalid) / sizeof(invalid[0]); ++index) {
        errno = 0;
        QUERY_REQUIRE(at(invalid[index], "nested-link", output, sizeof(output)) == -1 && errno == EBADF,
            "relative readlinkat refuses invalid Darwin descriptors");
        errno = 0;
        QUERY_REQUIRE(permission_at(invalid[index], "nested-link", F_OK, 0) == -1 && errno == EBADF,
            "relative faccessat refuses invalid Darwin descriptors");
        QUERY_REQUIRE(path_query_link_matches(1, invalid[index], "/link", "bin/task", 32) &&
            permission_at(invalid[index], "/bin/task", F_OK, 0) == 0,
            "absolute queries omit unused directory anchors");
    }
    errno = 0;
    QUERY_REQUIRE(at(file, "link", output, sizeof(output)) == -1 && errno == ENOTDIR,
        "readlinkat refuses a regular-file anchor");
    errno = 0;
    QUERY_REQUIRE(permission_at(file, "link", F_OK, 0) == -1 && errno == ENOTDIR,
        "faccessat refuses a regular-file anchor");

    QUERY_REQUIRE(chdir(enumeration_root) == 0 &&
        path_query_link_matches(0, AT_FDCWD, "leaf-link", "nested/leaf", 32) &&
        thread_chdir("/") == 0 && chdir("/data") == 0 &&
        path_query_link_matches(0, AT_FDCWD, "link", "bin/task", 32) &&
        path_query_link_matches(1, AT_FDCWD, "link", "bin/task", 32) &&
        permission("bin/task", R_OK) == 0 && permission_at(AT_FDCWD, "bin/task", X_OK, 0) == 0 &&
        thread_fchdir(-1) == 0 && path_query_link_matches(0, AT_FDCWD, "enumeration/leaf-link", "nested/leaf", 32) &&
        fchdir(root) == 0, "plain and at queries honor process and thread cwd");

    QUERY_REQUIRE(page >= 4096 && page <= 1024 * 1024, "bounded path-query fault storage");
    guard = mmap(NULL, (size_t)page * 2, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    QUERY_REQUIRE(guard != MAP_FAILED && mprotect(guard + page, (size_t)page, PROT_NONE) == 0,
        "prepare inaccessible output storage");
    errno = 0;
    QUERY_REQUIRE(plain("/link", guard + page, 8) == -1 && errno == EFAULT,
        "readlink reports a faulted output copy");
    errno = 0;
    QUERY_REQUIRE(at(alias, "leaf-link", guard + page - 2, 11) == -1 && errno == EFAULT,
        "readlinkat reports a short output copy");
    errno = 0;
    QUERY_REQUIRE(plain(NULL, output, sizeof(output)) == -1 && errno == EFAULT,
        "readlink checks pathname storage");
    errno = 0;
    QUERY_REQUIRE(permission(NULL, F_OK) == -1 && errno == EFAULT,
        "access checks pathname storage");
    errno = 0;
    QUERY_REQUIRE(permission("/bin/task", 8) == -1 && errno == EINVAL,
        "access refuses unknown mode bits");
    errno = 0;
    QUERY_REQUIRE(permission_at(AT_FDCWD, "/bin/task", F_OK, 0x40000000) == -1 && errno == EINVAL,
        "faccessat refuses unknown flags");
    errno = 0;
    QUERY_REQUIRE(permission("/bin/task", W_OK) == -1 && errno == EROFS,
        "access preserves read-only authority");
    errno = 0;
    QUERY_REQUIRE((scratch = open("/bin/task", O_WRONLY | O_CLOEXEC)) == -1 && errno == EROFS,
        "write open of a regular file reports a read-only filesystem");
    errno = 0;
    QUERY_REQUIRE((scratch = openat(root, "bin", O_RDWR | O_CLOEXEC)) == -1 && errno == EISDIR,
        "anchored write open distinguishes a directory from a read-only file");
    errno = 0;
    QUERY_REQUIRE((scratch = openat(alias, "missing", O_WRONLY)) == -1 && errno == ENOENT,
        "missing write target reports lookup failure before read-only status");
    errno = 0;
    QUERY_REQUIRE(permission("/path-query-dangling", F_OK) == -1 && errno == ENOENT,
        "access follows the final symlink");
    QUERY_REQUIRE(permission_at(AT_FDCWD, "/path-query-dangling", F_OK, AT_SYMLINK_NOFOLLOW) == 0 &&
        permission_at(AT_FDCWD, "/path-query-dangling", R_OK, AT_SYMLINK_NOFOLLOW | AT_EACCESS) == 0,
        "faccessat retains a literal dangling link when requested");

    for (unsigned index = 0; index < 5; ++index) {
        QUERY_REQUIRE(snprintf(names[index], sizeof(names[index]), "item-%03u-", index) == 9,
            "construct authored permission member names");
        memset(names[index] + 9, 'x', 246); names[index][255] = 0;
        int length = snprintf(paths[index], sizeof(paths[index]), "%s/%s", enumeration_root, names[index]);
        QUERY_REQUIRE(length > 0 && (size_t)length < sizeof(paths[index]), "bound authored permission paths");
    }
    credentials_started = 1;
    errno = 0;
    QUERY_REQUIRE(setgroups(1, &group) == 0, "install guest supplementary group");
    errno = 0;
    QUERY_REQUIRE(setregid(504, 505) == 0, "install distinct real/effective guest GIDs");
    errno = 0;
    QUERY_REQUIRE(setreuid(501, 0) == 0, "install guest real UID while retaining effective root");
    errno = 0;
    QUERY_REQUIRE(seteuid(502) == 0, "drop guest effective UID for permission checks");
    errno = 0;
    QUERY_REQUIRE(getuid() == 501, "observe guest real UID 501");
    errno = 0;
    QUERY_REQUIRE(geteuid() == 502, "observe guest effective UID 502");
    errno = 0;
    QUERY_REQUIRE(getgid() == 504, "observe guest real GID 504");
    errno = 0;
    QUERY_REQUIRE(getegid() == 505, "observe guest effective GID 505");
    errno = 0;
    QUERY_REQUIRE(getgroups(4, observed_groups) == 1, "copy guest supplementary group");
    QUERY_REQUIRE(observed_groups[0] == group, "observe installed guest supplementary group");
    const int real_allowed[] = {1, 0, 1, 0, 1};
    const int effective_allowed[] = {0, 1, 0, 1, 1};
    for (unsigned index = 0; index < 5; ++index) {
        errno = 0;
        int result = permission(paths[index], R_OK);
        QUERY_REQUIRE(real_allowed[index] ? result == 0 : result == -1 && errno == EACCES,
            "access selects real IDs and the supplementary group");
        errno = 0;
        result = permission_at(alias, names[index], R_OK, AT_EACCESS);
        QUERY_REQUIRE(effective_allowed[index] ? result == 0 : result == -1 && errno == EACCES,
            "AT_EACCESS selects effective IDs and the supplementary group");
    }
    QUERY_REQUIRE(permission("/data/enumeration/nested/leaf", R_OK) == 0,
        "real-ID search reaches a readable final object");
    errno = 0;
    QUERY_REQUIRE(permission_at(AT_FDCWD, "/data/enumeration/nested/leaf", R_OK, AT_EACCESS) == -1 && errno == EACCES,
        "effective-ID search is enforced on every prefix");
    errno = 0;
    QUERY_REQUIRE(permission("/data/enumeration/empty/absent", F_OK) == -1 && errno == EACCES,
        "real-ID search denial precedes missing entry lookup");
    errno = 0;
    QUERY_REQUIRE(permission_at(AT_FDCWD, "/data/enumeration/empty/absent", F_OK, AT_EACCESS) == -1 && errno == ENOENT,
        "effective-ID search reaches an ordinary missing entry");
    errno = 0;
    QUERY_REQUIRE(plain("/data/enumeration/nested/leaf", output, sizeof(output)) == -1 && errno == EACCES,
        "readlink traversal uses effective credentials");
    errno = 0;
    QUERY_REQUIRE(permission(paths[0], X_OK) == -1 && errno == EACCES,
        "non-root execute query requires execute permission");
    errno = 0;
    QUERY_REQUIRE((scratch = open(paths[0], O_RDONLY)) == -1 && errno == EACCES,
        "real-ID access success does not grant an effective-ID open");
    scratch = open(paths[1], O_RDONLY | O_CLOEXEC);
    QUERY_REQUIRE(scratch >= 0, "effective-ID open agrees with the effective permission query");
    QUERY_REQUIRE(close(scratch) == 0, "retire effective-ID open"); scratch = -1;
#ifdef DARLING_POLICY_RETURNING_EXEC
    /* Exercise the installed /etc link after the existing switch to non-root
     * guest IDs. The public sample is read as data, never parsed as policy. */
    const char *example = "/etc/sudo.conf";
    struct stat logical, physical, opened;
    QUERY_REQUIRE(permission(example, R_OK) == 0, "read access to the installed example");
    scratch = open(example, O_RDONLY | O_CLOEXEC);
    QUERY_REQUIRE(scratch >= 0, "open installed example through /etc");
    QUERY_REQUIRE(stat(example, &logical) == 0 && stat("/private/etc/sudo.conf", &physical) == 0 &&
        fstat(scratch, &opened) == 0, "stat installed example through both paths and descriptor");
    QUERY_REQUIRE(same_selected_stat(&logical, &physical) && same_selected_stat(&logical, &opened) &&
        logical.st_dev == 301 && logical.st_ino && logical.st_uid == 0 && logical.st_gid == 0 &&
        logical.st_mode == (S_IFREG | 0644) && logical.st_size == 4360,
        "installed example retains its declared identity for an ordinary caller");
    QUERY_REQUIRE(selected_attributes_match(example, scratch, &logical), "installed example attributes");
    char sample[4360];
    size_t used = 0;
    while (used < sizeof(sample)) {
        ssize_t n = read(scratch, sample + used, sizeof(sample) - used);
        if (n < 0 && errno == EINTR) continue;
        QUERY_REQUIRE(n > 0, "read installed example");
        used += (size_t)n;
    }
    static const char header[] = "#\n# Default /etc/sudo.conf file\n";
    QUERY_REQUIRE(!memcmp(sample, header, sizeof(header) - 1) && read(scratch, output, 1) == 0,
        "installed example header and EOF");
    QUERY_REQUIRE(close(scratch) == 0, "close installed example"); scratch = -1;
#endif

cleanup:
    if (credentials_started && (seteuid(0) != 0 || setreuid(0, 0) != 0 || setregid(0, 0) != 0 ||
            setgroups(group_count, original_groups) != 0 || getuid() != 0 || geteuid() != 0 ||
            getgid() != 0 || getegid() != 0)) {
        if (!failure) { failure = "restore guest identities"; saved_errno = errno; }
    }
    if (thread_fchdir && !reset_absent_thread_cwd(thread_fchdir) && !failure) {
        failure = "thread cwd remains absent during cleanup"; saved_errno = errno;
    }
    if (root >= 0 && fchdir(root) != 0 && !failure) {
        failure = "restore process query directory"; saved_errno = errno;
    }
    for (unsigned index = 0; index < 5; ++index) {
        int *descriptors[] = {&scratch, &file, &alias, &directory, &root};
        if (*descriptors[index] >= 0 && close(*descriptors[index]) != 0 && !failure) {
            failure = "retire path-query descriptor"; saved_errno = errno;
        }
    }
    if (guard != MAP_FAILED && munmap(guard, (size_t)page * 2) != 0 && !failure) {
        failure = "release path-query storage"; saved_errno = errno;
    }
    if (failure) {
        fprintf(stderr, "FAIL path queries: %s (errno=%d)\n", failure, saved_errno);
        return 1;
    }
    printf("MACH_PATH_QUERIES readlink=1 readlinkat=1 counts=1 faults=1 anchors=1 cwd=1 access=1 credentials=1 groups=1 traversal=1 nofollow=1 readonly=1 cleanup=1\n");
    return fflush(stdout) == 0 ? 0 : 1;
#undef QUERY_REQUIRE
}
#endif

#if defined(DARLING_POLICY_ORDINARY_REPLACEMENT) || defined(DARLING_POLICY_REPLACEMENT_TARGET)
/* The optional ordinary case uses the existing standard-input pipe as a
 * bounded observer barrier. It never runs the path-query credential changes. */
#ifndef DARLING_POLICY_SELECTED_CHILD_EXEC
static int replacement_read(void *buffer, size_t size)
{
    size_t used = 0;
    while (used < size) {
        ssize_t count = read(STDIN_FILENO, (char *)buffer + used, size - used);
        if (count <= 0) return -1;
        used += (size_t)count;
    }
    return 0;
}

/* Compare the guest's public process snapshot with the individual ID
 * queries at each barrier. The latter cannot report saved IDs. */
static int replacement_credentials(uid_t uid, gid_t gid, int taint, char process[64])
{
    struct proc_bsdshortinfo info;
    pid_t pid = getpid();
    if (pid <= 0)
        return 0;
    int size = proc_pidinfo(pid, PROC_PIDT_SHORTBSDINFO, 0, &info, sizeof(info));
    if (size != (int)sizeof(info)) {
        fprintf(stderr, "FAIL ordinary replacement: short BSD info size=%d errno=%d\n", size, errno);
        return 0;
    }
    if (info.pbsi_pid != (uint32_t)pid ||
            info.pbsi_ruid != uid || info.pbsi_uid != uid || info.pbsi_svuid != uid ||
            info.pbsi_rgid != gid || info.pbsi_gid != gid || info.pbsi_svgid != gid) {
        fprintf(stderr, "FAIL ordinary replacement: process snapshot PID or credential mismatch\n");
        return 0;
    }
    /* sudo uses KERN_PROC_PID for terminal lookup and process start time.
     * On a missing process sysctl can succeed with a zero length. */
    int mib[] = { CTL_KERN, KERN_PROC, KERN_PROC_PID, pid };
    struct kinfo_proc record;
    size_t length = sizeof(record);
    if (sysctl(mib, 4, &record, &length, NULL, 0) != 0 || length != sizeof(record)) {
        fprintf(stderr, "FAIL ordinary replacement: KERN_PROC_PID length=%zu errno=%d\n", length, errno);
        return 0;
    }
    if (record.kp_proc.p_pid != pid || record.kp_eproc.e_ppid != (pid_t)info.pbsi_ppid ||
            record.kp_eproc.e_pgid != (pid_t)info.pbsi_pgid ||
            record.kp_proc.p_starttime.tv_sec <= 0 || record.kp_proc.p_starttime.tv_usec < 0 ||
            record.kp_proc.p_starttime.tv_usec >= 1000000 ||
            (record.kp_eproc.e_tdev != (dev_t)-1) != !!(info.pbsi_flags & PROC_FLAG_CONTROLT)) {
        fprintf(stderr, "FAIL ordinary replacement: inconsistent KERN_PROC_PID record\n");
        return 0;
    }
    /* Bind the fixture's argv check to the PID and its original start time.
     * Recheck it after a returned exec before retrying the same image. */
    char current[64];
    int written = snprintf(current, sizeof(current), "%ld:%lld.%06ld", (long)pid,
        (long long)record.kp_proc.p_starttime.tv_sec, (long)record.kp_proc.p_starttime.tv_usec);
    if (written <= 0 || (size_t)written >= sizeof(current))
        return 0;
    if (!process[0])
        memcpy(process, current, (size_t)written + 1);
    else if (strcmp(process, current) != 0)
        return 0;
    return getuid() == uid && geteuid() == uid && getgid() == gid && getegid() == gid &&
        getgroups(0, NULL) == 0 && issetugid() == taint;
}

#ifdef DARLING_POLICY_ORDINARY_USER_EXEC
static int ordinary_user_identity(char process[64])
{
    return replacement_credentials(503, 504, 1, process);
}
#endif

#if !defined(DARLING_POLICY_ORDINARY_USER_EXEC) || !defined(DARLING_POLICY_REPLACEMENT_TARGET)
static int replacement_identity(char process[64])
{
    return replacement_credentials(0, 0, 0, process);
}
#endif
#endif

static int replacement_failure(const char *step)
{
    fprintf(stderr, "FAIL ordinary replacement: %s (errno=%d)\n", step, errno);
    return 1;
}
#endif

#ifdef DARLING_POLICY_ORDINARY_REPLACEMENT
#if defined(DARLING_POLICY_SUDO_VERSION) && (!defined(DARLING_POLICY_ORDINARY_USER_EXEC) || defined(DARLING_POLICY_VISUDO_PARSER))
#error The sudo version diagnostic requires its own ordinary user profile
#endif
#if defined(DARLING_POLICY_VISUDO_PARSER) || defined(DARLING_POLICY_SUDO_VERSION) || defined(DARLING_POLICY_RETURNING_EXEC)
#include <mach-o/loader.h>
#ifdef DARLING_POLICY_SUDO_VERSION
#include "legacy-stat.h"
_Static_assert(sizeof(((struct stat *)0)->st_ino) == 8, "inode64 stat ABI required");
#endif

static int check_recorded_file(const char *path, uid_t uid, gid_t gid, mode_t mode,
        unsigned image_kind, struct stat *identity)
{
    int file = open(path, O_RDONLY | O_CLOEXEC);
    if (file < 0)
        return replacement_failure(path);
    struct stat pathname, descriptor;
    const char *failure = NULL;
    if (stat(path, &pathname) || fstat(file, &descriptor))
        failure = "stat metadata fixture";
    else if (!same_selected_stat(&pathname, &descriptor) || pathname.st_dev != 301 ||
            !pathname.st_ino || pathname.st_mode != (S_IFREG | mode) ||
            pathname.st_uid != uid || pathname.st_gid != gid || pathname.st_size <= 0) {
        errno = EIO;
        failure = "recorded identity and ownership";
    } else if (!selected_attributes_match(path, file, &pathname))
        failure = "recorded file attributes";
#ifdef DARLING_POLICY_SUDO_VERSION
    else if (!legacy_stat_matches(path, file, pathname.st_dev, pathname.st_uid, pathname.st_gid,
                pathname.st_mode, pathname.st_nlink, pathname.st_size))
        failure = "legacy pathname and descriptor ownership";
#endif
    if (!failure && image_kind) {
        struct mach_header_64 header;
        ssize_t count = pread(file, &header, sizeof(header), 0);
        if (count < 0)
            failure = "read installed Mach-O header";
        else if (count != (ssize_t)sizeof(header) || header.magic != MH_MAGIC_64 ||
                header.cputype != CPU_TYPE_X86_64 || header.filetype != image_kind) {
            errno = ENOEXEC;
            failure = "installed Mach-O header";
        }
    }
    int saved = errno;
    if (close(file) && !failure)
        return replacement_failure("close metadata fixture");
    if (failure) {
        fprintf(stderr, "Metadata path %s\n", path);
        errno = saved;
        return replacement_failure(failure);
    }
    *identity = pathname;
    return 0;
}
#endif

#if defined(DARLING_POLICY_VISUDO_PARSER) || defined(DARLING_POLICY_SUDO_VERSION)
/* The ordinary caller must see the recorded guest metadata through both
 * names. The native backing files have different permissions. */
static int check_installed_paths(void)
{
    static const struct {
        const char *logical, *physical;
        mode_t mode;
        off_t size;
    } paths[] = {
        {"/etc/sudo.conf", "/private/etc/sudo.conf", S_IFREG | 0644, 4360},
        {"/etc/sudoers", "/private/etc/sudoers", S_IFREG | 0440, 5053},
        {"/etc/sudoers.d", "/private/etc/sudoers.d", S_IFDIR | 0750, 0},
    };
    struct stat logical, physical;
    if (check_recorded_file("/usr/lib/libSystem.B.dylib", 0, 0, 0755, MH_DYLIB, &logical) ||
            check_recorded_file("/usr/lib/dyld", 0, 0, 0755, MH_DYLINKER, &logical) ||
            check_recorded_file("/usr/lib/system/libsystem_kernel.dylib", 0, 0, 0755, MH_DYLIB, &logical) ||
            check_recorded_file("/usr/lib/libutil1.0.dylib", 0, 0, 0755, MH_DYLIB, &logical) ||
            check_recorded_file("/usr/lib/libcrypto.46.dylib", 0, 0, 0755, MH_DYLIB, &logical))
        return 1;
    for (size_t i = 0; i < sizeof(paths) / sizeof(paths[0]); ++i) {
        if (stat(paths[i].logical, &logical) || stat(paths[i].physical, &physical))
            return replacement_failure(paths[i].logical);
        if (!same_selected_stat(&logical, &physical) || logical.st_dev != 301 || !logical.st_ino ||
            logical.st_uid || logical.st_gid || logical.st_mode != paths[i].mode ||
            (S_ISREG(logical.st_mode) && logical.st_size != paths[i].size)) {
            errno = EIO;
            return replacement_failure(paths[i].physical);
        }
    }
    int fd = open("/etc/sudoers", O_RDONLY | O_CLOEXEC);
    if (fd >= 0) {
        close(fd);
        errno = EIO;
        return replacement_failure("ordinary caller opened protected file");
    }
    if (errno != EACCES)
        return replacement_failure("protected file read denial");
    errno = 0;
    if (stat("/etc/sudoers.d/absent", &logical) != -1 || errno != EACCES)
        return replacement_failure("protected directory search denial");
    return 0;
}
#endif

#ifdef DARLING_POLICY_SUDO_VERSION
#include <dlfcn.h>
#include <security/pam_appl.h>

/* The two names are authored hard links. A third file has identical bytes
 * and metadata but a distinct file identity. Never execute any of them. */
static int check_link_ownership(struct stat *original)
{
    struct stat alias, independent;
    if (check_recorded_file("/bin/task", 124, 457, 06755, 0, original) ||
            check_recorded_file("/bin/task-alias", 124, 457, 06755, 0, &alias) ||
            check_recorded_file("/bin/task-independent", 124, 457, 06755, 0, &independent))
        return 1;
    if (!same_selected_stat(original, &alias) || original->st_nlink != 2 ||
            independent.st_ino == original->st_ino || independent.st_nlink != 1) {
        errno = EIO;
        return replacement_failure("hard link and independent file identity");
    }
    return 0;
}

#include "runtime-dependencies.h"
#endif

static int ordinary_replacement_command(int closed_stderr)
{
    static const char expected[] = "Darling startup input\n";
    static const char error_marker[] = "MACH_STARTUP_STDERR\n";
    char input[sizeof(expected) - 1], token, process[64] = {0};
#ifdef DARLING_POLICY_SUDO_VERSION
    char *const arguments[] = {"/usr/bin/sudo", "-V", NULL};
    char *const environment[] = {"LC_ALL=C", NULL};
#elif defined(DARLING_POLICY_VISUDO_PARSER)
    char *const arguments[] = {"/usr/sbin/visudo", "-c", "-f", "-", NULL};
    char *const environment[] = {"LC_ALL=C", NULL};
#else
    char *const arguments[] = {"/bin/replacement",
#ifdef DARLING_POLICY_REPLACEMENT_CLOSED_STDERR
        closed_stderr ? "replacement-post-closed-stderr" :
#endif
#ifdef DARLING_POLICY_ORDINARY_USER_EXEC
        "replacement-post-user", process, NULL};
#else
        "replacement-post", process, NULL};
#endif
    char *const environment[] = {
#ifdef DARLING_POLICY_REPLACEMENT_CLOSED_STDERR
        closed_stderr ? "DARLING_REPLACEMENT_FIXTURE=ordinary-closed-stderr-v1" :
#endif
#ifdef DARLING_POLICY_ORDINARY_USER_EXEC
        "DARLING_REPLACEMENT_FIXTURE=ordinary-user-v1", NULL};
#else
        "DARLING_REPLACEMENT_FIXTURE=ordinary-v1", NULL};
#endif
#endif
#ifndef DARLING_POLICY_REPLACEMENT_CLOSED_STDERR
    (void)closed_stderr;
#endif
    if (!replacement_identity(process))
        return replacement_failure("initial identity");
    if (replacement_read(input, sizeof(input)) != 0 || memcmp(input, expected, sizeof(input)) != 0)
        return replacement_failure("initial input");
#ifdef DARLING_POLICY_ORDINARY_USER_EXEC
#ifdef DARLING_POLICY_SUDO_VERSION
    struct stat before_drop, after_drop;
    if (check_link_ownership(&before_drop))
        return 1;
#endif
    if (getgroups(0, NULL) != 0 || setgid(504) != 0 || setuid(503) != 0 || !ordinary_user_identity(process))
        return replacement_failure("ordinary user identity before exec");
#if defined(DARLING_POLICY_VISUDO_PARSER) || defined(DARLING_POLICY_SUDO_VERSION)
    if (check_installed_paths())
        return 1;
#endif
#ifdef DARLING_POLICY_VISUDO_PARSER
    /* Resolve the guest alias before exec. The parser must still be able to
     * read a relative include after the directory descriptor is closed. */
    int config_dir = open("/etc", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (config_dir < 0 || fchdir(config_dir) || close(config_dir) ||
            !selected_cwd_is("/private/etc") || access("parser-local", F_OK))
        return replacement_failure("parser working directory");
#endif
#ifdef DARLING_POLICY_SUDO_VERSION
    if (check_link_ownership(&after_drop))
        return 1;
    if (!same_selected_stat(&before_drop, &after_drop)) {
        errno = EIO;
        return replacement_failure("ownership after identity change");
    }
    if (check_policy_bundle("/usr/libexec/sudo/sudoers.so", NULL) || check_pam_service())
        return 1;
    if (!ordinary_user_identity(process))
        return replacement_failure("ordinary user identity after bundle and service load");
    struct stat image;
    if (stat(arguments[0], &image))
        return replacement_failure("ordinary version image stat");
    if (image.st_dev != 301 || !image.st_ino || image.st_uid != 501 || image.st_gid != 502 ||
        image.st_mode != (S_IFREG | 0755) || image.st_size <= 0) {
        errno = EIO;
        return replacement_failure("ordinary version image metadata");
    }
    const char *pre_marker = "MACH_USER_EXEC_PRE uid=503 gid=504 groups=0 tainted=1 input=1 metadata=1 denied=1 library=1 startup_images=5 non_setid=1 policy_bundle=1 pam_service=1 stat_abis=2 hardlinks=1";
#elif defined(DARLING_POLICY_VISUDO_PARSER)
    const char *pre_marker = "MACH_USER_EXEC_PRE uid=503 gid=504 groups=0 tainted=1 input=1 metadata=1 denied=1 library=1 startup_images=5";
#else
    const char *pre_marker = "MACH_USER_EXEC_PRE uid=503 gid=504 groups=0 tainted=1 input=1";
#endif
#else
    const char *pre_marker = "MACH_ORDINARY_EXEC_PRE ids=1 taint_clear=1 input=1";
#endif
    if (write(STDERR_FILENO, error_marker, sizeof(error_marker) - 1) != (ssize_t)(sizeof(error_marker) - 1) ||
            puts(pre_marker) < 0 || fflush(stdout) != 0)
        return replacement_failure("pre-exec marker");
    if (replacement_read(&token, 1) != 0 || token != 'E')
        return replacement_failure("pre-exec release");
#ifdef DARLING_POLICY_REPLACEMENT_CLOSED_STDERR
    if (closed_stderr) {
        if (close(STDERR_FILENO) != 0)
            return replacement_failure("close stderr before exec");
        errno = 0;
        if (fcntl(STDERR_FILENO, F_GETFD) != -1 || errno != EBADF)
            return replacement_failure("closed stderr before exec");
    }
#endif
    execve(arguments[0], arguments, environment);
    return replacement_failure("execve");
}
#endif

#ifdef DARLING_POLICY_RETURNING_EXEC
static int ordinary_replacement_returning_exec_command(void)
{
    static const char expected[] = "Darling startup input\n";
    static const char error_marker[] = "MACH_STARTUP_STDERR\n";
    const pid_t predecessor = getpid();
    struct stat streams[3];
    int descriptor_flags[3], status_flags[3];
    char input[sizeof(expected) - 1], token, process[64] = {0};
    char *const arguments[] = {"/bin/replacement", "replacement-post", process, NULL};
    char *const environment[] = {"DARLING_REPLACEMENT_FIXTURE=ordinary-v1", NULL};
    if (predecessor <= 0 || !replacement_identity(process))
        return replacement_failure("returning-exec initial identity");
    if (replacement_read(input, sizeof(input)) != 0 || memcmp(input, expected, sizeof(input)) != 0)
        return replacement_failure("returning-exec initial input");
    /* Compare the installed pair against the distinct synthetic owner. */
    struct stat control, library, example;
    if (check_recorded_file("/private/config", 999, 888, 0, 0, &control) ||
            check_recorded_file("/usr/lib/libSystem.B.dylib", 0, 0, 0755, 0, &library) ||
            check_recorded_file("/etc/sudo.conf", 0, 0, 0644, 0, &example))
        return 1;
    if (library.st_ino == control.st_ino || example.st_ino == control.st_ino ||
            library.st_ino == example.st_ino) {
        errno = EIO;
        return replacement_failure("returning-exec distinct installed file");
    }
    for (int descriptor = 0; descriptor < 3; ++descriptor) {
        descriptor_flags[descriptor] = fcntl(descriptor, F_GETFD);
        status_flags[descriptor] = fcntl(descriptor, F_GETFL);
        if (fstat(descriptor, &streams[descriptor]) != 0 || !S_ISFIFO(streams[descriptor].st_mode) ||
                descriptor_flags[descriptor] != 0 || status_flags[descriptor] < 0 ||
                (status_flags[descriptor] & O_ACCMODE) != (descriptor == STDIN_FILENO ? O_RDONLY : O_WRONLY))
            return replacement_failure("returning-exec initial standard streams");
    }
    if (write(STDERR_FILENO, error_marker, sizeof(error_marker) - 1) != (ssize_t)(sizeof(error_marker) - 1) ||
            puts("MACH_ORDINARY_EXEC_PRE ids=1 taint_clear=1 input=1") < 0 || fflush(stdout) != 0)
        return replacement_failure("returning-exec pre-exec marker");
    if (replacement_read(&token, 1) != 0 || token != 'E')
        return replacement_failure("returning-exec pre-exec release");

    /* Keep the real managed target and argument pointers through preparation.
     * The native observer must independently establish E2BIG after Bind; this
     * guest result alone does not qualify the cancellation transaction. An
     * unavailable limit or allocation fails instead of simulating an error. */
    const long limit = sysconf(_SC_ARG_MAX);
    if (limit <= 0 || limit > 8 * 1024 * 1024)
        return replacement_failure("returning-exec argument limit");
    const size_t argument_length = (size_t)limit + 1;
    char *payload = malloc(argument_length + 1);
    if (!payload)
        return replacement_failure("returning-exec argument allocation");
    memset(payload, 'x', argument_length);
    payload[argument_length] = '\0';
    char *const oversized_arguments[] = {arguments[0], arguments[1], process, payload, NULL};
    errno = 0;
    const int result = execve(arguments[0], oversized_arguments, environment);
    const int failed = errno;
    free(payload);
    if (result != -1 || failed != E2BIG) {
        errno = failed;
        return replacement_failure("returning-exec error result");
    }
    if (getpid() != predecessor || !replacement_identity(process))
        return replacement_failure("returning-exec predecessor identity");
    for (int descriptor = 0; descriptor < 3; ++descriptor) {
        struct stat state;
        if (fstat(descriptor, &state) != 0 || state.st_dev != streams[descriptor].st_dev ||
                state.st_ino != streams[descriptor].st_ino || state.st_mode != streams[descriptor].st_mode ||
                fcntl(descriptor, F_GETFD) != descriptor_flags[descriptor] ||
                fcntl(descriptor, F_GETFL) != status_flags[descriptor])
            return replacement_failure("returning-exec predecessor standard streams");
    }
    /* A returning exec must retain the same filesystem view. Reopen the
     * example by its physical name to exercise the installed /etc alias. */
    struct stat current;
    if (check_recorded_file("/usr/lib/libSystem.B.dylib", 0, 0, 0755, 0, &current))
        return 1;
    if (!same_selected_stat(&library, &current)) {
        errno = EIO;
        return replacement_failure("returning-exec installed library changed");
    }
    if (check_recorded_file("/private/etc/sudo.conf", 0, 0, 0644, 0, &current))
        return 1;
    if (!same_selected_stat(&example, &current)) {
        errno = EIO;
        return replacement_failure("returning-exec installed example changed");
    }
    if (puts("MACH_ORDINARY_EXEC_RETURN errno=E2BIG same_pid=1 ids=1 taint_clear=1 streams=1") < 0 ||
            fflush(stdout) != 0)
        return replacement_failure("returning-exec post-error marker");
    if (replacement_read(&token, 1) != 0 || token != 'R')
        return replacement_failure("returning-exec retry release");
    execve(arguments[0], arguments, environment);
    return replacement_failure("returning-exec retry execve");
}
#endif

#if defined(DARLING_POLICY_REPLACEMENT_TARGET) && !defined(DARLING_POLICY_SELECTED_CHILD_EXEC)
static int ordinary_replacement_post(int argc, char **argv)
{
    char process[64] = {0}, token;
#ifdef DARLING_POLICY_ORDINARY_USER_EXEC
    const char *mode = "replacement-post-user", *expected_environment = "ordinary-user-v1";
    const char *post_marker = "MACH_USER_EXEC_POST same_pid=1 argv=1 environment=1 uid=503 gid=504 groups=0 tainted=1";
    int identity = ordinary_user_identity(process);
#else
    int identity = replacement_identity(process);
    const char *mode = "replacement-post", *expected_environment = "ordinary-v1";
    const char *post_marker = "MACH_ORDINARY_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 taint_clear=1";
#ifdef DARLING_POLICY_REPLACEMENT_CLOSED_STDERR
    const int closed_stderr = argc == 3 && strcmp(argv[1], "replacement-post-closed-stderr") == 0;
    if (closed_stderr) {
        mode = "replacement-post-closed-stderr";
        expected_environment = "ordinary-closed-stderr-v1";
        post_marker = "MACH_ORDINARY_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 taint_clear=1 stderr_closed=1";
    }
#endif
#endif
    const char *environment = getenv("DARLING_REPLACEMENT_FIXTURE");
    if (argc != 3 || strcmp(argv[0], "/bin/replacement") != 0 || strcmp(argv[1], mode) != 0 ||
            strcmp(argv[2], process) != 0 ||
            !environment || strcmp(environment, expected_environment) != 0 || !identity)
        return replacement_failure("post-exec arguments, environment or identity");
    for (int descriptor = 0; descriptor < 3; ++descriptor) {
        struct stat state;
#ifdef DARLING_POLICY_REPLACEMENT_CLOSED_STDERR
        if (closed_stderr && descriptor == STDERR_FILENO) {
            errno = 0;
            if (fstat(descriptor, &state) != -1 || errno != EBADF)
                return replacement_failure("closed stderr after exec");
            errno = 0;
            if (fcntl(descriptor, F_GETFD) != -1 || errno != EBADF)
                return replacement_failure("closed stderr flags after exec");
            continue;
        }
#endif
        if (fstat(descriptor, &state) != 0 || !S_ISFIFO(state.st_mode) || fcntl(descriptor, F_GETFD) != 0)
            return replacement_failure("inherited standard streams");
    }
    if (puts(post_marker) < 0 || fflush(stdout) != 0)
        return replacement_failure("post-exec marker");
    if (replacement_read(&token, 1) != 0 || token != 'X' || read(STDIN_FILENO, &token, 1) != 0)
        return replacement_failure("post-exec release and EOF");
    if (puts("MACH_ORDINARY_EXEC_DONE stdin_eof=1") < 0 || fflush(stdout) != 0)
        return replacement_failure("completion marker");
    return 0;
}
#endif

#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
/* Unlike the ordinary replacement, this caller ran the permission checks.
 * Restoring equal IDs does not erase that history at fork or ordinary exec. */
static const char *selected_child_identity_error(void)
{
    if (getuid() != 0 || geteuid() != 0) return "restored user IDs";
    if (getgid() != 0 || getegid() != 0) return "restored group IDs";
    if (getgroups(0, NULL) != 0) return "restored supplementary groups";
    if (issetugid() != 1) return "credential change history";
    return NULL;
}
#endif

#if defined(DARLING_POLICY_REPLACEMENT_TARGET) && defined(DARLING_POLICY_SELECTED_CHILD_EXEC)
static int selected_child_replacement_post(int argc, char **argv)
{
    char process[32];
    const char *environment = getenv("DARLING_REPLACEMENT_FIXTURE");
    int length = snprintf(process, sizeof(process), "%ld", (long)getpid());
    if (argc != 3 || strcmp(argv[0], "/bin/replacement") != 0 ||
            strcmp(argv[1], "selected-child-post") != 0)
        return replacement_failure("selected child post-exec arguments");
    if (length <= 0 || (size_t)length >= sizeof(process) || strcmp(argv[2], process) != 0)
        return replacement_failure("selected child post-exec PID");
    if (!environment || strcmp(environment, "selected-child-v1") != 0)
        return replacement_failure("selected child post-exec environment");
    const char *identity_error = selected_child_identity_error();
    if (identity_error) return replacement_failure(identity_error);
    for (int descriptor = 0; descriptor < 3; ++descriptor) {
        struct stat state;
        if (fstat(descriptor, &state) != 0 || !S_ISFIFO(state.st_mode) ||
                fcntl(descriptor, F_GETFD) != 0)
            return replacement_failure("selected child inherited standard streams");
    }
    char token;
    if (read(STDIN_FILENO, &token, 1) != 0)
        return replacement_failure("selected child inherited stdin EOF");
    if (puts("MACH_SELECTED_CHILD_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 groups=0 tainted=1 streams=1") < 0 ||
            fflush(stdout) != 0)
        return replacement_failure("selected child post-exec marker");
    return 0;
}
#endif
#if defined(DARLING_POLICY_SELECTED_FORK) && !defined(DARLING_POLICY_REPLACEMENT_TARGET)
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
static volatile sig_atomic_t selected_child_released;

static void selected_child_release_handler(int signal_number)
{
    if (signal_number == SIGUSR1) selected_child_released = 1;
}
#endif
static int selected_fork_command(void)
{
    char parent_cwd[1024], child_cwd[1024];
    struct stat before, after;
    int fd = -1, status = 0;
    pid_t child = -1;
    const char *failure = NULL;
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    struct sigaction release_action = {0}, old_action;
    sigset_t release_set, old_mask, wait_mask;
    int release_armed = 0;
    failure = selected_child_identity_error();
    if (failure) goto done;
#endif
    if (!getcwd(parent_cwd, sizeof(parent_cwd))) { failure = "getcwd before fork"; goto done; }
    fd = open("/data/read-witness", O_RDONLY);
    if (fd < 0) { failure = "open inherited regular file"; goto done; }
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    if (fd < 3) { failure = "regular file reused a standard stream"; goto done; }
#endif
    if (lseek(fd, 0, SEEK_SET) != 0 || fstat(fd, &before) != 0) {
        failure = "prepare inherited regular file"; goto done;
    }
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    if (sigemptyset(&release_set) != 0 || sigaddset(&release_set, SIGUSR1) != 0 ||
            sigprocmask(SIG_BLOCK, &release_set, &old_mask) != 0) {
        failure = "block selected child release before fork"; goto done;
    }
    release_action.sa_handler = selected_child_release_handler;
    if (sigemptyset(&release_action.sa_mask) != 0 ||
            sigaction(SIGUSR1, &release_action, &old_action) != 0) {
        sigprocmask(SIG_SETMASK, &old_mask, NULL);
        failure = "arm selected child release before fork"; goto done;
    }
    release_armed = 1;
#endif
    child = fork();
    if (child < 0) { failure = "fork"; goto done; }
    if (child == 0) {
        char first = 0;
        int stage = 0;
        errno = 0;
        char *child_cwd_result = getcwd(child_cwd, sizeof(child_cwd));
        int child_cwd_errno = errno;
        if (!child_cwd_result || strcmp(child_cwd, parent_cwd) != 0) {
            fprintf(stderr, "selected fork cwd detail: result=%d errno=%d parent=%s child=%s\n",
                child_cwd_result != NULL, child_cwd_errno, parent_cwd,
                child_cwd_result ? child_cwd : "(unavailable)");
            /* _exit need not flush a child's stdio. Reaping still carries the result. */
            stage = child_cwd_result ? 2 : 32 + (child_cwd_errno > 0 && child_cwd_errno < 128 ? child_cwd_errno : 0);
        }
        else if (read(fd, &first, 1) != 1 || first != 3)
            stage = 3;
        else if (fstat(fd, &after) != 0)
            stage = 4;
        else if (before.st_dev != after.st_dev || before.st_ino != after.st_ino ||
                before.st_size != after.st_size || before.st_mode != after.st_mode ||
                before.st_uid != after.st_uid || before.st_gid != after.st_gid)
            stage = 5;
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
        if (stage == 0 && (failure = selected_child_identity_error()) != NULL) {
            fprintf(stderr, "FAIL selected child before exec: %s\n", failure);
            stage = 8;
        }
        if (stage == 0) {
            char process[32];
            char *const environment[] = {"DARLING_REPLACEMENT_FIXTURE=selected-child-v1", NULL};
            int length = snprintf(process, sizeof(process), "%ld", (long)getpid());
            char *const arguments[] = {"/bin/replacement", "selected-child-post", process, NULL};
            if (length <= 0 || (size_t)length >= sizeof(process) ||
                    puts("MACH_SELECTED_CHILD_EXEC_READY cwd=1 offset=1 metadata=1") < 0 ||
                    fflush(stdout) != 0)
                stage = 6;
            else {
                wait_mask = old_mask;
                if (sigdelset(&wait_mask, SIGUSR1) != 0) stage = 6;
                while (stage == 0 && !selected_child_released) {
                    errno = 0;
                    if (sigsuspend(&wait_mask) != -1 || errno != EINTR) stage = 6;
                }
                if (stage == 0 && (sigprocmask(SIG_SETMASK, &old_mask, NULL) != 0 ||
                        sigaction(SIGUSR1, &old_action, NULL) != 0)) stage = 6;
                if (stage == 0) {
                    execve(arguments[0], arguments, environment);
                    stage = errno > 0 && errno < 150 ? 100 + errno : 250;
                }
            }
        }
#endif
        _exit(stage);
    }
    pid_t reaped = waitpid(child, &status, 0);
    off_t offset = lseek(fd, 0, SEEK_CUR);
    if (reaped != child || !WIFEXITED(status) || WEXITSTATUS(status) != 0 || offset != 1) {
        fprintf(stderr, "selected fork child detail: reaped=%ld status=%d exit=%d offset=%ld parent_cwd=%s\n",
            (long)reaped, status, WIFEXITED(status) ? WEXITSTATUS(status) : -1, (long)offset, parent_cwd);
        failure = "child inheritance";
    }
done:
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    if (release_armed) {
        int action_result = sigaction(SIGUSR1, &old_action, NULL);
        int mask_result = sigprocmask(SIG_SETMASK, &old_mask, NULL);
        if ((action_result != 0 || mask_result != 0) && !failure)
            failure = "restore selected fork signal state";
    }
#endif
    if (fd >= 0 && close(fd) != 0 && !failure) failure = "close inherited file";
    if (failure) {
        fprintf(stderr, "FAIL selected fork: %s (errno=%d)\n", failure, errno);
        return 1;
    }
#ifdef DARLING_POLICY_SELECTED_CHILD_EXEC
    puts("MACH_SELECTED_CHILD_EXEC_DONE child=1 cwd=1 offset=1 metadata=1");
#else
    puts("MACH_SELECTED_FORK_DONE child=1 cwd=1 offset=1 metadata=1");
#endif
    return fflush(stdout) == 0 ? 0 : 1;
}
#endif

int main(int argc, char **argv)
{
#if defined(DARLING_POLICY_REPLACEMENT_TARGET) && defined(DARLING_POLICY_SELECTED_CHILD_EXEC)
    return selected_child_replacement_post(argc, argv);
#endif
#if defined(DARLING_POLICY_REPLACEMENT_TARGET) && !defined(DARLING_POLICY_SELECTED_CHILD_EXEC)
    return ordinary_replacement_post(argc, argv);
#endif
#ifdef DARLING_POLICY_RETURNING_EXEC
    if (argc == 2 && strcmp(argv[1], "caller-ordinary-replacement-returning-exec") == 0)
        return ordinary_replacement_returning_exec_command();
#endif
#ifdef DARLING_POLICY_ORDINARY_REPLACEMENT
#ifdef DARLING_POLICY_SUDO_VERSION
    if (argc == 2 && strcmp(argv[1], "caller-sudo-version") == 0)
#elif defined(DARLING_POLICY_VISUDO_PARSER)
    if (argc == 2 && strcmp(argv[1], "caller-visudo-parser") == 0)
#elif defined(DARLING_POLICY_ORDINARY_USER_EXEC)
    if (argc == 2 && strcmp(argv[1], "caller-ordinary-user-exec") == 0)
#else
    if (argc == 2 && strcmp(argv[1], "caller-ordinary-replacement") == 0)
#endif
        return ordinary_replacement_command(0);
#ifdef DARLING_POLICY_REPLACEMENT_CLOSED_STDERR
    if (argc == 2 && strcmp(argv[1], "caller-ordinary-replacement-closed-stderr") == 0)
        return ordinary_replacement_command(1);
#endif
#endif
    int memory = 0;
#ifdef DARLING_POLICY_MACH_VM
    memory = argc == 2 && strcmp(argv[1], "caller-memory") == 0;
#endif
#ifdef DARLING_POLICY_STARTUP_PIPE_STREAMS
    int streams = argc == 2 && strcmp(argv[1], "caller-streams") == 0;
#ifdef DARLING_POLICY_PUBLIC_FILE_READ
    int files = argc == 2 && strcmp(argv[1], "caller-files") == 0;
#ifdef DARLING_POLICY_PUBLIC_DIRECTORY
#ifdef DARLING_POLICY_PUBLIC_ENUMERATION
#ifdef DARLING_POLICY_PUBLIC_PATH_QUERIES
    const int path_queries = argc == 2 && strcmp(argv[1], "caller-path-queries") == 0;
#else
    const int path_queries = 0;
#endif
    const int enumeration = (argc == 2 && strcmp(argv[1], "caller-enumeration") == 0) || path_queries;
    const int directories = (argc == 2 && strcmp(argv[1], "caller-directories") == 0) || enumeration;
#else
    const int directories = argc == 2 && strcmp(argv[1], "caller-directories") == 0;
#endif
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
#ifdef DARLING_POLICY_PUBLIC_ENUMERATION
        if (!result && enumeration) result = enumeration_command();
#endif
#ifdef DARLING_POLICY_PAM_STAT_FIXTURE
        if (!result && enumeration) result = pam_stat_command();
#endif
#ifdef DARLING_POLICY_PUBLIC_PATH_QUERIES
        if (!result && path_queries) result = path_query_command();
#ifdef DARLING_POLICY_DISK_IMAGE_PARSER
        if (!result && path_queries) result = darling_selected_disk_parser();
#endif
#ifdef DARLING_POLICY_SELECTED_FORK
        if (!result && path_queries) result = selected_fork_command();
#endif
#endif
        return result;
    }
#endif
    return 0;
}
