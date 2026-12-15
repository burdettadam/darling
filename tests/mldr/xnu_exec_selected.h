/* SPDX-License-Identifier: GPL-3.0-or-later
 * Test-only selected filesystem peer for xnu_exec_transition.c. The caller
 * and sealed environment capture are real. Image preparation and Bind are
 * modeled. The Server retirement methods run in the linked host fixture. */
#include <common/user_memory.h>
#include <xnu_syscall/bsd/helper/misc/exec_environment.h>
#include <darlingserver/readonly-filesystem-protocol.h>
#include "exec_target.h"
#include "initial_image.h"
#include "selected_environment.inc"

void selected_pending(uint64_t identity, uint64_t attempt, int image, int environment);
int selected_cancel(uint64_t identity, uint64_t attempt, int listener, bool listener_first);
void selected_finish_failure(uint64_t attempt);
bool check_retry_stack(size_t argc, char** argv, size_t envc, char** envp);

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

static const char* first_environment[] = {
    "ORDINARY_STAGE=first", "ORDINARY_DUP=one", "ORDINARY_EMPTY=",
    "ORDINARY_TEXT=two words", "ORDINARY_DUP=two", NULL
};
static const char* retry_environment[] = {
    "ORDINARY_STAGE=retry", "ORDINARY_DUP=two", "ORDINARY_TEXT=a\tb",
    "ORDINARY_EMPTY=", "ORDINARY_DUP=one", NULL
};

static bool exact_environment(int fd, const char* const* expected) {
    uint8_t bytes[128];
    struct stat st;
    dserver_exec_environment_layout_t layout;
    if (fd < 3 || (fcntl(fd, F_GETFL) & O_ACCMODE) != O_RDONLY ||
        fcntl(fd, F_GET_SEALS) != (F_SEAL_SEAL | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_WRITE) ||
        fstat(fd, &st) || st.st_size <= 0 || st.st_size > (off_t)sizeof(bytes) ||
        pread(fd, bytes, (size_t)st.st_size, 0) != st.st_size ||
        !dserver_exec_environment_validate(bytes, (size_t)st.st_size, &layout))
        return false;

    /* The validator checked the entry count and final terminator. */
    const char* entry = (const char*)bytes + DSERVER_EXEC_ENVIRONMENT_HEADER_SIZE;
    for (uint32_t i = 0; i < layout.count; ++i) {
        if (!expected[i] || strcmp(entry, expected[i])) return false;
        entry += strlen(entry) + 1;
    }
    return expected[layout.count] == NULL;
}

static bool guest_entries_absent(const char* const* env) {
    for (; *env; ++env)
        if (!strncmp(*env, "ORDINARY_", sizeof("ORDINARY_") - 1)) return false;
    return true;
}

/* Like mldr, release the inherited descriptor before using the guest strings. */
static bool restore_retry_environment(int fd, size_t argc, char** argv) {
    char** restored = NULL;
    size_t count = 0;
    if (fd < 3) return false;
    bool decoded = exact_environment(fd, retry_environment) &&
        read_selected_environment(fd, &restored, &count) == 0;
    int closed = close(fd);
    if (!decoded || !restored || restored == environ) return false;
    bool matches = closed == 0 && count == sizeof(retry_environment) / sizeof(*retry_environment) - 1 &&
        restored[count] == NULL;
    for (size_t i = 0; matches && i < count; ++i)
        matches = restored[i] && !strcmp(restored[i], retry_environment[i]);
    if (matches) matches = check_retry_stack(argc, argv, count, restored);
    free(restored);
    return matches;
}

static unsigned binds;
static bool refuse_bind;
static bool reverse_retirement;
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
    if (!guest_entries_absent(env)) setup_failure("guest entry reached native environment");
}
