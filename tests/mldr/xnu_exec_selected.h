/* SPDX-License-Identifier: GPL-3.0-or-later
 * Test-only selected filesystem peer for xnu_exec_transition.c. The caller
 * and sealed environment capture are real. Image preparation and Bind are
 * modeled. The Server retirement methods run in the linked host fixture. */
#include <common/user_memory.h>
#include <xnu_syscall/bsd/helper/misc/exec_environment.h>
#include <darlingserver/readonly-filesystem-protocol.h>

void selected_pending(uint64_t identity, uint64_t attempt, int image, int environment);
int selected_cancel(uint64_t identity, uint64_t attempt, int listener);

#define LINUX_SC_PAGESIZE 30
long native_sysconf(int name) {
    if (name != LINUX_SC_PAGESIZE) setup_failure("unexpected sysconf request");
    return sysconf(_SC_PAGESIZE);
}

/* The separately built memory and environment helpers use the Linux ABI. */
long linux_syscall(long a, long b, long c, long d, long e, long f, int number) {
    long result = syscall(number, a, b, c, d, e, f);
    return result == -1 ? -errno : result;
}

static int darling_readonly_file_route(uint32_t* route) {
    *route = DSERVER_READONLY_FILESYSTEM_ROUTE_MANAGED;
    return 0;
}

static int darling_readonly_exec_probe(void) { return 0; }

static int darling_readonly_prepare_exec(const char* path, size_t length, int* fd, uint64_t* size) {
    if (strcmp(path, "/guest/program") || length != strlen(path)) setup_failure("selected image path");
    *fd = open(fixture_path, O_RDONLY | O_CLOEXEC);
    if (*fd < 0) setup_failure("selected fixture image");
    track(*fd, IMAGE);
    observed.classified_fd = *fd;
    *size = fixture_identity.st_size;
    return 0;
}

static int capture_owned_environment(const char* const* environment, int* descriptor) {
    int result = darling_exec_environment_capture(environment, descriptor);
    if (!result) track(*descriptor, ENVIRONMENT);
    return result;
}
#define darling_exec_environment_capture capture_owned_environment

static const char* first_environment[] = {"ORDINARY_STAGE=first", NULL};
static const char* retry_environment[] = {"ORDINARY_STAGE=retry", NULL};

static bool exact_environment(int fd, const char* expected) {
    uint8_t bytes[128];
    ssize_t count = pread(fd, bytes, sizeof(bytes), 0);
    dserver_exec_environment_layout_t layout;
    return fd >= 3 && count > 0 && (fcntl(fd, F_GETFL) & O_ACCMODE) == O_RDONLY &&
        fcntl(fd, F_GET_SEALS) == (F_SEAL_SEAL | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_WRITE) &&
        dserver_exec_environment_validate(bytes, (size_t)count, &layout) &&
        layout.count == 1 && layout.string_bytes == strlen(expected) + 1 &&
        !memcmp(bytes + DSERVER_EXEC_ENVIRONMENT_HEADER_SIZE, expected, layout.string_bytes);
}

static unsigned binds;
static bool refuse_bind;
static int bound_environment = -1;

static bool slot_matches(int slot, int received, uint32_t flags) {
    int actual = fcntl(slot, F_GETFD);
    if (actual < 0) return errno == EBADF && received == -1 && !flags;
    return received == slot && flags == ((actual & FD_CLOEXEC) ? DSERVER_EXEC_STANDARD_CLOEXEC : 0);
}

static void observe_selected_exec(const char* const* env) {
    int fd;
    bool present;
    if (binds != observed.exec_calls || observed.open_calls || observed.read_calls ||
        observed.expand_calls || observed.xtrace_calls ||
        !dserver_exec_environment_from_env(env, &fd, &present) || !present ||
        fd != bound_environment || fcntl(fd, F_GETFD) != 0)
        setup_failure("selected execution must follow Bind and inherit its environment");
    for (; *env; ++env)
        if (!strncmp(*env, "ORDINARY_STAGE=", sizeof("ORDINARY_STAGE=") - 1))
            setup_failure("guest entry reached native environment");
}
