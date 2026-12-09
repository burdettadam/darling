/* A disposable policy-test command; it never changes its own identity. */
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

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

cleanup:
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
    /* Directory descriptors and public file data are not admitted by this
     * profile. They must refuse rather than inspect the stale native cwd. */
    char native_cwd[256];
    errno = 0;
    if (getcwd(native_cwd, sizeof(native_cwd)) != NULL || errno != EOPNOTSUPP) {
        fputs("FAIL exported Mach-O unsupported getcwd refusal\n", stderr);
        return 1;
    }
    errno = 0;
    int native_file = open("config", O_RDONLY);
    if (native_file >= 0) close(native_file);
    if (native_file != -1 || errno != EOPNOTSUPP) {
        fputs("FAIL exported Mach-O unsupported open refusal\n", stderr);
        return 1;
    }
    if (chdir("..") || stat("private/config", &again) ||
        again.st_dev != regular.st_dev || again.st_ino != regular.st_ino || chdir("/")) {
        fputs("FAIL exported Mach-O relative parent chdir\n", stderr);
        return 1;
    }
    puts("MACH_READONLY_STAT device=301 uid=999 gid=888 size=42 generation=57 identity_stable=1 birth_absent=1 guard_fault=1 short_copy=1 legacy_parity=1 alias_survives_close=1 dispatch=1 invalid_fd=1 native_pipe=1 native_alias=1 native_refusals=1 path_stat=1 typed_path_stat=1 path_stat_dispatch=1 cwd_path_stat=1");
    return fflush(stdout) == 0 ? 0 : 1;
}
#endif

int main(int argc, char **argv)
{
    int memory = 0;
#ifdef DARLING_POLICY_MACH_VM
    memory = argc == 2 && strcmp(argv[1], "caller-memory") == 0;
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
        return result;
    }
#endif
    return 0;
}
