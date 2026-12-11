/* SPDX-License-Identifier: GPL-3.0-or-later
 * Actual loader/XNU slot readers and loader Admit body, with native descriptor
 * objects and controlled RPC/environment-reader boundaries. No guest launch,
 * privilege transition or independent native-slot authority is simulated.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <darlingserver/exec-startup.h>
#include <conversion/duct_errno.h>
#include <conversion/fcntl/fcntl.h>
#include "loader.h"

static unsigned checks, failures, mask, rpc_calls;
static int injected_slot = -1, injected_error, injections;
static int rpc_error;
static uint32_t rpc_version = DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
static bool rpc_shape;
static int saved[3], saved_flags[3], endpoints[2];
#define CHECK(value, message) do { ++checks; if (!(value)) { ++failures; fprintf(stderr, "FAIL %s\n", message); } } while (0)

static void require(bool value) { if (!value) { perror("standard-slot fixture"); exit(2); } }
static void install_slots(unsigned present) {
    for (int slot = 0; slot < 3; ++slot) {
        if (!(present & (1u << slot))) { close(slot); continue; }
        require(dup2(endpoints[slot != 0], slot) == slot);
        require(fcntl(slot, F_SETFD, slot == 1 ? 0 : FD_CLOEXEC) == 0);
    }
}
static void restore_slots(void) {
    for (int slot = 0; slot < 3; ++slot) {
        if (saved[slot] < 0) { close(slot); continue; }
        require(dup2(saved[slot], slot) == slot);
        require(fcntl(slot, F_SETFD, saved_flags[slot]) == 0);
    }
}
static int fixture_fcntl(int fd, int command, ...) {
    if (command == F_GETFD && fd == injected_slot && injections) {
        --injections; errno = injected_error; return -1;
    }
    if (command == F_GETFD) return fcntl(fd, command);
    va_list arguments; va_start(arguments, command);
    int flags = va_arg(arguments, int); va_end(arguments);
    return fcntl(fd, command, flags);
}
static int fixture_linux_fcntl(int fd, int command) {
    int result = fixture_fcntl(fd, command);
    return result < 0 ? -errno : result;
}
static int read_selected_environment(int fd, char*** result, size_t* count) {
    static char entry[] = "KEEP=value";
    static char* environment[] = {entry, NULL};
    require(fd >= 3);
    *result = environment; *count = 1;
    return 0;
}
static int dserver_rpc_exec_startup(uint64_t identity, uint64_t attempt, int image, int environment,
    int input, int output, int error, uint32_t input_flags, uint32_t output_flags, uint32_t error_flags,
    uint32_t phase, uint32_t capacity, uint32_t* version, uint32_t* disposition,
    uint32_t* length, uint8_t* root) {
    ++rpc_calls;
    rpc_shape = identity == 99 && attempt == 7 && image >= 3 && environment >= 3 &&
        input == (mask & 1 ? 0 : -1) && output == (mask & 2 ? 1 : -1) && error == (mask & 4 ? 2 : -1) &&
        input_flags == (mask & 1 ? DSERVER_EXEC_STANDARD_CLOEXEC : 0) && output_flags == 0 &&
        error_flags == (mask & 4 ? DSERVER_EXEC_STANDARD_CLOEXEC : 0) &&
        phase == dserver_exec_startup_admit && capacity == DSERVER_EXEC_STARTUP_ROOT_CAPACITY - 1;
    if (rpc_error) return rpc_error;
    *version = rpc_version; *disposition = dserver_exec_startup_ordinary_restore;
    *length = 8; memcpy(root, "/runtime", 8);
    return 0;
}

#define fcntl fixture_fcntl
#include "startup-descriptors.inc"
#undef fcntl
#define LINUX_SYSCALL(number, fd, command, unused) fixture_linux_fcntl(fd, command)
#define capture_standard_descriptors capture_xnu_standard_descriptors
#include "xnu-standard-descriptors.inc"
#undef capture_standard_descriptors
#undef LINUX_SYSCALL

static struct load_results selected(void) {
    struct load_results result = {0};
    result.exec_path_is_guest = result.has_exec_transition = result.has_exec_image = result.has_exec_environment = true;
    result.exec_transition = (dserver_exec_transition_t){99, 7};
    result.exec_image_fd = fcntl(endpoints[0], F_DUPFD_CLOEXEC, 32);
    result.exec_environment_fd = fcntl(endpoints[0], F_DUPFD_CLOEXEC, 32);
    require(result.exec_image_fd >= 32 && result.exec_environment_fd >= 32);
    return result;
}

int main(void) {
    for (int slot = 0; slot < 3; ++slot) {
        saved_flags[slot] = fcntl(slot, F_GETFD);
        saved[slot] = saved_flags[slot] < 0 ? -1 : fcntl(slot, F_DUPFD_CLOEXEC, 32);
        require(saved_flags[slot] < 0 || saved[slot] >= 32);
    }
    // Exercise setup with a genuinely closed standard slot. Backing endpoints
    // must remain above2 while every standard-slot combination is installed.
    close(STDIN_FILENO);
    int created[2];
    require(pipe2(created, O_CLOEXEC) == 0);
    for (int index = 0; index < 2; ++index) {
        endpoints[index] = fcntl(created[index], F_DUPFD_CLOEXEC, 32);
        require(endpoints[index] >= 32);
    }
    close(created[0]); close(created[1]);
    for (mask = 0; mask < 8; ++mask) {
        int loader_slots[3], caller_slots[3]; uint32_t loader_flags[3], caller_flags[3];
        struct load_results lr = selected(); int environment = lr.exec_environment_fd;
        install_slots(mask); rpc_calls = 0;
        int first = capture_standard_descriptors(loader_slots, loader_flags);
        int second = capture_xnu_standard_descriptors(caller_slots, caller_flags);
        int status = admit_selected_startup(&lr);
        bool consumed = fcntl(environment, F_GETFD) < 0 && errno == EBADF;
        restore_slots();
        bool slots = first == 0 && second == 0 && !memcmp(loader_slots, caller_slots, sizeof(loader_slots)) &&
            !memcmp(loader_flags, caller_flags, sizeof(loader_flags));
        for (int slot = 0; slot < 3; ++slot)
            slots &= loader_slots[slot] == (mask & (1u << slot) ? slot : -1);
        CHECK(slots, "actual caller and loader readers preserve every open/closed fixed-slot combination");
        CHECK(status == 0 && rpc_calls == 1 && rpc_shape && lr.selected_startup_admitted && consumed &&
            lr.exec_environment_fd == -1 && lr.envc == 1 && !strcmp(lr.root_path, "/runtime"),
            "actual Admit forwards slots and flags and consumes environment only after matched admission");
        close(lr.exec_image_fd);
    }
    mask = 7; install_slots(mask);
    injected_slot = 2; injected_error = EINTR; injections = 1;
    int slots[3]; uint32_t flags[3];
    int first = capture_standard_descriptors(slots, flags);
    injections = 1;
    int second = capture_xnu_standard_descriptors(slots, flags);
    restore_slots();
    CHECK(first == 0 && second == 0 && injections == 0, "both actual producers retry an interrupted slot observation");
    for (unsigned reader = 0; reader < 2; ++reader) {
        install_slots(mask); injected_error = EIO; injections = 1;
        for (int slot = 0; slot < 3; ++slot) { slots[slot] = 71; flags[slot] = 72; }
        int status = reader ? capture_xnu_standard_descriptors(slots, flags) : capture_standard_descriptors(slots, flags);
        restore_slots();
        const int original_slots[3] = {71, 71, 71};
        const uint32_t original_flags[3] = {72, 72, 72};
        CHECK(status == -EIO && !memcmp(slots, original_slots, sizeof(slots)) &&
            !memcmp(flags, original_flags, sizeof(flags)),
            "a failed observation leaves the complete caller output unchanged");
    }
    for (unsigned variant = 0; variant < 3; ++variant) {
        struct load_results lr = selected(); int environment = lr.exec_environment_fd;
        install_slots(mask); rpc_calls = 0;
        injections = variant == 0; injected_error = EIO;
        rpc_error = variant == 1 ? -ESTALE : 0;
        rpc_version = variant == 2 ? DSERVER_EXEC_STARTUP_CONTRACT_VERSION - 1 : DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
        int status = admit_selected_startup(&lr);
        bool retained = fcntl(environment, F_GETFD) >= 0;
        restore_slots();
        CHECK(status == (variant == 0 ? -EIO : variant == 1 ? -ESTALE : -EPROTO) &&
            rpc_calls == (variant == 0 ? 0u : 1u) && retained && !lr.selected_startup_admitted,
            "capture, RPC and old-contract failures cannot publish Admit or consume its environment");
        close(environment); close(lr.exec_image_fd);
    }
    close(endpoints[0]); close(endpoints[1]);
    for (int slot = 0; slot < 3; ++slot) if (saved[slot] >= 0) close(saved[slot]);
    printf("startup descriptor producer checks=%u failures=%u (host controls only)\n", checks, failures);
    return failures != 0;
}
