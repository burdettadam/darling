/* SPDX-License-Identifier: GPL-3.0-or-later
 * Actual XNU sys_execve/helpers with controlled RPC, vchroot, errno and native
 * exec boundaries. Image reads, cancellation pipes and descriptor flags use
 * native objects. Only the kernel retry control executes this test binary
 * again. No guest launch or credential commit is run.
 */
#define _GNU_SOURCE
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef DARLING_TEST_EXEC_ERROR_SOCKET
#include <sys/socket.h>
#endif
#include <sys/syscall.h>
#include <sys/stat.h>
#include <unistd.h>
#include <linux_premigration/vchroot_expand.h>
#include <conversion/fcntl/fcntl.h>
#include <conversion/duct_errno.h>
#include <darlingserver/exec-transition.h>
#include <darlingserver/exec-startup.h>
#if XNU_EXEC_CLASSIC
#include <xnu_syscall/bsd/impl/process/execve_classic.h>
#endif
#if XNU_EXEC_AFFINITY
#include <xnu_syscall/bsd/helper/misc/binpref.h>
#endif

/* Public image magic values; this is classification data, not executable code. */
#define MH_MAGIC 0xfeedfaceu
#define MH_CIGAM 0xcefaedfeu
#define MH_MAGIC_64 0xfeedfacfu
#define MH_CIGAM_64 0xcffaedfeu
#define FAT_MAGIC 0xcafebabeu
#define FAT_CIGAM 0xbebafecau
#define BSD_O_RDONLY O_RDONLY
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
#define RETRY_LOADER_PATH "/runtime/usr/libexec/darling/mldr"
#define RETRY_LOADER_ARG RETRY_LOADER_PATH "!/guest/program"
#else
#define RETRY_LOADER_PATH "/runtime/mldr"
#define RETRY_LOADER_ARG RETRY_LOADER_PATH "!/mapped/guest/program"
#endif
#define LINUX_O_CLOEXEC O_CLOEXEC
#define LINUX_AT_FDCWD AT_FDCWD
#define SIGNAL_SIGEXC_SUSPEND 35
#define SIGNAL_S2C 36
#define SIGNAL_RESTARTABLE_SYNC (SIGNAL_SIGEXC_SUSPEND + 2)
typedef uint64_t linux_sigset_t;
static const linux_sigset_t exec_mask = (UINT64_C(1) << (SIGNAL_SIGEXC_SUSPEND - 1)) |
    (UINT64_C(1) << (SIGNAL_S2C - 1)) |
    (UINT64_C(1) << (SIGNAL_RESTARTABLE_SYNC - 1));
static const linux_sigset_t retry_mask = (UINT64_C(1) << (SIGNAL_S2C - 1)) |
    (UINT64_C(1) << (SIGUSR1 - 1));
struct linux_sockaddr_un { unsigned short sun_family; char sun_path[108]; };

enum descriptor_kind { IMAGE, PIPE_READ, PIPE_WRITE, LIFETIME_HANDOFF, ENVIRONMENT };
struct descriptor { int fd; enum descriptor_kind kind; bool open; };
static struct descriptor owned[16];
static unsigned owned_count;
static int fixture_image = -1, fixture_lifetime[2] = {-1, -1}, server_read = -1;
static int server_image = -1, reused_descriptor = -1;
static char fixture_path[4096], retired_path[4096];
static struct stat fixture_identity;
static unsigned checks, failures;
#define CHECK(condition, description) do { \
    bool ok = (condition); ++checks; \
    printf("%s %s\n", ok ? "PASS" : "FAIL", description); \
    if (!ok) ++failures; \
} while (0)

static struct {
    uint32_t version;
    uint64_t path_length, identity, attempt;
    int path_error, expand_error, expand_error_at, open_error, read_error;
    int pipe_error, checkout_error, exec_error, cancel_error;
    int cancel_rpc_error;
    uint64_t cancelled_identity, cancelled_attempt;
    unsigned cancel_rpc_calls;
    bool cancel_rpc_after_cleanup, cancel_rpc_without_exec_signal_block;
    int image_getfd_error, image_setfd_error, classified_fd, checkout_image_fd, opened_image_fd;
    int carrier_relocation_error;
    enum descriptor_kind carrier_relocation_kind;
    bool carrier_relocation_interrupt;
    int signal_block_error, signal_restore_error, lifetime_getfd_error, lifetime_dup_error;
    int lifetime_duplicate, lifetime_at_exec, lifetime_original_flags_at_exec;
    unsigned image_getfd_calls, image_setfd_calls;
    unsigned lifetime_getfd_calls, lifetime_dup_calls, signal_restore_calls;
    bool replace_image_after_read, replaced_image, reuse_image_on_close;
    bool image_open_at_exec, image_inheritable_at_exec, image_same_at_exec;
    bool nofile;
    bool affinity;
    unsigned affinity_calls;
    unsigned path_calls, expand_calls, open_calls, read_calls, pipe_calls;
    unsigned checkout_calls, exec_calls, cancel_calls, block_calls, unblock_calls;
    bool kernel_retry;
    unsigned xtrace_calls, conversion_calls, bad_close_calls;
    bool checkout_managed, pipe_cloexec, read_closed_at_exec, writer_cloexec_at_exec;
    bool lifetime_open_at_exec, lifetime_inheritable_at_exec, lifetime_same_at_exec;
    bool stdin_closed_at_checkout, stdin_closed_at_exec;
    uint64_t signal_mask, initial_signal_mask, signal_mask_at_exec;
    char exec_path[4096];
    char argv[16][512], env[24][512];
    unsigned argc, envc;
} observed;

static void setup_failure(const char* message) {
    fprintf(stderr, "FAIL setup: %s: %s\n", message, strerror(errno));
    exit(2);
}

#if defined(DARLING_TEST_OBSERVED_RETRY) || defined(DARLING_TEST_SUDO_MONITOR)
// Keep normal assertions on stdout. The native observer uses stderr after
// startup. The sudo monitor supplies a full-duplex socket on stdin.
static void observer_gate(int fd, char stage, char release) {
    char command;
    if (write(fd, &stage, 1) != 1 || read(STDIN_FILENO, &command, 1) != 1 || command != release)
        setup_failure("native observer gate");
}
#endif

static void track(int fd, enum descriptor_kind kind) {
    if (fd < 0 || owned_count == sizeof(owned) / sizeof(owned[0])) setup_failure("track descriptor");
    owned[owned_count++] = (struct descriptor){fd, kind, true};
}

static linux_sigset_t native_mask(void) {
    linux_sigset_t mask;
    if (syscall(__NR_rt_sigprocmask, SIG_BLOCK, NULL, &mask, sizeof(mask)) != 0)
        setup_failure("read kernel signal mask");
    return mask;
}

static linux_sigset_t current_mask(void) {
    return observed.kernel_retry ? native_mask() : observed.signal_mask;
}

static struct descriptor* active(int fd) {
    for (unsigned i = owned_count; i > 0; --i)
        if (owned[i - 1].open && owned[i - 1].fd == fd) return &owned[i - 1];
    return NULL;
}

static unsigned active_count(void) {
    unsigned count = 0;
    for (unsigned i = 0; i < owned_count; ++i) count += owned[i].open;
    return count;
}

static void cleanup_case(void) {
    for (unsigned i = 0; i < owned_count; ++i) {
        if (owned[i].open) {
            close(owned[i].fd);
            owned[i].open = false;
        }
    }
    if (server_read >= 0) close(server_read);
    server_read = -1;
    if (server_image >= 0) close(server_image);
    server_image = -1;
    if (reused_descriptor >= 0) close(reused_descriptor);
    reused_descriptor = -1;
    for (unsigned i = 0; i < 2; ++i) {
        if (fixture_lifetime[i] >= 0) close(fixture_lifetime[i]);
        fixture_lifetime[i] = -1;
    }
    owned_count = 0;
}

static void reset_image(const void* bytes, size_t length) {
    cleanup_case();
    memset(&observed, 0, sizeof(observed));
    observed.classified_fd = observed.checkout_image_fd = -1;
    observed.lifetime_duplicate = observed.lifetime_at_exec = -1;
    observed.version = DSERVER_EXEC_PROTOCOL_VERSION;
    observed.path_length = strlen(RETRY_LOADER_PATH);
    observed.identity = UINT64_C(9385764210123456789);
    observed.attempt = UINT64_C(17293822569102704641);
    observed.exec_error = EACCES;
    if (fixture_image >= 0) close(fixture_image);
    if (unlink(fixture_path) != 0 && errno != ENOENT) setup_failure("remove prior image pathname");
    if (unlink(retired_path) != 0 && errno != ENOENT) setup_failure("remove retired image pathname");
    fixture_image = open(fixture_path, O_CREAT | O_EXCL | O_RDWR | O_CLOEXEC, 0600);
    if (fixture_image < 0) setup_failure("create private classification image");
    if (ftruncate(fixture_image, 0) != 0 || pwrite(fixture_image, bytes, length, 0) != (ssize_t)length ||
        lseek(fixture_image, 0, SEEK_SET) != 0) setup_failure("prepare classification image");
    if (fstat(fixture_image, &fixture_identity) != 0) setup_failure("record classification image identity");
}

