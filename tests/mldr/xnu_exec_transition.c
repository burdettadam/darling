/* SPDX-License-Identifier: GPL-3.0-or-later
 * Actual XNU sys_execve/helpers with controlled RPC, vchroot, errno and native
 * exec boundaries. Image reads, cancellation pipes and descriptor flags use
 * native objects. No native exec, guest launch or credential commit is run.
 */
#define _GNU_SOURCE
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <linux_premigration/vchroot_expand.h>
#include <darlingserver/exec-transition.h>

/* Public image magic values; this is classification data, not executable code. */
#define MH_MAGIC 0xfeedfaceu
#define MH_CIGAM 0xcefaedfeu
#define MH_MAGIC_64 0xfeedfacfu
#define MH_CIGAM_64 0xcffaedfeu
#define FAT_MAGIC 0xcafebabeu
#define FAT_CIGAM 0xbebafecau
#define BSD_O_RDONLY O_RDONLY
#define LINUX_O_CLOEXEC O_CLOEXEC
#define LINUX_AT_FDCWD AT_FDCWD
#define SIGNAL_SIGEXC_SUSPEND 35
#define SIGNAL_S2C 36
typedef uint64_t linux_sigset_t;
struct linux_sockaddr_un { unsigned short sun_family; char sun_path[108]; };

enum descriptor_kind { IMAGE, PIPE_READ, PIPE_WRITE };
struct descriptor { int fd; enum descriptor_kind kind; bool open; };
static struct descriptor owned[16];
static unsigned owned_count;
static int fixture_image = -1, fixture_lifetime[2] = {-1, -1}, server_read = -1;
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
    bool nofile;
    unsigned path_calls, expand_calls, open_calls, read_calls, pipe_calls;
    unsigned checkout_calls, exec_calls, cancel_calls, block_calls, unblock_calls;
    unsigned xtrace_calls, conversion_calls, bad_close_calls;
    bool checkout_managed, pipe_cloexec, read_closed_at_exec, writer_cloexec_at_exec;
    bool lifetime_open_at_exec, lifetime_inheritable_at_exec;
    uint64_t signal_mask;
    char exec_path[4096];
    char argv[16][512], env[24][512];
    unsigned argc, envc;
} observed;

static void setup_failure(const char* message) {
    fprintf(stderr, "FAIL setup: %s: %s\n", message, strerror(errno));
    exit(2);
}

static void track(int fd, enum descriptor_kind kind) {
    if (fd < 0 || owned_count == sizeof(owned) / sizeof(owned[0])) setup_failure("track descriptor");
    owned[owned_count++] = (struct descriptor){fd, kind, true};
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
    for (unsigned i = 0; i < 2; ++i) {
        if (fixture_lifetime[i] >= 0) close(fixture_lifetime[i]);
        fixture_lifetime[i] = -1;
    }
    owned_count = 0;
}

static void reset_image(const void* bytes, size_t length) {
    cleanup_case();
    memset(&observed, 0, sizeof(observed));
    observed.version = DSERVER_EXEC_PROTOCOL_VERSION;
    observed.path_length = strlen("/runtime/mldr");
    observed.identity = UINT64_C(9385764210123456789);
    observed.attempt = UINT64_C(17293822569102704641);
    observed.exec_error = EACCES;
    if (ftruncate(fixture_image, 0) != 0 || pwrite(fixture_image, bytes, length, 0) != (ssize_t)length ||
        lseek(fixture_image, 0, SEEK_SET) != 0) setup_failure("prepare classification image");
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
    int fd = fcntl(fixture_image, F_DUPFD_CLOEXEC, 0);
    if (fd < 0) setup_failure("duplicate classification image");
    track(fd, IMAGE);
    return fd;
}

static int sys_read_nocancel(int fd, void* output, size_t capacity) {
    ++observed.read_calls;
    if (observed.read_error) return -observed.read_error;
    ssize_t length = read(fd, output, capacity);
    return length < 0 ? -errno : (int)length;
}

static int close_internal(int fd) {
    struct descriptor* item = active(fd);
    if (!item) { ++observed.bad_close_calls; return -EBADF; }
    item->open = false;
    return close(fd) == 0 ? 0 : -errno;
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
    if (snprintf(output, capacity, "/runtime/mldr") >= (int)capacity) setup_failure("loader path capacity");
    *length = observed.path_length;
#if XNU_EXEC_PROTOCOL
    *version = observed.version;
#endif
    return 0;
}

