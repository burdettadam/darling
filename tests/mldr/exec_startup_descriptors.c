/* SPDX-License-Identifier: GPL-3.0-or-later
 * Actual loader/XNU slot readers and loader Admit body, with native descriptor
 * objects and controlled RPC/environment-reader boundaries. No guest launch,
 * privilege transition or independent native-slot authority is simulated.
 * Opted-in plan controls transfer real SCM_RIGHTS and use the production
 * native installer; the Server/observer calls remain controlled boundaries.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <darlingserver/exec-startup.h>
#if MLDR_HAS_STANDARD_PLAN
static unsigned native_installations;
static int counted_install_dup2(int source, int destination) {
    ++native_installations;
    return dup2(source, destination);
}
#define dup2 counted_install_dup2
#include <darlingserver/native-standard-descriptors.h>
#undef dup2
#endif
#include <conversion/duct_errno.h>
#include <conversion/fcntl/fcntl.h>
#include "loader.h"

static unsigned checks, failures, mask, rpc_calls;
static int injected_slot = -1, injected_error, injections;
static int rpc_error, environment_error;
static uint32_t rpc_version = DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
static bool rpc_shape;
static int saved[3], saved_flags[3], endpoints[2];
#if MLDR_HAS_STANDARD_PLAN
static bool preserve_plan, rpc_signals_blocked, received_low;
static int channel[2], last_rights[3] = {-1, -1, -1};
static int confirm_error, signal_block_error, signal_restore_error, recapture_error;
enum reply_fault { REPLY_VALID, REPLY_BAD_MASK, REPLY_UNKNOWN_KIND, REPLY_WRONG_SOURCE, REPLY_REOPEN,
    REPLY_CONFIRM_ROOT, REPLY_CONFIRM_RIGHT, REPLY_ERROR_WITH_RIGHTS, REPLY_DEFAULT_RIGHT };
static enum reply_fault reply_fault;
#endif
#define CHECK(value, message) do { ++checks; if (!(value)) { ++failures; fprintf(stderr, "FAIL %s\n", message); } } while (0)

static void require(bool value) { if (!value) { perror("standard-slot fixture"); exit(2); } }
#if MLDR_HAS_STARTUP_DIAGNOSTICS
static unsigned diagnostic_lines;
static char diagnostic[128];
static int fixture_startup_fprintf(FILE* stream, const char* format, ...) {
    require(stream == stderr);
    ++diagnostic_lines;
    va_list arguments; va_start(arguments, format);
    int length = vsnprintf(diagnostic, sizeof(diagnostic), format, arguments);
    va_end(arguments);
    require(length >= 0 && (size_t)length < sizeof(diagnostic));
    return length;
}
static void check_startup_diagnostic(const char* stage, int code) {
    if (!stage) {
        CHECK(diagnostic_lines == 0, "successful admission emits no failure diagnostic");
        return;
    }
    char expected[128];
    int length = snprintf(expected, sizeof(expected),
        "Selected loader startup failed: phase=%s error=%d\n", stage, code);
    CHECK(length > 0 && (size_t)length < sizeof(expected) && diagnostic_lines == 1 &&
        !strcmp(diagnostic, expected), "one bounded diagnostic preserves the actual failed stage and returned error");
}
#else
#define check_startup_diagnostic(stage, code) ((void)0)
#endif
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
    if (command == F_GETFD || command == F_GETFL) return fcntl(fd, command);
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
    if (environment_error) return environment_error;
    *result = environment; *count = 1;
    return 0;
}
#if MLDR_HAS_STANDARD_PLAN
static uint64_t native_signal_mask(void) {
    uint64_t result;
    require(syscall(SYS_rt_sigprocmask, SIG_SETMASK, NULL, &result, sizeof(result)) == 0);
    return result;
}
static long fixture_sigmask_syscall(long number, int operation, const uint64_t* set,
    uint64_t* previous, size_t size) {
    require(number == SYS_rt_sigprocmask && size == sizeof(uint64_t));
    int error = operation == SIG_BLOCK ? signal_block_error : signal_restore_error;
    if (error) { errno = error; return -1; }
    return syscall(number, operation, set, previous, size);
}
static void transfer_rights(unsigned present, int result[3], bool wrong_source) {
    int sources[3]; size_t count = 0;
    for (unsigned slot = 0; slot < 3; ++slot)
        if (present & (1u << slot)) sources[count++] = wrong_source && slot == 2 ? endpoints[0] : (int)slot;
    if (!count) return;
    int reopened = -1;
    if (reply_fault == REPLY_REOPEN) {
        require(present == 7);
        reopened = open("/dev/null", O_WRONLY | O_CLOEXEC);
        require(reopened >= 3);
        sources[2] = reopened;
    }
    char byte = 'P';
    struct iovec iov = {&byte, 1};
    union { struct cmsghdr align; unsigned char bytes[CMSG_SPACE(sizeof(sources))]; } control = {0};
    struct msghdr message = {0};
    message.msg_iov = &iov; message.msg_iovlen = 1;
    message.msg_control = control.bytes; message.msg_controllen = CMSG_SPACE(count * sizeof(int));
    struct cmsghdr* header = CMSG_FIRSTHDR(&message);
    header->cmsg_level = SOL_SOCKET; header->cmsg_type = SCM_RIGHTS;
    header->cmsg_len = CMSG_LEN(count * sizeof(int));
    memcpy(CMSG_DATA(header), sources, count * sizeof(int));
    require(sendmsg(channel[0], &message, MSG_NOSIGNAL) == 1);
    if (reopened >= 0) close(reopened);
    memset(&control, 0, sizeof(control)); message.msg_controllen = sizeof(control);
    require(recvmsg(channel[1], &message, MSG_CMSG_CLOEXEC) == 1 &&
        !(message.msg_flags & (MSG_TRUNC | MSG_CTRUNC)));
    header = CMSG_FIRSTHDR(&message);
    require(header && header->cmsg_level == SOL_SOCKET && header->cmsg_type == SCM_RIGHTS &&
        header->cmsg_len == CMSG_LEN(count * sizeof(int)) && !CMSG_NXTHDR(&message, header));
    memcpy(sources, CMSG_DATA(header), count * sizeof(int));
    count = 0;
    for (unsigned slot = 0; slot < 3; ++slot) {
        if (!(present & (1u << slot))) continue;
        result[slot] = sources[count++];
        last_rights[slot] = result[slot];
        received_low |= result[slot] < 3;
    }
}
static bool returned_rights_closed(void) {
    for (unsigned slot = 0; slot < 3; ++slot)
        if (last_rights[slot] >= 0 && !(fcntl(last_rights[slot], F_GETFD) < 0 && errno == EBADF)) return false;
    return true;
}
static void reset_plan(void) {
    preserve_plan = true; reply_fault = REPLY_VALID;
    rpc_error = confirm_error = signal_block_error = signal_restore_error = recapture_error = environment_error = 0;
    rpc_calls = 0; rpc_version = DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
    native_installations = 0;
    rpc_signals_blocked = received_low = false;
    for (unsigned slot = 0; slot < 3; ++slot) last_rights[slot] = -1;
}
static void clear_standard_cloexec(void) {
    for (unsigned slot = 0; slot < 3; ++slot)
        if (mask & (1u << slot)) require(fcntl(slot, F_SETFD, 0) == 0);
}
#endif
static int dserver_rpc_exec_startup(uint64_t identity, uint64_t attempt, int image, int environment,
    int input, int output, int error, uint32_t input_flags, uint32_t output_flags, uint32_t error_flags,
    uint32_t phase, uint32_t capacity, uint32_t* version, uint32_t* disposition,
    uint32_t* length, uint8_t* root
#if MLDR_HAS_STANDARD_PLAN
    , uint32_t* plan_kind, uint32_t* plan_mask, int* plan_input, int* plan_output, int* plan_error
#endif
    ) {
    ++rpc_calls;
    uint32_t expected_input_flags = mask & 1 ? DSERVER_EXEC_STANDARD_CLOEXEC : 0;
    uint32_t expected_error_flags = mask & 4 ? DSERVER_EXEC_STANDARD_CLOEXEC : 0;
    uint32_t expected_phase = dserver_exec_startup_admit;
#if MLDR_HAS_STANDARD_PLAN
    if (preserve_plan) expected_input_flags = expected_error_flags = 0;
    if (rpc_calls > 1) expected_phase = dserver_exec_startup_confirm;
    const uint64_t blocked = UINT64_MAX & ~(UINT64_C(1) << (SIGKILL - 1)) & ~(UINT64_C(1) << (SIGSTOP - 1));
    bool signal_mask_ok = native_signal_mask() == blocked;
    rpc_signals_blocked = rpc_calls == 1 ? signal_mask_ok : rpc_signals_blocked && signal_mask_ok;
    *plan_kind = dserver_exec_standard_plan_none; *plan_mask = 0;
    *plan_input = *plan_output = *plan_error = -1;
#endif
    bool shape = identity == 99 && attempt == 7 && image >= 3 && environment >= 3 &&
        input == (mask & 1 ? 0 : -1) && output == (mask & 2 ? 1 : -1) && error == (mask & 4 ? 2 : -1) &&
        input_flags == expected_input_flags && output_flags == 0 && error_flags == expected_error_flags &&
        phase == expected_phase && capacity == DSERVER_EXEC_STARTUP_ROOT_CAPACITY - 1;
    rpc_shape = rpc_calls == 1 ? shape : rpc_shape && shape;
    if (rpc_error) return rpc_error;
    *version = rpc_version; *disposition = dserver_exec_startup_ordinary_restore;
    *length = 8; memcpy(root, "/runtime", 8);
#if MLDR_HAS_STANDARD_PLAN
    int returned[3] = {-1, -1, -1};
    if (preserve_plan && phase == dserver_exec_startup_admit) {
        *plan_kind = reply_fault == REPLY_UNKNOWN_KIND ? 99 : dserver_exec_standard_plan_preserve;
        *plan_mask = reply_fault == REPLY_BAD_MASK ? mask ^ 1u : mask;
        transfer_rights(mask, returned, reply_fault == REPLY_WRONG_SOURCE);
    } else if (phase == dserver_exec_startup_confirm) {
        if (confirm_error) return confirm_error;
        if (reply_fault == REPLY_CONFIRM_ROOT) root[1] = 'x';
        if (reply_fault == REPLY_CONFIRM_RIGHT) transfer_rights(mask & (0u - mask), returned, false);
    } else if (reply_fault == REPLY_DEFAULT_RIGHT) {
        transfer_rights(mask & (0u - mask), returned, false);
    }
    *plan_input = returned[0]; *plan_output = returned[1]; *plan_error = returned[2];
    if (reply_fault == REPLY_ERROR_WITH_RIGHTS) return -EIO;
    if (phase == dserver_exec_startup_admit && recapture_error) {
        injected_slot = 2; injected_error = recapture_error; injections = 1;
    }
#endif
    return 0;
}

#define fcntl fixture_fcntl
#if MLDR_HAS_STANDARD_PLAN
#define syscall fixture_sigmask_syscall
#if MLDR_HAS_EXEC_GUARD
#define dserver_rpc_exec_complete(identity, attempt) ((identity) == 99 && (attempt) == 7 ? 0 : -ESTALE)
#include "exec_guard.h"
#undef dserver_rpc_exec_complete
static struct mldr_exec_guard exec_guard;
#endif
#endif
#if MLDR_HAS_STARTUP_DIAGNOSTICS
#define fprintf fixture_startup_fprintf
#endif
#include "startup-descriptors.inc"
#undef fprintf
#undef syscall
#undef fcntl
#if MLDR_HAS_EXEC_GUARD
// Each case models a fresh loader. A failed loader exits with signals
// blocked, so only the fixture restores its own mask between cases.
static int guarded_startup(struct load_results* lr) {
    const uint64_t prior = native_signal_mask();
    exec_guard = (struct mldr_exec_guard){0};
    int error = mldr_exec_guard_begin(&exec_guard, &lr->exec_transition);
    if (!error) error = admit_selected_startup(lr);
    if (!error) error = mldr_exec_guard_complete(&exec_guard, &lr->exec_transition);
    if (error) require(syscall(SYS_rt_sigprocmask, SIG_SETMASK, &prior, NULL, sizeof(prior)) == 0);
    return error;
}
#define admit_selected_startup guarded_startup
#endif
#define LINUX_SYSCALL(number, fd, command, unused) fixture_linux_fcntl(fd, command)
#define capture_standard_descriptors capture_xnu_standard_descriptors
#include "xnu-standard-descriptors.inc"
#undef capture_standard_descriptors
#undef LINUX_SYSCALL

static struct load_results selected(void) {
#if MLDR_HAS_STARTUP_DIAGNOSTICS
    diagnostic_lines = 0; diagnostic[0] = '\0';
#endif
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
#if MLDR_HAS_STANDARD_PLAN
    require(socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, created) == 0);
    for (unsigned index = 0; index < 2; ++index) {
        channel[index] = fcntl(created[index], F_DUPFD_CLOEXEC, 32);
        require(channel[index] >= 32);
    }
    close(created[0]); close(created[1]);
#endif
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
        check_startup_diagnostic(NULL, 0);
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
        check_startup_diagnostic(variant == 0 ? "slot-capture" : variant == 1 ? "admit-rpc" : "admit-reply", status);
        close(environment); close(lr.exec_image_fd);
    }
#if MLDR_HAS_STANDARD_PLAN
    const uint64_t original_signal_mask = native_signal_mask();
    const uint64_t prior_signal_mask = original_signal_mask | (UINT64_C(1) << (SIGUSR1 - 1));
    require(syscall(SYS_rt_sigprocmask, SIG_SETMASK, &prior_signal_mask, NULL, sizeof(prior_signal_mask)) == 0);
    for (mask = 0; mask < 8; ++mask) {
        reset_plan();
        struct load_results lr = selected(); int environment = lr.exec_environment_fd;
        install_slots(mask); clear_standard_cloexec();
        int status = admit_selected_startup(&lr);
        int actual[3]; uint32_t actual_flags[3];
        bool layout = capture_standard_descriptors(actual, actual_flags) == 0;
        unsigned installed = 0;
        for (unsigned slot = 0; slot < 3; ++slot) {
            layout &= actual[slot] == (mask & (1u << slot) ? (int)slot : -1) && !actual_flags[slot];
            installed += !!(mask & (1u << slot));
        }
        bool consumed = fcntl(environment, F_GETFD) < 0 && errno == EBADF;
        bool released = returned_rights_closed();
        restore_slots();
        CHECK(status == 0 && layout && rpc_calls == 2 && rpc_shape && rpc_signals_blocked &&
            lr.selected_startup_admitted && consumed && released && native_installations == installed &&
            received_low == (mask != 0 && mask != 7) && native_signal_mask() == prior_signal_mask,
            "actual plan and Confirm preserve every fixed-slot layout, low incoming rights and saved signal mask");
        check_startup_diagnostic(NULL, 0);
        close(lr.exec_image_fd);
    }
    // A second open has identical inode, device, mode and status flags, but
    // cannot preserve the original open file description across exec.
    {
        reset_plan(); mask = 7; reply_fault = REPLY_REOPEN;
        struct load_results candidate = selected();
        int environment = candidate.exec_environment_fd;
        install_slots(mask); clear_standard_cloexec();
        int original = open("/dev/null", O_WRONLY | O_CLOEXEC);
        require(original >= 3 && dup2(original, 2) == 2);
        close(original);
        int result = admit_selected_startup(&candidate);
        bool released = returned_rights_closed();
        restore_slots();
        CHECK(result == -ESTALE && rpc_calls == 1 && !native_installations && released &&
            !candidate.selected_startup_admitted && native_signal_mask() == prior_signal_mask,
            "a separate open of the same device is refused before any standard slot is replaced");
        check_startup_diagnostic("plan-install", result);
        if (result < 0) close(environment);
        close(candidate.exec_image_fd);
    }
    const enum reply_fault preparation_faults[] = {REPLY_BAD_MASK, REPLY_UNKNOWN_KIND,
        REPLY_WRONG_SOURCE, REPLY_ERROR_WITH_RIGHTS};
    for (unsigned variant = 0; variant < sizeof(preparation_faults) / sizeof(preparation_faults[0]); ++variant) {
        reset_plan(); mask = 7; reply_fault = preparation_faults[variant];
        struct load_results lr = selected(); int environment = lr.exec_environment_fd;
        install_slots(mask); clear_standard_cloexec();
        int status = admit_selected_startup(&lr);
        bool released = returned_rights_closed(), retained = fcntl(environment, F_GETFD) >= 0;
        restore_slots();
        int expected = reply_fault == REPLY_WRONG_SOURCE ? -ESTALE :
            reply_fault == REPLY_ERROR_WITH_RIGHTS ? -EIO : -EPROTO;
        CHECK(status == expected && rpc_calls == 1 && native_installations == 0 && released && retained &&
            !lr.selected_startup_admitted && native_signal_mask() == prior_signal_mask,
            "invalid complete plans and failed replies release real rights before any native installation");
        check_startup_diagnostic(reply_fault == REPLY_WRONG_SOURCE ? "plan-install" :
            reply_fault == REPLY_ERROR_WITH_RIGHTS ? "admit-rpc" : "plan-shape", status);
        close(environment); close(lr.exec_image_fd);
    }
    for (unsigned variant = 0; variant < 3; ++variant) {
        reset_plan(); mask = 7;
        if (variant == 0) confirm_error = -ESTALE;
        else reply_fault = variant == 1 ? REPLY_CONFIRM_ROOT : REPLY_CONFIRM_RIGHT;
        struct load_results lr = selected(); int environment = lr.exec_environment_fd;
        install_slots(mask); clear_standard_cloexec();
        int status = admit_selected_startup(&lr);
        bool released = returned_rights_closed(), retained = fcntl(environment, F_GETFD) >= 0;
        restore_slots();
        CHECK(status == (variant == 0 ? -ESTALE : -EPROTO) && rpc_calls == 2 && native_installations == 3 &&
            rpc_signals_blocked && released && retained && !lr.selected_startup_admitted &&
            native_signal_mask() == prior_signal_mask,
            "failed or mismatched Confirm cannot restore the guest environment or publish admission");
        check_startup_diagnostic(variant == 0 ? "confirm-rpc" : "confirm-reply", status);
        close(environment); close(lr.exec_image_fd);
    }
    reset_plan(); mask = 7;
    struct load_results lr = selected(); int environment = lr.exec_environment_fd;
    install_slots(mask);
    int status = admit_selected_startup(&lr);
    bool retained = fcntl(environment, F_GETFD) >= 0, released = returned_rights_closed();
    bool flags_unchanged = fcntl(0, F_GETFD) == FD_CLOEXEC && fcntl(2, F_GETFD) == FD_CLOEXEC;
    restore_slots();
    CHECK(status == -EPROTO && rpc_calls == 1 && native_installations == 0 && flags_unchanged &&
        retained && released && !lr.selected_startup_admitted,
        "opted-in post-exec plan refuses CLOEXEC aliases without changing ordinary default handling");
    check_startup_diagnostic("plan-shape", status);
    close(environment); close(lr.exec_image_fd);

    reset_plan(); preserve_plan = false; reply_fault = REPLY_DEFAULT_RIGHT;
    lr = selected(); environment = lr.exec_environment_fd;
    install_slots(mask);
    status = admit_selected_startup(&lr);
    released = returned_rights_closed();
    restore_slots();
    CHECK(status == -EPROTO && rpc_calls == 1 && !native_installations && released && !lr.selected_startup_admitted,
        "a no-plan response carrying an owned right is refused and cleaned up");
    check_startup_diagnostic("plan-shape", status);
    close(environment); close(lr.exec_image_fd);

    for (unsigned variant = 0; variant < 2; ++variant) {
        reset_plan();
        if (variant == 0) signal_block_error = EIO; else signal_restore_error = EIO;
        lr = selected(); environment = lr.exec_environment_fd;
        install_slots(mask); clear_standard_cloexec();
        status = admit_selected_startup(&lr);
        retained = fcntl(environment, F_GETFD) >= 0;
        // The injected native restoration error deliberately leaves the
        // temporary mask in force; only this control restores its own state.
        require(syscall(SYS_rt_sigprocmask, SIG_SETMASK, &prior_signal_mask, NULL, sizeof(prior_signal_mask)) == 0);
        restore_slots();
#if MLDR_HAS_EXEC_GUARD
        CHECK(status == -EIO && rpc_calls == (variant == 0 ? 0u : 2u) &&
            retained == (variant == 0) && lr.selected_startup_admitted == (variant != 0),
            "mask failures stop the loader at entry or after completion");
        if (retained) close(environment);
        close(lr.exec_image_fd);
#else
        CHECK(status == -EIO && rpc_calls == (variant == 0 ? 0u : 2u) && retained && !lr.selected_startup_admitted,
            "checked signal block and restore errors terminate admission before guest environment publication");
        check_startup_diagnostic(variant == 0 ? "signal-block" : "signal-restore", status);
        close(environment); close(lr.exec_image_fd);
#endif
    }

#if MLDR_HAS_STARTUP_DIAGNOSTICS
    for (unsigned variant = 0; variant < 4; ++variant) {
        reset_plan(); mask = 7;
        lr = selected(); environment = lr.exec_environment_fd;
        install_slots(mask); clear_standard_cloexec();
        if (variant == 0) close(environment);
        else if (variant == 1) recapture_error = EIO;
        else if (variant == 2) environment_error = -EBADMSG;
        else { rpc_error = -ESTALE; signal_restore_error = EIO; }
        status = admit_selected_startup(&lr);
        retained = variant == 0 || fcntl(environment, F_GETFD) >= 0;
        require(syscall(SYS_rt_sigprocmask, SIG_SETMASK, &prior_signal_mask, NULL, sizeof(prior_signal_mask)) == 0);
        restore_slots();
        const int errors[] = {-EBADF, -EIO, -EBADMSG, -ESTALE};
        const unsigned calls[] = {0, 1, 2, 1};
        const char* stages[] = {"environment-fd", "slot-recapture", "environment-read", "admit-rpc"};
        CHECK(status == errors[variant] && rpc_calls == calls[variant] && retained &&
            returned_rights_closed() && !lr.selected_startup_admitted,
            "diagnostics preserve early and late failures, retained owners, and first-error precedence");
        check_startup_diagnostic(stages[variant], status);
        if (variant != 0) close(environment);
        close(lr.exec_image_fd);
    }
#endif

    reset_plan(); mask = 1;
    lr = selected();
    int file = memfd_create("ordinary-standard-plan", MFD_CLOEXEC);
    require(file >= 3 && write(file, "abcdef", 6) == 6 && lseek(file, 2, SEEK_SET) == 2);
    require(fcntl(file, F_SETFL, O_APPEND | O_NONBLOCK) == 0);
    require(dup2(file, 0) == 0); close(1); close(2);
    int original_flags = fcntl(file, F_GETFL);
    status = admit_selected_startup(&lr);
    char byte = 0;
    bool shared_offset = read(0, &byte, 1) == 1 && byte == 'c' && lseek(file, 0, SEEK_CUR) == 3;
    bool shared_flags = fcntl(0, F_GETFL) == original_flags && fcntl(file, F_GETFL) == original_flags;
    restore_slots();
    CHECK(status == 0 && rpc_calls == 2 && rpc_shape && shared_offset && shared_flags,
        "real SCM_RIGHTS plan preserves the original regular-file open description offset and status flags");
    close(file); close(lr.exec_image_fd);

    for (unsigned variant = 0; variant < 2; ++variant) {
        reset_plan(); mask = 2;
        if (variant) reply_fault = REPLY_UNKNOWN_KIND;
        lr = selected(); environment = lr.exec_environment_fd;
        int pipe_fds[2]; require(pipe2(pipe_fds, O_CLOEXEC | O_NONBLOCK) == 0);
        require(pipe_fds[0] >= 3 && pipe_fds[1] >= 3 && dup2(pipe_fds[1], 1) == 1);
        close(pipe_fds[1]); close(0); close(2);
        status = admit_selected_startup(&lr);
        close(1);
        bool eof = read(pipe_fds[0], &byte, 1) == 0;
        released = returned_rights_closed();
        restore_slots();
        CHECK(status == (variant ? -EPROTO : 0) && eof && released &&
            native_signal_mask() == prior_signal_mask,
            "successful and refused plans retain no extra pipe writer after the actual standard alias closes");
        close(pipe_fds[0]); close(lr.exec_image_fd);
        if (variant) close(environment);
    }
    require(syscall(SYS_rt_sigprocmask, SIG_SETMASK, &original_signal_mask, NULL, sizeof(original_signal_mask)) == 0);
    close(channel[0]); close(channel[1]);
#endif
    close(endpoints[0]); close(endpoints[1]);
    for (int slot = 0; slot < 3; ++slot) if (saved[slot] >= 0) close(saved[slot]);
    printf("startup descriptor producer checks=%u failures=%u (host controls only)\n", checks, failures);
    return failures != 0;
}