static bool original_image(int fd) {
    struct stat current;
    unsigned char original[32], actual[32];
    ssize_t wanted = pread(fixture_image, original, sizeof(original), 0);
    ssize_t got = pread(fd, actual, sizeof(actual), 0);
    return fstat(fd, &current) == 0 && current.st_dev == fixture_identity.st_dev &&
        current.st_ino == fixture_identity.st_ino && current.st_size == fixture_identity.st_size &&
        wanted >= 0 && got == wanted && memcmp(actual, original, (size_t)wanted) == 0;
}

static void reset_macho(void) {
    const uint32_t words[4] = {MH_MAGIC_64, 0, 0, 0};
    reset_image(words, sizeof(words));
}

/* A deliberately distinguishable conversion boundary. These controls assert
 * that the caller routes negative Linux errors through it; they do not test
 * Darwin errno numbers or the separate real conversion implementation. */
static int errno_linux_to_bsd(int error) {
    ++observed.conversion_calls;
    return error < 0 ? error - 1000 : error;
}

static int get_perthread_wd(void) { return AT_FDCWD; }
static bool host_platform_is_android(void) { return false; }
#if XNU_EXEC_CLASSIC
/* Ordinary executable controls close the external classic-file classifier.
 * LaunchCFM execution and resource-fork classification are outside this fixture. */
int execve_classic_candidate(const uint8_t* head, long length) {
    (void)head; (void)length;
    return 0;
}
int execve_classic_app(int fd, int dfd, const char* path, const char* guest_path,
    const uint8_t* head, long length) {
    (void)fd; (void)dfd; (void)path; (void)guest_path; (void)head; (void)length;
    setup_failure("closed classic classifier reached unexpectedly");
    return 0;
}
#endif
#if XNU_EXEC_AFFINITY
int exec_affinity_prefs(cpu_type_t prefs[BINPREF_COUNT]) {
    ++observed.affinity_calls;
    if (!observed.affinity) return 0;
    prefs[0] = 0x01000007;
    prefs[1] = -1;
    prefs[2] = prefs[3] = 0;
    return 1;
}
#endif
static int __dserver_get_process_lifetime_pipe(void) { return fixture_lifetime[1]; }
static int nofile_limit_exec_env(char* output, unsigned long capacity) {
    if (!observed.nofile) return 0;
    return snprintf(output, capacity, "__mldr_nofile=128,256") > 0;
}
static void __simple_kprintf(const char* format, ...) { (void)format; }
#define __simple_snprintf snprintf

int vchroot_expand(struct vchroot_expand_args* args) {
    ++observed.expand_calls;
    if (observed.expand_error && (!observed.expand_error_at || observed.expand_error_at == (int)observed.expand_calls))
        return -observed.expand_error;
    char expanded[sizeof(args->path)];
    if (snprintf(expanded, sizeof(expanded), "/mapped%s", args->path) >= (int)sizeof(expanded)) return -ENAMETOOLONG;
    strcpy(args->path, expanded);
    return 0;
}

static int sys_open_nocancel(const char* path, int flags, int mode) {
    (void)path; (void)mode;
    ++observed.open_calls;
    if (flags != BSD_O_RDONLY) setup_failure("unexpected classification open flags");
    if (observed.open_error) return -observed.open_error;
    // Map the guest filename to fixed private data, while retaining a real
    // read-only open. Start CLOEXEC to require the actual handoff to clear it.
    int fd = open(fixture_path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) setup_failure("open classification image");
    observed.classified_fd = fd;
    observed.opened_image_fd = fd;
    track(fd, IMAGE);
    return fd;
}