static int dserver_rpc_checkout(int read_fd, bool managed
#if XNU_EXEC_PROTOCOL
    , uint64_t* attempt, uint64_t* identity
#endif
) {
    ++observed.checkout_calls;
    observed.checkout_managed = managed;
    struct descriptor* item = active(read_fd);
    if (!item || item->kind != PIPE_READ) setup_failure("checkout listener descriptor");
    server_read = fcntl(read_fd, F_DUPFD_CLOEXEC, 0);
    if (server_read < 0 || fcntl(server_read, F_SETFL, O_NONBLOCK) < 0) setup_failure("retain server listener");
#if XNU_EXEC_PROTOCOL
    *attempt = observed.attempt;
    *identity = observed.identity;
#endif
    return observed.checkout_error ? -observed.checkout_error : 0;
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
        uint64_t mask = *(const uint64_t*)second;
        if (first == 0) { ++observed.block_calls; observed.signal_mask |= mask; }
        else if (first == 1) { ++observed.unblock_calls; observed.signal_mask &= ~mask; }
        else setup_failure("unexpected signal mask operation");
        return 0;
    }
    if (number == __NR_fcntl) {
        if ((int)first != fixture_lifetime[1] || second != F_SETFD) setup_failure("unexpected native fcntl");
        int result = fcntl((int)first, (int)second, (int)third);
        return result < 0 ? -errno : result;
    }
    if (number == __NR_faccessat) return -ENOENT;
    if (number != __NR_execve) setup_failure("unexpected native syscall");
    ++observed.exec_calls;
    const char* path = (const char*)first;
    if (strlen(path) >= sizeof(observed.exec_path)) setup_failure("outgoing exec path");
    strcpy(observed.exec_path, path);
    capture_vector(observed.argv, 16, &observed.argc, (const char* const*)second);
    capture_vector(observed.env, 24, &observed.envc, (const char* const*)third);
    observed.read_closed_at_exec = true;
    observed.writer_cloexec_at_exec = false;
    for (unsigned i = 0; i < owned_count; ++i) {
        if (owned[i].kind == PIPE_READ && owned[i].open) observed.read_closed_at_exec = false;
        if (owned[i].kind == PIPE_WRITE && owned[i].open)
            observed.writer_cloexec_at_exec = (fcntl(owned[i].fd, F_GETFD) & FD_CLOEXEC) != 0;
    }
    observed.lifetime_open_at_exec = fixture_lifetime[1] >= 0 && fcntl(fixture_lifetime[1], F_GETFD) >= 0;
    observed.lifetime_inheritable_at_exec = observed.lifetime_open_at_exec && !(fcntl(fixture_lifetime[1], F_GETFD) & FD_CLOEXEC);
    return -observed.exec_error;
}

#define NATIVE2(n,a,b) native_call((n),(uintptr_t)(a),(uintptr_t)(b),0,0)
#define NATIVE3(n,a,b,c) native_call((n),(uintptr_t)(a),(uintptr_t)(b),(uintptr_t)(c),0)
#define NATIVE4(n,a,b,c,d) native_call((n),(uintptr_t)(a),(uintptr_t)(b),(uintptr_t)(c),(uintptr_t)(d))
#define SELECT_NATIVE(_1,_2,_3,_4,NAME,...) NAME
#define LINUX_SYSCALL(n,...) SELECT_NATIVE(__VA_ARGS__,NATIVE4,NATIVE3,NATIVE2)(n,__VA_ARGS__)
#include XNU_EXECVE_INC

static const char* arguments[] = {"guest-program", "argument", NULL};
static const char* environment[] = {"KEEP=one", "__mldr_exec=1:17:19", "KEEP=two", "__mldr_exec=bad", "__mldr_exec_extra=keep", NULL};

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
    const uint32_t rejected_versions[] = {0, DSERVER_EXEC_PROTOCOL_VERSION + 1};
    for (unsigned i = 0; i < 2; ++i) {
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
    CHECK(env_count("__mldr_exec=") == 1 && env_contains("__mldr_exec=1:9385764210123456789:17293822569102704641"),
        "the outgoing carrier is exactly the returned Process identity and attempt in their defined order");
    CHECK(!env_contains("__mldr_exec=1:17:19") && !env_contains("__mldr_exec=bad") && env_contains("KEEP=one") &&
        env_contains("KEEP=two") && env_contains("__mldr_exec_extra=keep"), "supplied private carriers are removed while ordinary and similarly named entries survive");
    CHECK(strcmp(environment[1], "__mldr_exec=1:17:19") == 0 && strcmp(environment[3], "__mldr_exec=bad") == 0,
        "carrier replacement leaves the caller's environment strings unchanged");
    CHECK(strcmp(observed.exec_path, "/runtime/mldr") == 0 && observed.argc == 3 &&
        strcmp(observed.argv[0], "/runtime/mldr!/mapped/guest/program") == 0 && strcmp(observed.argv[1], "guest-program") == 0 &&
        strcmp(observed.argv[2], "argument") == 0,
        "managed argument routing retains the original guest program arguments");
    CHECK(observed.pipe_cloexec && observed.read_closed_at_exec && observed.writer_cloexec_at_exec,
        "checkout descriptors are close-on-exec and the caller's read end is closed before native exec");
    CHECK(observed.cancel_calls == 1 && observed.block_calls == 1 && observed.unblock_calls == 1 && observed.signal_mask == 0 && observed.xtrace_calls == 1,
        "returned native failure cancels once and balances this invocation's signal-mask operations");
    check_return_cleanup(true, "returned native failure closes every caller-owned descriptor");

    reset_macho(); observed.identity = UINT64_MAX - 1; observed.attempt = UINT64_MAX;
    (void)sys_execve("/guest/program", arguments, NULL);
    CHECK(env_count("__mldr_exec=") == 1 && env_contains("__mldr_exec=1:18446744073709551614:18446744073709551615"),
        "wide identities are formatted completely with a null incoming environment");
    check_return_cleanup(true, "wide identity formatting retains returned-error cleanup");
}