static int sys_read_nocancel(int fd, void* output, size_t capacity) {
    ++observed.read_calls;
    if (observed.read_error) return -observed.read_error;
    ssize_t length = read(fd, output, capacity);
    if (length >= 0 && observed.replace_image_after_read) {
        static const char replacement[] = "replacement-path-data";
        if (rename(fixture_path, retired_path) != 0) setup_failure("rename opened image");
        int replacement_fd = open(fixture_path, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
        if (replacement_fd < 0 || write(replacement_fd, replacement, sizeof(replacement)) != (ssize_t)sizeof(replacement))
            setup_failure("replace image pathname");
        close(replacement_fd);
        if (unlink(retired_path) != 0) setup_failure("unlink original image");
        observed.replaced_image = true;
    }
    return length < 0 ? -errno : (int)length;
}

static int close_internal(int fd) {
    struct descriptor* item = active(fd);
    if (!item) { ++observed.bad_close_calls; return -EBADF; }
    item->open = false;
    int result = close(fd) == 0 ? 0 : -errno;
    if (result == 0 && item->kind == IMAGE && observed.reuse_image_on_close) {
        reused_descriptor = open("/dev/null", O_RDONLY | O_CLOEXEC);
        if (reused_descriptor != fd) setup_failure("reuse closed image descriptor number");
    }
    return result;
}

static int sys_write_nocancel(int fd, const void* data, size_t length) {
    ++observed.cancel_calls;
    struct descriptor* item = active(fd);
    if (!item || item->kind != PIPE_WRITE || length != 1 || *(const unsigned char*)data != 1)
        setup_failure("invalid cancellation operation");
    if (observed.cancel_error) return -observed.cancel_error;
    ssize_t written = write(fd, data, length);
    return written < 0 ? -errno : (int)written;
}

static struct linux_sockaddr_un* dserver_rpc_hooks_get_server_address(void) {
    static struct linux_sockaddr_un address = {.sun_path = "/private/darling.sock"};
    return &address;
}

static int dserver_rpc_mldr_path(char* output, size_t capacity, uint64_t* length
#if XNU_EXEC_PROTOCOL
    , uint32_t* version
#endif
) {
    ++observed.path_calls;
    if (observed.path_error) return -observed.path_error;
    if (snprintf(output, capacity, RETRY_LOADER_PATH) >= (int)capacity) setup_failure("loader path capacity");
    *length = observed.path_length;
#if XNU_EXEC_PROTOCOL
    *version = observed.version;
#endif
    return 0;
}

static int dserver_rpc_checkout(int read_fd, bool managed
#if XNU_EXEC_PROTOCOL >= 2
    , int image_fd
#endif
#if XNU_EXEC_PROTOCOL
    , uint64_t* attempt, uint64_t* identity
#endif
) {
    ++observed.checkout_calls;
    observed.checkout_managed = managed;
    observed.stdin_closed_at_checkout = fcntl(STDIN_FILENO, F_GETFD) < 0 && errno == EBADF;
#if XNU_EXEC_PROTOCOL >= 2
    observed.checkout_image_fd = image_fd;
    if (image_fd >= 0) {
        // These references belong to a separate server in production. The
        // in-process fixture must not occupy the caller's closed standard slots.
        server_image = fcntl(image_fd, F_DUPFD_CLOEXEC, 3);
        if (server_image < 0) setup_failure("retain server image reference");
    }
#endif
    struct descriptor* item = active(read_fd);
    if (!item || item->kind != PIPE_READ) setup_failure("checkout listener descriptor");
    server_read = fcntl(read_fd, F_DUPFD_CLOEXEC, 3);
    if (server_read < 0 || fcntl(server_read, F_SETFL, O_NONBLOCK) < 0) setup_failure("retain server listener");
#if XNU_EXEC_PROTOCOL
    *attempt = observed.attempt;
    *identity = observed.identity;
#endif
    return observed.checkout_error ? -observed.checkout_error : 0;
}

static int dserver_rpc_selected_spawn_exec_checkout(int pipe_fd, int image_fd,
    int32_t policy, uint64_t ticket, void* requirement, uint64_t size,
    uint64_t* attempt, uint64_t* identity, uint64_t* generation) {
    (void)pipe_fd; (void)image_fd; (void)policy; (void)ticket;
    (void)requirement; (void)size; (void)attempt; (void)identity; (void)generation;
    setup_failure("unexpected selected spawn options checkout");
    return -ENOTSUP;
}

static int dserver_rpc_spawn_exec_checkout(int pipe_fd, int32_t policy,
    uint64_t ticket, void* requirement, uint64_t size,
#if XNU_EXEC_DISCLAIM
    bool disclaim,
#endif
    uint64_t* generation,
    uint64_t* attempt, uint64_t* identity) {
    (void)pipe_fd; (void)policy; (void)ticket; (void)requirement;
    (void)size; (void)generation; (void)attempt; (void)identity;
    setup_failure("unexpected ordinary spawn options checkout");
    return -ENOTSUP;
}

static int dserver_rpc_spawn_exec_cancel(uint64_t generation) {
    (void)generation;
    setup_failure("unexpected spawn options cancellation");
    return -ENOTSUP;
}

#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
#include "xnu_exec_selected.h"
#else
#include <darlingserver/readonly-filesystem-protocol.h>
/* The normal server explicitly selects the native namespace. Any attempt
 * to prepare a managed image in these cases is a routing failure. */
static int darling_readonly_file_route(uint32_t* route) {
    *route = DSERVER_READONLY_FILESYSTEM_ROUTE_NATIVE;
    return 0;
}
#define LINUX_SC_PAGESIZE 30
static long native_sysconf(int name) {
    (void)name;
    setup_failure("unexpected managed page size query");
    return -1;
}
static long darling_copyinstr(char* path, const char* name, size_t size, size_t page) {
    (void)path; (void)name; (void)size; (void)page;
    setup_failure("unexpected managed path copy");
    return -EIO;
}
static int darling_readonly_exec_probe(void) {
    setup_failure("unexpected managed exec probe");
    return -EIO;
}
static int darling_readonly_prepare_exec(const char* path, size_t length, int* fd, uint64_t* size) {
    (void)path; (void)length; (void)fd; (void)size;
    setup_failure("unexpected managed exec preparation");
    return -EIO;
}
#endif

static int dserver_rpc_exec_cancel(uint64_t identity, uint64_t attempt) {
    ++observed.cancel_rpc_calls;
    observed.cancelled_identity = identity;
    observed.cancelled_attempt = attempt;
    observed.cancel_rpc_after_cleanup = active_count() == 0 && observed.cancel_calls == 1;
    observed.cancel_rpc_without_exec_signal_block = current_mask() == observed.initial_signal_mask;
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
    // Original order: listener first on refused Bind, explicit cancel first on E2BIG.
    bool listener_first = reverse_retirement ? !refuse_bind : refuse_bind;
    return selected_cancel(identity, attempt, server_read, listener_first);
#else
    return observed.cancel_rpc_error ? -observed.cancel_rpc_error : 0;
#endif
}

#ifndef DARLING_TEST_PUBLIC_PATH_QUERIES
static int darling_exec_environment_capture(const char* const* environment, int* descriptor) {
    (void)environment; (void)descriptor;
    return -EOPNOTSUPP;
}
#endif
static int dserver_rpc_exec_startup(uint64_t identity, uint64_t attempt, int image_fd,
    int environment_fd, int standard_input, int standard_output, int standard_error,
    uint32_t input_flags, uint32_t output_flags, uint32_t error_flags,
    uint32_t phase, uint32_t capacity, uint32_t* version,
    uint32_t* disposition, uint32_t* root_length, uint8_t* runtime_root
#if XNU_EXEC_STANDARD_PLAN
    , uint32_t* plan_kind, uint32_t* plan_mask, int* plan_input, int* plan_output, int* plan_error
#endif
    ) {
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
    static const char root[] = "/runtime";
    ++binds;
    if (identity != observed.identity || attempt != observed.attempt || binds != observed.checkout_calls ||
        phase != dserver_exec_startup_bind || capacity < sizeof(root) - 1 ||
        !slot_matches(0, standard_input, input_flags) || !slot_matches(1, standard_output, output_flags) ||
        !slot_matches(2, standard_error, error_flags) ||
        image_fd != observed.checkout_image_fd || !original_image(image_fd) ||
        fcntl(image_fd, F_GETFD) != FD_CLOEXEC || fcntl(environment_fd, F_GETFD) != FD_CLOEXEC ||
        !exact_environment(environment_fd, attempt == 1 ? first_environment : retry_environment))
        setup_failure("Bind tuple, image or sealed environment");
    bound_environment = environment_fd;
    selected_pending(identity, attempt, image_fd, refuse_bind ? -1 : environment_fd);
    if (refuse_bind) return -ESTALE;
#ifdef DARLING_TEST_OBSERVED_RETRY
    if (attempt == 1) observer_gate(STDERR_FILENO, 'B', 'B');
#endif
    *version = DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
    *disposition = dserver_exec_startup_ordinary_restore;
    *root_length = sizeof(root) - 1;
    memcpy(runtime_root, root, *root_length);
    *plan_kind = dserver_exec_standard_plan_none;
    *plan_mask = 0;
    *plan_input = *plan_output = *plan_error = -1;
    return 0;
#else
    (void)identity; (void)attempt; (void)image_fd; (void)environment_fd;
    (void)standard_input; (void)standard_output; (void)standard_error;
    (void)input_flags; (void)output_flags; (void)error_flags;
    (void)phase; (void)capacity; (void)version; (void)disposition;
    (void)root_length; (void)runtime_root;
#if XNU_EXEC_STANDARD_PLAN
    (void)plan_kind; (void)plan_mask; (void)plan_input; (void)plan_output; (void)plan_error;
#endif
    return -EOPNOTSUPP;
#endif
}

static void _xtrace_execve_inject(const char*** environment) {
    (void)environment;
    ++observed.xtrace_calls;
}

static void capture_vector(char output[][512], unsigned capacity, unsigned* count, const char* const* input) {
    *count = 0;
    if (!input) return;
    for (; input[*count]; ++*count) {
        if (*count == capacity || strlen(input[*count]) >= 512) setup_failure("outgoing vector exceeds fixture bound");
        strcpy(output[*count], input[*count]);
    }
}

static long native_call(long number, uintptr_t first, uintptr_t second, uintptr_t third, uintptr_t fourth) {
#ifdef __NR_newfstatat
    const long stat_number = __NR_newfstatat;
#else
    const long stat_number = __NR_fstatat64;
#endif
    if (number == stat_number) {
        // Resolve only the fixture's mapped interpreter. Use the host test
        // executable as a real nonempty executable with stable identity.
        if ((int)first != AT_FDCWD || strcmp((const char*)second, "/mapped/bin/sh") || fourth)
            setup_failure("unexpected interpreter lookup");
        return stat("/proc/self/exe", (struct stat*)third) ? -errno : 0;
    }
    if (number == __NR_write)
        return sys_write_nocancel((int)first, (const void*)second, (size_t)third);
    if (number == __NR_pipe2) {
        ++observed.pipe_calls;
        if (observed.pipe_error) return -observed.pipe_error;
        int* endpoints = (int*)first;
        if (pipe2(endpoints, (int)second) < 0) setup_failure("native cancellation pipe");
        track(endpoints[0], PIPE_READ);
        track(endpoints[1], PIPE_WRITE);
        observed.pipe_cloexec = (fcntl(endpoints[0], F_GETFD) & FD_CLOEXEC) && (fcntl(endpoints[1], F_GETFD) & FD_CLOEXEC);
        return 0;
    }
    if (number == __NR_rt_sigprocmask) {
        if (fourth != sizeof(linux_sigset_t)) setup_failure("signal mask width");
        if (observed.kernel_retry) {
            if (first == SIG_BLOCK) ++observed.block_calls;
            else if (first == SIG_SETMASK) ++observed.signal_restore_calls;
            else setup_failure("unexpected retry mask operation");
            return syscall(number, first, second, third, fourth) < 0 ? -errno : 0;
        }
        uint64_t mask = *(const uint64_t*)second;
        if (first == 0) {
            ++observed.block_calls;
            if (observed.signal_block_error) return -observed.signal_block_error;
            if (third) *(uint64_t*)third = observed.signal_mask;
            observed.signal_mask |= mask;
        }
        else if (first == 1) { ++observed.unblock_calls; observed.signal_mask &= ~mask; }
        else if (first == 2) {
            ++observed.signal_restore_calls;
            if (observed.signal_restore_error) return -observed.signal_restore_error;
            observed.signal_mask = mask;
        }
        else setup_failure("unexpected signal mask operation");
        return 0;
    }
    if (number == __NR_fcntl) {
        struct descriptor* item = active((int)first);
        if (item && second == F_DUPFD_CLOEXEC) {
            if (third != 3) setup_failure("private carrier minimum descriptor");
            if (observed.carrier_relocation_interrupt) {
                observed.carrier_relocation_interrupt = false;
                return -EINTR;
            }
            if (observed.carrier_relocation_error && item->kind == observed.carrier_relocation_kind)
                return -observed.carrier_relocation_error;
            int result = fcntl((int)first, (int)second, (int)third);
            if (result < 0) return -errno;
            track(result, item->kind);
            if (item->kind == IMAGE) observed.classified_fd = result;
            return result;
        }
        if (item && item->kind == IMAGE) {
            if (second == F_GETFD) {
                ++observed.image_getfd_calls;
                if (observed.image_getfd_error) return -observed.image_getfd_error;
            } else if (second == F_SETFD) {
                ++observed.image_setfd_calls;
                if (observed.image_setfd_error) return -observed.image_setfd_error;
            } else setup_failure("unexpected image descriptor operation");
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
        } else if ((item && item->kind == ENVIRONMENT && (second == F_GETFD || second == F_SETFD)) ||
                   (first <= STDERR_FILENO && second == F_GETFD)) {
            // Use the real native file flags for both the carrier and the standard slots.
#endif
        } else if ((int)first == fixture_lifetime[1]) {
            if (second == F_GETFD) {
                ++observed.lifetime_getfd_calls;
                if (observed.lifetime_getfd_error) return -observed.lifetime_getfd_error;
            } else if (second == F_DUPFD) {
                ++observed.lifetime_dup_calls;
                if (observed.lifetime_dup_error) return -observed.lifetime_dup_error;
                int result = fcntl((int)first, (int)second, (int)third);
                if (result < 0) setup_failure("duplicate lifetime writer");
                observed.lifetime_duplicate = result;
                track(result, LIFETIME_HANDOFF);
                return result;
            } else if (second != F_SETFD) setup_failure("unexpected lifetime descriptor operation");
        } else {
            setup_failure("unexpected native fcntl");
        }
        int result = fcntl((int)first, (int)second, (int)third);
        return result < 0 ? -errno : result;
    }
    if (number == __NR_faccessat) return -ENOENT;
    if (number != __NR_execve) setup_failure("unexpected native syscall");
    ++observed.exec_calls;
    observed.stdin_closed_at_exec = fcntl(STDIN_FILENO, F_GETFD) < 0 && errno == EBADF;
    observed.signal_mask_at_exec = current_mask();
    const char* path = (const char*)first;
    if (strlen(path) >= sizeof(observed.exec_path)) setup_failure("outgoing exec path");
    strcpy(observed.exec_path, path);
    if (observed.kernel_retry) {
        if (observed.signal_mask_at_exec != (observed.initial_signal_mask | exec_mask) ||
            observed.block_calls != observed.attempt)
            setup_failure("exec did not preserve and extend the caller mask");
        // Forward the actual vectors without the diagnostic copy's 512-byte
        // limit. Only this fixture may run, never the classified file.
        const char* const* args = (const char* const*)second;
        if (strcmp(path, RETRY_LOADER_PATH) || !args || !args[0] ||
            strcmp(args[0], RETRY_LOADER_ARG) || observed.exec_calls != observed.attempt ||
            observed.exec_calls != observed.checkout_calls || !observed.checkout_managed)
            setup_failure("unexpected retry route");
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
        observe_selected_exec((const char* const*)third);
#endif
        execve("/proc/self/exe", (char* const*)second, (char* const*)third);
        return -errno;
    }
    capture_vector(observed.argv, 16, &observed.argc, (const char* const*)second);
    capture_vector(observed.env, 24, &observed.envc, (const char* const*)third);
    observed.read_closed_at_exec = true;
    observed.writer_cloexec_at_exec = false;
    for (unsigned i = 0; i < owned_count; ++i) {
        if (owned[i].kind == PIPE_READ && owned[i].open) observed.read_closed_at_exec = false;
        if (owned[i].kind == PIPE_WRITE && owned[i].open)
            observed.writer_cloexec_at_exec = (fcntl(owned[i].fd, F_GETFD) & FD_CLOEXEC) != 0;
    }
    observed.lifetime_original_flags_at_exec = fcntl(fixture_lifetime[1], F_GETFD);
    for (unsigned i = 0; i < observed.envc; ++i) {
        const char* prefix = "__mldr_lifetime_pipe=";
        if (strncmp(observed.env[i], prefix, strlen(prefix)) == 0)
            observed.lifetime_at_exec = (int)strtol(observed.env[i] + strlen(prefix), NULL, 10);
    }
    observed.lifetime_open_at_exec = observed.lifetime_at_exec >= 0 && fcntl(observed.lifetime_at_exec, F_GETFD) >= 0;
    observed.lifetime_inheritable_at_exec = observed.lifetime_open_at_exec && !(fcntl(observed.lifetime_at_exec, F_GETFD) & FD_CLOEXEC);
    struct stat inherited_lifetime, original_lifetime;
    observed.lifetime_same_at_exec = observed.lifetime_open_at_exec &&
        fstat(observed.lifetime_at_exec, &inherited_lifetime) == 0 &&
        fstat(fixture_lifetime[1], &original_lifetime) == 0 &&
        inherited_lifetime.st_dev == original_lifetime.st_dev && inherited_lifetime.st_ino == original_lifetime.st_ino &&
        (fcntl(observed.lifetime_at_exec, F_GETFL) & O_ACCMODE) == O_WRONLY;
    struct descriptor* image = active(observed.classified_fd);
    observed.image_open_at_exec = image && image->kind == IMAGE && fcntl(image->fd, F_GETFD) >= 0;
    observed.image_inheritable_at_exec = observed.image_open_at_exec && !(fcntl(image->fd, F_GETFD) & FD_CLOEXEC);
    observed.image_same_at_exec = observed.image_open_at_exec && original_image(image->fd);
    return -observed.exec_error;
}

#define NATIVE1(n,a) native_call((n),(uintptr_t)(a),0,0,0)
#define LINUX_SYSCALL0(n) native_call((n),0,0,0,0)
#define NATIVE2(n,a,b) native_call((n),(uintptr_t)(a),(uintptr_t)(b),0,0)
#define NATIVE3(n,a,b,c) native_call((n),(uintptr_t)(a),(uintptr_t)(b),(uintptr_t)(c),0)
#define NATIVE4(n,a,b,c,d) native_call((n),(uintptr_t)(a),(uintptr_t)(b),(uintptr_t)(c),(uintptr_t)(d))
#define SELECT_NATIVE(_1,_2,_3,_4,NAME,...) NAME
#define LINUX_SYSCALL(n,...) SELECT_NATIVE(__VA_ARGS__,NATIVE4,NATIVE3,NATIVE2,NATIVE1)(n,__VA_ARGS__)
// The controlled fstatat boundary writes a native host stat record.
// No guest structures cross this test boundary.
#define linux_stat stat
#include XNU_EXECVE_INC
#undef linux_stat

static const char* arguments[] = {"guest-program", "argument", NULL};
static const char* environment[] = {"KEEP=one", "__mldr_exec=1:17:19", "KEEP=two", "__mldr_exec=bad", "__mldr_exec_extra=keep",
    "__mldr_exec_fd=201", "__mldr_exec_fd=bad", "__mldr_exec_fd_extra=keep", NULL};

static unsigned env_count(const char* prefix) {
    unsigned count = 0;
    size_t length = strlen(prefix);
    for (unsigned i = 0; i < observed.envc; ++i) count += strncmp(observed.env[i], prefix, length) == 0;
    return count;
}

static bool env_contains(const char* entry) {
    for (unsigned i = 0; i < observed.envc; ++i) if (strcmp(observed.env[i], entry) == 0) return true;
    return false;
}

static bool exact_image_carrier(int fd) {
    char expected[64];
    snprintf(expected, sizeof(expected), "__mldr_exec_fd=%d", fd);
    return fd >= 0 && env_count("__mldr_exec_fd=") == 1 && env_contains(expected);
}

static bool cancellation_received(void) {
    if (server_read < 0) return false;
    unsigned char data[2] = {0, 0};
    ssize_t length = read(server_read, data, sizeof(data));
    return length == 1 && data[0] == 1 && read(server_read, data, sizeof(data)) == 0;
}

static void check_return_cleanup(bool cancellation, const char* description) {
    CHECK(active_count() == 0 && observed.bad_close_calls == 0, description);
    if (cancellation) CHECK(cancellation_received(), "the retained listener receives one failure byte followed by EOF");
}

static void version_and_path_rejection(void) {
    const uint32_t rejected_versions[] = {0, 1, 2, 3, DSERVER_EXEC_PROTOCOL_VERSION - 1,
        DSERVER_EXEC_PROTOCOL_VERSION + 1};
    for (unsigned i = 0; i < sizeof(rejected_versions) / sizeof(rejected_versions[0]); ++i) {
        reset_macho(); observed.version = rejected_versions[i];
        long result = sys_execve("/guest/program", arguments, environment);
        CHECK(result == -EPROTONOSUPPORT, "an absent or unsupported protocol version is rejected");
        CHECK(observed.open_calls == 0 && observed.pipe_calls == 0 && observed.checkout_calls == 0 && observed.exec_calls == 0,
            "version rejection precedes image opening, listener creation and checkout");
    }
    reset_macho(); observed.path_error = EIO;
    CHECK(sys_execve("/guest/program", arguments, environment) == -EIO - 1000 && observed.conversion_calls == 1,
        "loader-path RPC error is returned through the errno boundary");
    CHECK(observed.open_calls == 0 && observed.checkout_calls == 0 && active_count() == 0,
        "loader-path failure creates no executable or checkout descriptors");
    reset_macho(); observed.path_length = 4096;
    CHECK(sys_execve("/guest/program", arguments, environment) == -ENAMETOOLONG && observed.checkout_calls == 0 && observed.open_calls == 0,
        "an oversized reported loader path is rejected before checkout");
}

static void managed_carrier_and_error(void) {
    reset_macho();
    long result = sys_execve("/guest/program", arguments, environment);
    CHECK(result == -EACCES - 1000 && observed.exec_calls == 1 && observed.checkout_calls == 1 && observed.checkout_managed,
        "a managed invocation reaches native exec only after successful checkout");
    CHECK(observed.cancel_rpc_calls == 1 && observed.cancelled_identity == observed.identity &&
        observed.cancelled_attempt == observed.attempt && observed.cancel_rpc_after_cleanup &&
        observed.cancel_rpc_without_exec_signal_block,
        "returned managed failure retires the exact tuple after descriptor cleanup and signal unblock");
    CHECK(env_count("__mldr_exec=") == 1 && env_contains("__mldr_exec=6:9385764210123456789:17293822569102704641"),
        "the outgoing carrier is exactly the returned Process identity and attempt in their defined order");
    CHECK(!env_contains("__mldr_exec=1:17:19") && !env_contains("__mldr_exec=bad") && env_contains("KEEP=one") &&
        env_contains("KEEP=two") && env_contains("__mldr_exec_extra=keep"), "supplied private carriers are removed while ordinary and similarly named entries survive");
    CHECK(exact_image_carrier(observed.classified_fd) && !env_contains("__mldr_exec_fd=201") &&
        !env_contains("__mldr_exec_fd=bad") && env_contains("__mldr_exec_fd_extra=keep"),
        "direct Mach-O replaces supplied image carriers with exactly its own classification descriptor");
    CHECK(observed.checkout_image_fd == observed.classified_fd && server_image >= 0 && original_image(server_image) &&
        (fcntl(server_image, F_GETFL) & O_ACCMODE) == O_RDONLY,
        "checkout independently retains the exact read-only classified image object");
    CHECK(observed.image_open_at_exec && observed.image_inheritable_at_exec && observed.image_same_at_exec,
        "the same classification object remains open and inheritable at the native-exec boundary");
    CHECK(strcmp(environment[1], "__mldr_exec=1:17:19") == 0 && strcmp(environment[3], "__mldr_exec=bad") == 0,
        "carrier replacement leaves the caller's environment strings unchanged");
    CHECK(strcmp(observed.exec_path, "/runtime/mldr") == 0 && observed.argc == 3 &&
        strcmp(observed.argv[0], "/runtime/mldr!/mapped/guest/program") == 0 && strcmp(observed.argv[1], "guest-program") == 0 &&
        strcmp(observed.argv[2], "argument") == 0,
        "managed argument routing retains the original guest program arguments");
    CHECK(observed.pipe_cloexec && observed.read_closed_at_exec && observed.writer_cloexec_at_exec,
        "checkout descriptors are close-on-exec and the caller's read end is closed before native exec");
    CHECK(observed.cancel_calls == 1 && observed.block_calls == 1 && observed.signal_restore_calls == 1 &&
        observed.unblock_calls == 0 && observed.signal_mask == 0 && observed.xtrace_calls == 1,
        "returned native failure cancels once and restores the captured signal mask");
    check_return_cleanup(true, "returned native failure closes every caller-owned descriptor");
    CHECK(original_image(server_image), "closing the caller image reference preserves the independent retained server reference");

    reset_macho(); observed.identity = UINT64_MAX - 1; observed.attempt = UINT64_MAX;
    (void)sys_execve("/guest/program", arguments, NULL);
    CHECK(env_count("__mldr_exec=") == 1 && env_contains("__mldr_exec=6:18446744073709551614:18446744073709551615"),
        "wide identities are formatted completely with a null incoming environment");
    check_return_cleanup(true, "wide identity formatting retains returned-error cleanup");
}

static void checkout_and_format_failures(void) {
    reset_macho(); observed.checkout_error = EAGAIN;
    CHECK(sys_execve("/guest/program", arguments, environment) == -EAGAIN - 1000 && observed.checkout_calls == 1 && observed.exec_calls == 0,
        "checkout failure returns its converted error without attempting native exec");
    CHECK(observed.cancel_calls == 1 && observed.block_calls == 0 && observed.xtrace_calls == 0,
        "a possibly prepared failed checkout is cancelled before loader handoff");
    CHECK(observed.cancel_rpc_calls == 0,
        "a refused or lost checkout reply uses its listener rather than acknowledging an unconfirmed tuple");
    check_return_cleanup(true, "checkout failure closes both local listener endpoints");
    CHECK(original_image(server_image), "a prepared checkout refusal closes the local image without closing its transferred reference");
    for (unsigned field = 0; field < 2; ++field) {
        reset_macho();
        if (field == 0) observed.identity = 0; else observed.attempt = 0;
        CHECK(sys_execve("/guest/program", arguments, environment) == -EPROTO && observed.checkout_calls == 1 && observed.exec_calls == 0,
            "an incomplete returned transition tuple is rejected after checkout");
        CHECK(observed.cancel_calls == 1 && observed.block_calls == 0 && observed.xtrace_calls == 0,
            "tuple rejection cancels without entering native exec preparation");
        CHECK(observed.cancel_rpc_calls == 0,
            "an incomplete tuple cannot manufacture an exact cancellation request");
        check_return_cleanup(true, "tuple rejection closes all caller-owned descriptors");
    }
}

static void returned_vectors(void) {
    const char* const expected_args[] = {"custom name", "", "two words", "x\ty", "--", "caf\xc3\xa9", NULL};
    const char* const expected_env[] = {"DUP=first", "EMPTY=", "SPACES=a b", "DUP=second", NULL};
    const char* args[sizeof(expected_args) / sizeof(*expected_args)];
    const char* env[sizeof(expected_env) / sizeof(*expected_env)];
    memcpy(args, expected_args, sizeof(args));
    memcpy(env, expected_env, sizeof(env));

    reset_macho();
    observed.expand_error = ENOENT;
    CHECK(sys_execve("/guest/program", args, env) == -ENOENT - 1000 &&
        !observed.checkout_calls && !observed.exec_calls && observed.conversion_calls == 1,
        "a missing path returns before native exec");
    CHECK(!memcmp(args, expected_args, sizeof(args)) && !memcmp(env, expected_env, sizeof(env)),
        "early failure leaves both caller vectors intact");
    check_return_cleanup(false, "a missing path leaves no caller-owned descriptors");

    reset_macho();
    observed.exec_error = E2BIG;
    CHECK(sys_execve("/guest/program", args, env) == -E2BIG - 1000 &&
        observed.exec_calls == 1 && observed.conversion_calls == 1,
        "a late argument-size error returns after one native attempt");
    CHECK(observed.argc == sizeof(args) / sizeof(*args) && !strcmp(observed.argv[0], RETRY_LOADER_ARG),
        "the managed route prepends exactly one loader argument");
    for (unsigned i = 0; expected_args[i]; ++i)
        CHECK(!strcmp(observed.argv[i + 1], expected_args[i]), "guest argument bytes and order survive routing");
    /* Only the ordinary route appends guest entries after the loader metadata. */
    const unsigned count = sizeof(env) / sizeof(*env) - 1;
    CHECK(observed.envc >= count && env_count("DUP=") == 2 && env_count("EMPTY=") == 1 && env_count("SPACES=") == 1,
        "the ordinary route retains each guest environment entry exactly once");
    if (observed.envc >= count) {
        for (unsigned i = 0; i < count; ++i)
            CHECK(!strcmp(observed.env[observed.envc - count + i], expected_env[i]),
                "empty values, spaces and repeated environment names retain their order");
    }
    CHECK(!memcmp(args, expected_args, sizeof(args)) && !memcmp(env, expected_env, sizeof(env)),
        "late failure leaves both caller vectors intact");
    check_return_cleanup(true, "argument-size failure releases caller-owned descriptors");
}

static void early_errors(void) {
    reset_macho(); observed.expand_error = ENOENT;
    CHECK(sys_execve("/guest/program", arguments, environment) == -ENOENT - 1000 && observed.open_calls == 0 && observed.checkout_calls == 0,
        "path expansion failure returns before opening an image");
    reset_macho(); observed.open_error = EACCES;
    CHECK(sys_execve("/guest/program", arguments, environment) == -EACCES && observed.read_calls == 0 && observed.checkout_calls == 0,
        "an image-open error is preserved without checkout");
    reset_macho(); observed.read_error = EIO;
    CHECK(sys_execve("/guest/program", arguments, environment) == -EIO && observed.checkout_calls == 0,
        "classification read failure preserves its existing guest error");
    check_return_cleanup(false, "classification read failure closes the opened image descriptor");
    reset_macho(); observed.pipe_error = EMFILE;
    CHECK(sys_execve("/guest/program", arguments, environment) == -EMFILE - 1000 && observed.checkout_calls == 0 && observed.cancel_calls == 0,
        "listener creation failure has no checkout or cancellation side effect");
    check_return_cleanup(false, "listener creation failure leaves no caller-owned descriptor");
}

static void script_native_and_borrowed_state(void) {
    static const char script[] = "#!/bin/sh -f\n";
    reset_image(script, sizeof(script) - 1);
    (void)sys_execve("/guest/script", arguments, environment);
    CHECK(observed.checkout_managed && observed.argc == 5 && strcmp(observed.argv[0], "/runtime/mldr") == 0 &&
        strcmp(observed.argv[1], "/mapped/bin/sh") == 0 && strcmp(observed.argv[2], "-f") == 0 && strcmp(observed.argv[3], "/guest/script") == 0 &&
        strcmp(observed.argv[4], "argument") == 0,
        "script routing uses the managed transition and preserves interpreter arguments");
    CHECK(env_count("__mldr_exec=") == 1 && env_contains("__mldr_exec=6:9385764210123456789:17293822569102704641"),
        "scripts receive the same exact newly issued carrier contract");
    CHECK(observed.checkout_image_fd == -1 && server_image == -1 && env_count("__mldr_exec_fd=") == 0 &&
        env_contains("__mldr_exec_fd_extra=keep") && !observed.image_open_at_exec,
        "scripts strip supplied image carriers and send no script descriptor in place of the interpreter");
    CHECK(observed.cancel_rpc_calls == 1 && observed.cancelled_identity == observed.identity &&
        observed.cancelled_attempt == observed.attempt && observed.cancel_rpc_after_cleanup,
        "a returning script-loader failure acknowledges its managed attempt without an image descriptor");
    check_return_cleanup(true, "script native-exec failure closes caller-owned descriptors");
    reset_image(script, sizeof(script) - 1); observed.expand_error = ENOENT; observed.expand_error_at = 2;
    CHECK(sys_execve("/guest/script", arguments, environment) == -ENOENT - 1000 && observed.checkout_calls == 0,
        "interpreter expansion failure occurs before checkout");
    check_return_cleanup(false, "interpreter expansion failure retains classification descriptor cleanup");

    static const unsigned char elf[] = {0x7f, 'E', 'L', 'F', 0, 0, 0, 0};
    reset_image(elf, sizeof(elf)); observed.identity = observed.attempt = 0;
    (void)sys_execve("/native/program", arguments, environment);
    CHECK(!observed.checkout_managed && observed.exec_calls == 1 && strcmp(observed.exec_path, "/mapped/native/program") == 0 && observed.argc == 2,
        "non-managed routing does not require or mint a managed transition tuple");
    CHECK(observed.envc == 8 && env_contains("__mldr_exec=1:17:19") && env_contains("__mldr_exec=bad") &&
        env_contains("__mldr_exec_fd=201") && env_contains("__mldr_exec_fd=bad"),
        "the scoped change preserves existing non-managed environment forwarding");
    CHECK(observed.checkout_image_fd == -1 && server_image == -1 && !observed.image_open_at_exec &&
        observed.image_getfd_calls == 0 && observed.image_setfd_calls == 0,
        "native ELF forwarding has no image descriptor transfer or inheritance-flag changes");
    CHECK(observed.cancel_rpc_calls == 0,
        "non-managed exec keeps its existing listener path without a managed cancellation RPC");
    check_return_cleanup(true, "non-managed returned failure retains cancellation and descriptor cleanup");

    reset_macho(); observed.nofile = true;
    if (pipe2(fixture_lifetime, O_CLOEXEC) < 0) setup_failure("borrowed lifetime pipe");
    (void)sys_execve("/guest/program", arguments, environment);
    char lifetime[64];
    snprintf(lifetime, sizeof(lifetime), "__mldr_lifetime_pipe=%d", observed.lifetime_duplicate);
    CHECK(env_contains(lifetime) && env_contains("__mldr_nofile=128,256") && observed.lifetime_open_at_exec &&
        observed.lifetime_inheritable_at_exec && observed.lifetime_same_at_exec &&
        observed.lifetime_original_flags_at_exec == FD_CLOEXEC && observed.lifetime_duplicate != fixture_lifetime[1],
        "a close-on-exec borrowed lifetime writer hands off an owned inheritable duplicate without changing its flags");
    CHECK(fcntl(fixture_lifetime[1], F_GETFD) == FD_CLOEXEC && fcntl(observed.lifetime_duplicate, F_GETFD) == -1 && errno == EBADF,
        "returned failure closes the duplicate while preserving the borrowed lifetime descriptor and flags");
    check_return_cleanup(true, "borrowed handoff still closes all descriptors owned by this exec attempt");
}

#if XNU_EXEC_AFFINITY
static void affinity_forwarding(void) {
    reset_macho(); observed.affinity = true;
    (void)sys_execve("/guest/program", arguments, NULL);
    CHECK(observed.affinity_calls == 1 && env_count("__mldr_bprefs=") == 1 &&
        env_contains("__mldr_bprefs=1000007,ffffffff,0,0"),
        "ordinary Mach-O exec serializes its queried architecture preference once");
    check_return_cleanup(true, "architecture preference forwarding retains returned-error cleanup");
    static const char* explicit_preferences[] = {"__mldr_bprefs=12,ffffffff,0,0", NULL};
    reset_macho(); observed.affinity = true;
    (void)sys_execve("/guest/program", arguments, explicit_preferences);
    CHECK(observed.affinity_calls == 0 && env_count("__mldr_bprefs=") == 1 &&
        env_contains(explicit_preferences[0]),
        "explicit architecture preferences bypass affinity query and remain unchanged");
    check_return_cleanup(true, "explicit preference forwarding retains returned-error cleanup");
}
#endif

static void cancellation_write_failure(void) {
    reset_macho(); observed.exec_error = ENOEXEC; observed.cancel_error = EPIPE;
    CHECK(sys_execve("/guest/program", arguments, environment) == -ENOEXEC - 1000 && observed.cancel_calls == 1,
        "failure to write cancellation does not overwrite the native exec error");
    CHECK(observed.cancel_rpc_calls == 1 && observed.cancel_rpc_after_cleanup &&
        observed.cancel_rpc_without_exec_signal_block,
        "a failed listener write still attempts acknowledged retirement after local cleanup");
    check_return_cleanup(false, "failed cancellation write still closes the local endpoints");
    unsigned char byte;
    CHECK(server_read >= 0 && read(server_read, &byte, 1) == 0,
        "the write-failure control records EOF rather than claiming delivered cancellation");
    CHECK(original_image(server_image), "failed cancellation still releases the local image while the independent server reference stays valid");
}

static void cancellation_rpc_errors(void) {
    const int errors[] = {EIO, EINTR, ESRCH, EBUSY, ESTALE};
    for (unsigned index = 0; index < sizeof(errors) / sizeof(errors[0]); ++index) {
        reset_macho();
        observed.exec_error = E2BIG;
        observed.cancel_rpc_error = errors[index];
        CHECK(sys_execve("/guest/program", arguments, environment) == -E2BIG - 1000 &&
            observed.conversion_calls == 1 && observed.cancel_rpc_calls == 1 &&
            observed.cancel_rpc_after_cleanup && observed.cancel_rpc_without_exec_signal_block,
            "a refused, interrupted or lost cancellation reply preserves the original exec error without retry");
        check_return_cleanup(true,
            "cancellation RPC failure preserves delivered listener fallback and local descriptor cleanup");
    }
    static const unsigned char elf[] = {0x7f, 'E', 'L', 'F', 0, 0, 0, 0};
    reset_image(elf, sizeof(elf));
    CHECK(sys_execve("/native/program", arguments, environment) == -EACCES - 1000 &&
        observed.identity != 0 && observed.attempt != 0 && observed.cancel_rpc_calls == 0,
        "even an unexpected nonzero tuple cannot make native exec send managed cancellation");
    check_return_cleanup(true, "native exec keeps only the original listener cancellation path");
}

static void returned_state_rollback(void) {
    const uint64_t prior_masks[] = {0, UINT64_C(1) << (SIGNAL_SIGEXC_SUSPEND - 1),
        UINT64_C(1) << (SIGNAL_S2C - 1), UINT64_C(1) << (SIGNAL_RESTARTABLE_SYNC - 1),
        exec_mask | (UINT64_C(1) << 11)};
    for (unsigned index = 0; index < sizeof(prior_masks) / sizeof(prior_masks[0]); ++index) {
        reset_macho();
        observed.initial_signal_mask = observed.signal_mask = prior_masks[index];
        observed.exec_error = E2BIG;
        CHECK(sys_execve("/guest/program", arguments, environment) == -E2BIG - 1000 &&
            observed.signal_mask_at_exec == (prior_masks[index] | exec_mask) &&
            observed.signal_mask == prior_masks[index] && observed.signal_restore_calls == 1 &&
            observed.unblock_calls == 0 && observed.cancel_rpc_calls == 1 &&
            observed.cancel_rpc_without_exec_signal_block,
            "native exec gets the temporary block and returned failure restores every pre-existing mask bit before cancellation");
        check_return_cleanup(true, "mask restoration retains the original error and descriptor cleanup");
    }
    for (unsigned stage = 0; stage < 3; ++stage) {
        reset_macho();
        observed.initial_signal_mask = observed.signal_mask = UINT64_C(1) << 11;
        const int error = stage == 2 ? EMFILE : EIO;
        if (stage == 0) observed.signal_block_error = error;
        else {
            if (pipe2(fixture_lifetime, O_CLOEXEC) < 0) setup_failure("borrowed failure-control lifetime pipe");
            if (stage == 1) observed.lifetime_getfd_error = error;
            else observed.lifetime_dup_error = error;
        }
        CHECK(sys_execve("/guest/program", arguments, environment) == -error - 1000 &&
            observed.exec_calls == 0 && observed.xtrace_calls == 0 && observed.cancel_rpc_calls == 1 &&
            observed.cancel_rpc_after_cleanup && observed.signal_mask == observed.initial_signal_mask &&
            observed.signal_restore_calls == (stage == 0 ? 0u : 1u),
            "signal preparation and lifetime-query/duplicate failures cancel before exec and preserve the old mask");
        if (stage != 0) CHECK(fcntl(fixture_lifetime[1], F_GETFD) == FD_CLOEXEC &&
            observed.lifetime_duplicate == -1,
            "failed lifetime preparation never changes or closes the borrowed writer");
        check_return_cleanup(true, "preparation failure closes its local image and checkout pipe endpoints");
    }
    reset_macho();
    observed.exec_error = E2BIG;
    observed.signal_restore_error = EIO;
    CHECK(sys_execve("/guest/program", arguments, environment) == -E2BIG - 1000 &&
        observed.signal_restore_calls == 1 && observed.signal_mask == exec_mask &&
        observed.cancel_rpc_calls == 0,
        "a failed mask restoration keeps the original exec error and avoids waiting for cancellation under the temporary block");
    check_return_cleanup(true, "failed mask restoration retains listener fallback and descriptor cleanup");

    reset_macho();
    if (pipe2(fixture_lifetime, O_CLOEXEC) < 0 || fcntl(fixture_lifetime[1], F_SETFD, 0) < 0)
        setup_failure("already inheritable lifetime writer");
    CHECK(sys_execve("/guest/program", arguments, environment) == -EACCES - 1000 &&
        observed.lifetime_getfd_calls == 1 && observed.lifetime_dup_calls == 0 &&
        observed.lifetime_at_exec == fixture_lifetime[1] && observed.lifetime_same_at_exec &&
        observed.lifetime_inheritable_at_exec && fcntl(fixture_lifetime[1], F_GETFD) == 0,
        "an already inheritable lifetime writer remains borrowed with no new descriptor or flag mutation");
    check_return_cleanup(true, "the borrowed lifetime route keeps its writer open after local cleanup");
}

static void retained_image_and_reuse(void) {
    reset_macho();
    observed.replace_image_after_read = true;
    observed.reuse_image_on_close = true;
    long result = sys_execve("/guest/program", arguments, environment);
    struct stat replacement, original;
    CHECK(observed.replaced_image && stat(fixture_path, &replacement) == 0 && fstat(fixture_image, &original) == 0 &&
        original.st_nlink == 0 && (replacement.st_dev != original.st_dev || replacement.st_ino != original.st_ino),
        "the fixture really renames/unlinks the classified object and replaces its former pathname");
    CHECK(result == -EACCES - 1000 && observed.open_calls == 1 && observed.image_same_at_exec &&
        observed.image_inheritable_at_exec && exact_image_carrier(observed.classified_fd),
        "native handoff uses the retained unlinked image without a second classification open");
    CHECK(observed.checkout_image_fd == observed.classified_fd && original_image(server_image),
        "the independent checkout reference still identifies the original object after pathname replacement");
    CHECK(reused_descriptor == observed.classified_fd && fcntl(reused_descriptor, F_GETFD) >= 0 &&
        !original_image(reused_descriptor) && observed.bad_close_calls == 0,
        "returned-error cleanup closes the image once and preserves an unrelated reuse of its descriptor number");
    check_return_cleanup(true, "pathname replacement does not change cancellation or local descriptor cleanup");
}

static void image_flag_errors(void) {
    for (unsigned stage = 0; stage < 2; ++stage) {
        reset_macho();
        observed.reuse_image_on_close = true;
        if (stage == 0) observed.image_getfd_error = EIO;
        else observed.image_setfd_error = EINVAL;
        long result = sys_execve("/guest/program", arguments, environment);
        CHECK(result == -(stage == 0 ? EIO : EINVAL) - 1000 && observed.checkout_calls == 1 &&
            observed.exec_calls == 0 && observed.cancel_calls == 1 && observed.block_calls == 0 && observed.xtrace_calls == 0,
            "image inheritance-flag failure cancels the prepared attempt before native-exec preparation");
        CHECK(observed.cancel_rpc_calls == 1 && observed.cancelled_identity == observed.identity &&
            observed.cancelled_attempt == observed.attempt && observed.cancel_rpc_after_cleanup &&
            observed.cancel_rpc_without_exec_signal_block,
            "post-checkout descriptor failure retires its exact attempt before returning the original error");
        CHECK(observed.image_getfd_calls == 1 && observed.image_setfd_calls == stage && original_image(server_image) &&
            reused_descriptor == observed.classified_fd && fcntl(reused_descriptor, F_GETFD) >= 0,
            "flag-query/set failures preserve the transferred image and unrelated descriptor reuse");
        check_return_cleanup(true, "image inheritance-flag failure closes every local owned reference");
    }
}

static void short_images_and_descriptor_zero(void) {
    static const char short_image[] = "abc";
    for (unsigned length = 0; length <= 3; length += 3) {
        reset_image(short_image, length);
        CHECK(sys_execve("/guest/program", arguments, environment) == -ENOEXEC && observed.checkout_calls == 0 &&
            observed.exec_calls == 0 && active_count() == 0 && observed.bad_close_calls == 0,
            "a short classification read closes the image before reporting ENOEXEC");
    }
    static const char malformed_script[] = "#!/bin/sh";
    reset_image(malformed_script, sizeof(malformed_script) - 1);
    CHECK(sys_execve("/guest/script", arguments, environment) == -ENOEXEC && observed.checkout_calls == 0 && active_count() == 0,
        "a malformed script closes its classification descriptor without an image handoff");

    reset_macho();
    int saved_input = fcntl(STDIN_FILENO, F_DUPFD_CLOEXEC, 3);
    if (saved_input < 0 && errno != EBADF) setup_failure("retain fixture stdin");
    close(STDIN_FILENO);
    observed.carrier_relocation_interrupt = true;
    long result = sys_execve("/guest/program", arguments, environment);
    CHECK(result == -EACCES - 1000 && observed.opened_image_fd == 0 && observed.checkout_image_fd >= 3 &&
        exact_image_carrier(observed.checkout_image_fd) && observed.image_inheritable_at_exec && original_image(server_image),
        "a low private image descriptor is relocated without changing the exact image handoff, including EINTR retry");
    CHECK(observed.stdin_closed_at_checkout && observed.stdin_closed_at_exec &&
        fcntl(STDIN_FILENO, F_GETFD) < 0 && errno == EBADF,
        "private image and listener carriers leave closed stdin closed through checkout, native exec and returned failure");
    check_return_cleanup(true, "low-descriptor failure closes all owned image and listener references");
    if (saved_input >= 0) {
        if (dup2(saved_input, STDIN_FILENO) != STDIN_FILENO) setup_failure("restore fixture stdin");
        close(saved_input);
    }
}

static void private_carrier_refusals(void) {
    for (unsigned stage = 0; stage < 3; ++stage) {
        reset_macho();
        int saved_input = fcntl(STDIN_FILENO, F_DUPFD_CLOEXEC, 3);
        if (saved_input < 0 && errno != EBADF) setup_failure("retain refusal stdin");
        if (stage == 2 && pipe2(fixture_lifetime, O_CLOEXEC) < 0)
            setup_failure("closed-stdin lifetime fixture");
        close(STDIN_FILENO);
        if (stage < 2) {
            observed.carrier_relocation_error = EMFILE;
            observed.carrier_relocation_kind = stage == 0 ? IMAGE : PIPE_READ;
        }
        long result = sys_execve("/guest/program", arguments, environment);
        bool remained_closed = fcntl(STDIN_FILENO, F_GETFD) < 0 && errno == EBADF;
        if (saved_input >= 0) {
            if (dup2(saved_input, STDIN_FILENO) != STDIN_FILENO) setup_failure("restore refusal stdin");
            close(saved_input);
        }
        if (stage < 2) {
            CHECK(result == -EMFILE - 1000 && observed.checkout_calls == 0 && observed.exec_calls == 0 &&
                active_count() == 0 && observed.bad_close_calls == 0 && remained_closed,
                "private image/listener relocation refusal preserves closed stdin and cleans up before checkout");
        } else {
            CHECK(result == -EACCES - 1000 && observed.lifetime_at_exec >= 3 &&
                observed.lifetime_same_at_exec && observed.lifetime_inheritable_at_exec &&
                observed.stdin_closed_at_exec && remained_closed,
                "an inherited lifetime duplicate stays above standard slots when stdin is closed");
            CHECK(fcntl(fixture_lifetime[1], F_GETFD) == FD_CLOEXEC && active_count() == 0,
                "lifetime handoff failure preserves borrowed flags and retires its private duplicate");
        }
    }
}

static void retry_identity(char* output, size_t size, const struct stat* image) {
    snprintf(output, size, "%llu:%llu", (unsigned long long)image->st_dev, (unsigned long long)image->st_ino);
}

/* Run in a separate invocation so both calls use the very same predecessor.
 * The real kernel error must make it through sys_execve before any retry. */
static int kernel_retry(int monitor_fd, bool report_error) {
    struct stat before, after;
    if (monitor_fd >= 0 && (fstat(monitor_fd, &before) || !S_ISSOCK(before.st_mode) ||
            fcntl(monitor_fd, F_GETFD) != FD_CLOEXEC))
        setup_failure("initial sudo monitor socket");
    long limit = sysconf(_SC_ARG_MAX);
    if (limit <= 0 || limit > 8 * 1024 * 1024) setup_failure("argument limit");
    size_t length = (size_t)limit + 1;
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
    if (length < DSERVER_EXEC_ENVIRONMENT_STORAGE_LIMIT) length = DSERVER_EXEC_ENVIRONMENT_STORAGE_LIMIT;
#endif
    char* oversized = malloc(length + 1);
    if (!oversized) setup_failure("oversized argument");
    memset(oversized, 'x', length);
    oversized[length] = '\0';
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
    // A capture failure uses the same errno as the later native failure,
    // but no checkout, Bind, cancellation or native exec may have occurred.
    reset_macho();
    const char* too_large[] = {oversized, NULL};
    CHECK(sys_execve("/guest/program", arguments, too_large) == -E2BIG - 1000 &&
        !observed.checkout_calls && !binds && !observed.cancel_rpc_calls && !observed.exec_calls,
        "oversized environment fails before Checkout and cannot count as a native return");
    check_return_cleanup(false, "failed environment capture releases pre-checkout descriptors");

    reset_macho();
    observed.attempt = 1;
    refuse_bind = true;
    CHECK(sys_execve("/guest/program", arguments, first_environment) == -ESTALE - 1000 &&
        binds == 1 && !observed.exec_calls && observed.cancel_rpc_calls == 1 &&
        observed.cancel_rpc_after_cleanup && observed.cancelled_attempt == 1 &&
        observed.cancelled_identity == observed.identity, "refused Bind cancels before native execution");
    check_return_cleanup(true, "refused Bind closes the sealed environment and other caller descriptors");
    CHECK(bound_environment >= 3 && fcntl(bound_environment, F_GETFD) < 0 && errno == EBADF,
        "refused Bind retires the native environment descriptor");
    refuse_bind = false;
    binds = 0;
#else
    const char** first_environment = environment;
    const char** retry_environment = environment;
#endif
#ifdef DARLING_TEST_EXEC_ERROR_SOCKET
    // The parent passes an independent monitor endpoint outside the guest vectors.
    int error_socket;
    char start;
    if (read(STDIN_FILENO, &error_socket, sizeof(error_socket)) != sizeof(error_socket) ||
        error_socket < 3 || fcntl(error_socket, F_SETFD, FD_CLOEXEC) ||
        recv(error_socket, &start, 1, 0) != 1 || start != '\0')
        setup_failure("exec error socket startup");
#endif
    reset_macho();
    observed.kernel_retry = true;
    // Only the disposable predecessor changes its mask. Keep one internal
    // bit and one unrelated bit blocked across the failing call.
    if (syscall(__NR_rt_sigprocmask, SIG_BLOCK, &retry_mask, NULL, sizeof(retry_mask)) != 0)
        setup_failure("seed retry signal mask");
    observed.initial_signal_mask = native_mask();
    observed.identity = 91;
    observed.attempt = 1;
    const char* first[] = {"guest-program", oversized, NULL};
    long result = sys_execve("/guest/program", first, first_environment);
    free(oversized);
    CHECK(result == -E2BIG - 1000 && observed.exec_calls == 1 && observed.checkout_calls == 1,
        "the actual caller returns the kernel argument-size error through its errno adapter");
    CHECK((observed.initial_signal_mask & retry_mask) == retry_mask &&
        observed.cancel_rpc_without_exec_signal_block && native_mask() == observed.initial_signal_mask,
        "the kernel mask matches the original at cancellation and after E2BIG");
    check_return_cleanup(true, "returned oversized invocation closes all caller-owned descriptors");
    if (monitor_fd >= 0) {
        CHECK(fstat(monitor_fd, &after) == 0 && before.st_dev == after.st_dev &&
            before.st_ino == after.st_ino && fcntl(monitor_fd, F_GETFD) == FD_CLOEXEC,
            "the original sudo monitor socket survives the failed exec with close-on-exec");
    }
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
    CHECK(binds == 1 && fcntl(bound_environment, F_GETFD) < 0 && errno == EBADF,
        "kernel return retires the first bound environment");
#endif
    CHECK(observed.cancel_rpc_calls == 1 && observed.cancelled_identity == observed.identity &&
        observed.cancelled_attempt == 1 && observed.cancel_rpc_after_cleanup &&
        observed.cancel_rpc_without_exec_signal_block && observed.signal_restore_calls == 1,
        "the modeled peer sees cancellation for attempt one after caller rollback");
    if (failures) return 1;

    // Retire only the peer copies. Do not reset caller observations or the image.
    if (close(server_read) || close(server_image)) setup_failure("retire first peer copies");
    server_read = server_image = -1;
    // Undo the fixture bias on the checked result, not errno left by cleanup.
    int exec_error = (int)(-result - 1000);
    if (report_error) {
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
        selected_finish_failure(observed.attempt);
#endif
        return exec_error;
    }
#ifdef DARLING_TEST_OBSERVED_RETRY
    observer_gate(STDERR_FILENO, 'C', 'R');
#elif defined(DARLING_TEST_SUDO_MONITOR)
    // Keep the predecessor alive until the monitor checks its error socket.
    observer_gate(STDIN_FILENO, 'C', 'R');
#elif defined(DARLING_TEST_EXEC_ERROR_SOCKET)
    if (fcntl(error_socket, F_GETFD) != FD_CLOEXEC ||
        send(error_socket, &exec_error, sizeof(exec_error), 0) != sizeof(exec_error) ||
        recv(error_socket, &start, 1, 0) != 1 || start != 'R')
        setup_failure("exec error socket after rollback");
#endif
    observed.attempt = 2;
    char pid[32], identity[64];
    snprintf(pid, sizeof(pid), "%ld", (long)getpid());
    retry_identity(identity, sizeof(identity), &fixture_identity);
    const char* retry[] = {"guest-program", pid, identity, "", "two words", "caf\xc3\xa9", NULL};
    (void)sys_execve("/guest/program", retry, retry_environment);
    fprintf(stderr, "FAIL: short retry returned to the predecessor\n");
    return 1;
}

static int check_kernel_retry(int argc, char** argv) {
    char pid[32], identity[64];
    CHECK((native_mask() & (exec_mask | retry_mask)) == (exec_mask | retry_mask),
        "the replacement inherits the caller and exec signal blocks");
    if (argc != 7) setup_failure("retry argument count including the loader prefix");
    snprintf(pid, sizeof(pid), "%ld", (long)getpid());
    CHECK(!strcmp(argv[1], "guest-program") && !strcmp(argv[2], pid),
        "short retry reaches the host test image with the same pid and fresh arguments");
    CHECK(!strcmp(argv[4], "") && !strcmp(argv[5], "two words") && !strcmp(argv[6], "caf\xc3\xa9"),
        "empty, spaced and UTF-8 arguments reach the replacement intact");
    dserver_exec_transition_t transition;
    bool present;
    CHECK(dserver_exec_transition_from_env((const char* const*)environ, &transition, &present) &&
        present && transition.process_identity == 91 && transition.attempt == 2,
        "the replacement sees only the fresh modeled attempt");
    int image;
    struct stat st;
    if (!dserver_exec_image_from_env((const char* const*)environ, &image, &present) ||
        !present || fstat(image, &st) != 0) setup_failure("retry image handoff");
    retry_identity(identity, sizeof(identity), &st);
    uint32_t magic;
    CHECK(!strcmp(argv[3], identity) && (fcntl(image, F_GETFL) & O_ACCMODE) == O_RDONLY &&
        pread(image, &magic, sizeof(magic), 0) == sizeof(magic) && magic == MH_MAGIC_64,
        "the short retry inherits the original read-only classification image");
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
    char* cursor = argv[0];
    size_t guest_argc = mldr_remove_loader_argument((size_t)argc, argv);
    const char* expected[] = {"guest-program", pid, identity, "", "two words", "caf\xc3\xa9"};
    bool moved = guest_argc == sizeof(expected) / sizeof(*expected);
    for (size_t i = 0; moved && i < guest_argc; ++i) {
        moved = argv[i] == cursor && !strcmp(cursor, expected[i]);
        cursor += strlen(expected[i]) + 1;
    }
    static const char cleared[sizeof(RETRY_LOADER_ARG)];
    CHECK(moved && !argv[guest_argc] && !memcmp(cursor, cleared, sizeof(cleared)),
        "loader relocation preserves retry strings and pointers and clears the suffix");
    if (failures) return 1;
    int snapshot;
    CHECK(dserver_exec_environment_from_env((const char* const*)environ, &snapshot, &present) &&
        present && restore_retry_environment(snapshot, guest_argc, argv),
        "the loader restores the ordered retry vector and builds the host test stack after closing the snapshot");
    CHECK(guest_entries_absent((const char* const*)environ),
        "the replacement inherits only the fresh sealed guest environment outside native variables");
#ifdef DARLING_TEST_OBSERVED_RETRY
    if (!failures) observer_gate(STDERR_FILENO, 'D', 'Q');
#elif defined(DARLING_TEST_EXEC_ERROR_SOCKET)
    char release;
    if (read(STDIN_FILENO, &release, 1) != 1 || release != 'Q')
        setup_failure("wait for error socket EOF check");
#endif
#endif
#ifdef DARLING_TEST_SUDO_MONITOR
    extern void monitor_replacement(int fd);
    if (!failures) monitor_replacement(STDIN_FILENO);
#endif
    return failures != 0;
}

int main(int argc, char** argv) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    alarm(10);
    if (argc > 0 && !strcmp(argv[0], RETRY_LOADER_ARG))
        return check_kernel_retry(argc, argv);
    bool retry_args = argc == 3;
#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
    if (argc == 4 && !strcmp(argv[3], "--reverse-retirement")) {
        reverse_retirement = true;
        retry_args = true;
    }
#endif
#ifdef DARLING_TEST_OBSERVED_RETRY
    if (retry_args && !strcmp(argv[2], "--observe-retry")) {
        observer_gate(STDOUT_FILENO, 'R', 'E');
        // argv[3] is either the schedule flag or the original terminator.
        execl("/proc/self/exe", argv[0], argv[1], "--kernel-retry", argv[3], (char*)NULL);
        setup_failure("start observed predecessor");
    }
#endif
    bool retry = retry_args && !strcmp(argv[2], "--kernel-retry");
    if (argc != 2 && !retry) { fprintf(stderr, "FAIL expected private fixture directory\n"); return 2; }
    if (snprintf(fixture_path, sizeof(fixture_path), "%s/image", argv[1]) >= (int)sizeof(fixture_path) ||
        snprintf(retired_path, sizeof(retired_path), "%s/retired", argv[1]) >= (int)sizeof(retired_path)) setup_failure("fixture path");
#ifdef DARLING_TEST_SUDO_MONITOR
    extern int run_sudo_monitor(int (*caller)(int, bool));
    if (retry) return run_sudo_monitor(kernel_retry);
#else
    if (retry) return kernel_retry(-1, false);
#endif
    version_and_path_rejection();
    managed_carrier_and_error();
    checkout_and_format_failures();
    early_errors();
    returned_vectors();
    script_native_and_borrowed_state();
#if XNU_EXEC_AFFINITY
    affinity_forwarding();
#endif
    cancellation_write_failure();
    cancellation_rpc_errors();
    returned_state_rollback();
    retained_image_and_reuse();
    image_flag_errors();
    short_images_and_descriptor_zero();
    private_carrier_refusals();
    cleanup_case();
    close(fixture_image);
    if (unlink(fixture_path) != 0) setup_failure("remove final image pathname");
    printf("%s (%u checks, %u failures; host caller controls only)\n", failures ? "FAILED" : "OK", checks, failures);
    return failures != 0;
}