static void checkout_and_format_failures(void) {
    reset_macho(); observed.checkout_error = EAGAIN;
    CHECK(sys_execve("/guest/program", arguments, environment) == -EAGAIN - 1000 && observed.checkout_calls == 1 && observed.exec_calls == 0,
        "checkout failure returns its converted error without attempting native exec");
    CHECK(observed.cancel_calls == 1 && observed.block_calls == 0 && observed.xtrace_calls == 0,
        "a possibly prepared failed checkout is cancelled before loader handoff");
    check_return_cleanup(true, "checkout failure closes both local listener endpoints");
    for (unsigned field = 0; field < 2; ++field) {
        reset_macho();
        if (field == 0) observed.identity = 0; else observed.attempt = 0;
        CHECK(sys_execve("/guest/program", arguments, environment) == -EPROTO && observed.checkout_calls == 1 && observed.exec_calls == 0,
            "an incomplete returned transition tuple is rejected after checkout");
        CHECK(observed.cancel_calls == 1 && observed.block_calls == 0 && observed.xtrace_calls == 0,
            "tuple rejection cancels without entering native exec preparation");
        check_return_cleanup(true, "tuple rejection closes all caller-owned descriptors");
    }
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
    CHECK(env_count("__mldr_exec=") == 1 && env_contains("__mldr_exec=1:9385764210123456789:17293822569102704641"),
        "scripts receive the same exact newly issued carrier contract");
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
    CHECK(observed.envc == 5 && env_contains("__mldr_exec=1:17:19") && env_contains("__mldr_exec=bad"),
        "the scoped change preserves existing non-managed environment forwarding");
    check_return_cleanup(true, "non-managed returned failure retains cancellation and descriptor cleanup");

    reset_macho(); observed.nofile = true;
    if (pipe2(fixture_lifetime, O_CLOEXEC) < 0) setup_failure("borrowed lifetime pipe");
    (void)sys_execve("/guest/program", arguments, environment);
    char lifetime[64];
    snprintf(lifetime, sizeof(lifetime), "__mldr_lifetime_pipe=%d", fixture_lifetime[1]);
    CHECK(env_contains(lifetime) && env_contains("__mldr_nofile=128,256") && observed.lifetime_open_at_exec && observed.lifetime_inheritable_at_exec,
        "existing borrowed lifetime and nofile handoff coexist with the new carrier");
    CHECK(fcntl(fixture_lifetime[1], F_GETFD) >= 0, "returned failure does not close the borrowed lifetime descriptor");
    check_return_cleanup(true, "borrowed handoff still closes all descriptors owned by this exec attempt");
}

static void cancellation_write_failure(void) {
    reset_macho(); observed.exec_error = ENOEXEC; observed.cancel_error = EPIPE;
    CHECK(sys_execve("/guest/program", arguments, environment) == -ENOEXEC - 1000 && observed.cancel_calls == 1,
        "failure to write cancellation does not overwrite the native exec error");
    check_return_cleanup(false, "failed cancellation write still closes the local endpoints");
    unsigned char byte;
    CHECK(server_read >= 0 && read(server_read, &byte, 1) == 0,
        "the write-failure control records EOF rather than claiming delivered cancellation");
}

int main(int argc, char** argv) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    alarm(10);
    if (argc != 2) { fprintf(stderr, "FAIL expected private fixture directory\n"); return 2; }
    char path[4096];
    if (snprintf(path, sizeof(path), "%s/image", argv[1]) >= (int)sizeof(path)) setup_failure("fixture path");
    fixture_image = open(path, O_CREAT | O_EXCL | O_RDWR | O_CLOEXEC, 0600);
    if (fixture_image < 0 || unlink(path) != 0) setup_failure("create private image");
    version_and_path_rejection();
    managed_carrier_and_error();
    checkout_and_format_failures();
    early_errors();
    script_native_and_borrowed_state();
    cancellation_write_failure();
    cleanup_case();
    close(fixture_image);
    printf("%s (%u checks, %u failures; host caller controls only)\n", failures ? "FAILED" : "OK", checks, failures);
    return failures != 0;
}
