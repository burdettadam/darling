/* SPDX-License-Identifier: GPL-3.0-or-later
 * Fixed native experiment. The gate and generations are deliberately a model;
 * native_fork.c, socket_bitmap.c, libc callbacks, ptrace and process death are real.
 * No Darling Process, credential setter, registration or acceptance path runs.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/ptrace.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <linux/audit.h>
#include <linux/ptrace.h>
#include "socket_bitmap.h"
#include "elfcalls/native_fork.h"

enum mode { PREPARE, ENTRY, KILL_BEFORE_CREATE, KILL_BEFORE_MESSAGE, KILL_AFTER_RECORD, CASES };
static const char* const case_names[] = {
    "prepare_cycle", "syscall_entry", "kill_before_creation",
    "kill_before_event_message", "kill_after_recorded_birth"
};

struct shared {
    atomic_int ready, start, gate, owner_tid, worker_tid, fixture_error;
    atomic_int worker_holds_mutex, pre_go, pre_entered, pre_parked, pre_done;
    atomic_int post_go, post_entered, post_parked, post_done;
    atomic_int prepare_entered, owner_mutated, owner_mutex_busy, owner_mutex_acquired, prepare_done;
    atomic_int parent_callback, child_callback, generation, child_generation, child_ppid;
    atomic_int parent_returned, child_returned, parent_bitmap_unlocked, child_bitmap_unlocked;
    atomic_int child_thread_reset, child_allow_exit, parent_return_value;
};
static struct shared* state;
static enum mode fixture_mode;
static atomic_int private_generation;
static pthread_mutex_t application_mutex = PTHREAD_MUTEX_INITIALIZER;
static socket_bitmap_t bitmap = { .mutex = PTHREAD_MUTEX_INITIALIZER, .highest = 1023 };

static double monotonic(void) {
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) _exit(90);
    return (double)now.tv_sec + (double)now.tv_nsec / 1000000000.0;
}
static void tick(void) {
    const struct timespec interval = {0, 1000000};
    nanosleep(&interval, NULL);
}
static void wait_flag(atomic_int* value) {
    while (!atomic_load(value)) tick();
}
static void fixture_fail(int error) {
    atomic_store(&state->fixture_error, error ? error : EPROTO);
    _exit(91);
}
static int unlocked(pthread_mutex_t* mutex) {
    if (pthread_mutex_trylock(mutex)) return 0;
    return pthread_mutex_unlock(mutex) == 0;
}

/* These are the bridge's existing external hooks. Bitmap operations are the
 * unchanged production functions; the optional gate is fixture state only. */
void __mldr_socket_bitmap_prefork(void) {
    socket_bitmap_fork_prepare(&bitmap);
    if (fixture_mode == PREPARE) atomic_store(&state->gate, 1);
}
void __mldr_socket_bitmap_postfork_parent(void) { socket_bitmap_fork_parent(&bitmap); }
void __mldr_socket_bitmap_postfork_child(void) { socket_bitmap_fork_child(&bitmap); }
void __mldr_thread_postfork_child(void) { atomic_fetch_add(&state->child_thread_reset, 1); }

static void modeled_mutation(atomic_int* parked) {
    /* No native mutex is retained while admission is closed. Allowing the
     * owner does not remove dependencies on another thread's application lock. */
    while (atomic_load(&state->gate) && syscall(SYS_gettid) != atomic_load(&state->owner_tid)) {
        if (parked) atomic_store(parked, 1);
        tick();
    }
    int generation = atomic_fetch_add(&private_generation, 1) + 1;
    atomic_store(&state->generation, generation);
}
static void* sibling(void* unused) {
    (void)unused;
    atomic_store(&state->worker_tid, (int)syscall(SYS_gettid));
    int code = pthread_mutex_lock(&application_mutex);
    if (code) fixture_fail(code);
    atomic_store(&state->worker_holds_mutex, 1);
    wait_flag(&state->pre_go);
    atomic_store(&state->pre_entered, 1);
    modeled_mutation(&state->pre_parked);
    atomic_store(&state->pre_done, 1);
    atomic_store(&state->worker_holds_mutex, 0);
    code = pthread_mutex_unlock(&application_mutex);
    if (code) fixture_fail(code);
    wait_flag(&state->post_go);
    atomic_store(&state->post_entered, 1);
    modeled_mutation(&state->post_parked);
    atomic_store(&state->post_done, 1);
    return NULL;
}
static void prepare_callback(void) {
    atomic_store(&state->prepare_entered, 1);
    modeled_mutation(NULL);
    atomic_store(&state->owner_mutated, 1);
    atomic_store(&state->pre_go, 1);
    wait_flag(&state->pre_entered);
    int code = pthread_mutex_trylock(&application_mutex);
    if (code == EBUSY) {
        atomic_store(&state->owner_mutex_busy, 1);
        code = pthread_mutex_lock(&application_mutex);
    }
    if (code) fixture_fail(code);
    atomic_store(&state->owner_mutex_acquired, 1);
    code = pthread_mutex_unlock(&application_mutex);
    if (code) fixture_fail(code);
    atomic_store(&state->prepare_done, 1);
}
static void parent_callback(void) { atomic_fetch_add(&state->parent_callback, 1); }
static void child_callback(void) {
    /* Lock-free stores and getppid are the only child callback operations. */
    atomic_store(&state->child_generation, atomic_load(&private_generation));
    atomic_store(&state->child_ppid, (int)getppid());
    atomic_fetch_add(&state->child_callback, 1);
}
static _Noreturn void fixture(pid_t expected_supervisor, enum mode mode) {
    if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != expected_supervisor) _exit(92);
    fixture_mode = mode;
    atomic_store(&state->owner_tid, (int)syscall(SYS_gettid));
    pthread_t worker;
    int code = pthread_create(&worker, NULL, sibling, NULL);
    if (code) fixture_fail(code);
    wait_flag(&state->worker_holds_mutex);
    code = pthread_atfork(prepare_callback, parent_callback, child_callback);
    if (code) fixture_fail(code);
    atomic_store(&state->ready, 1);
    wait_flag(&state->start);
    int child = __mldr_native_fork();
    if (child < 0) fixture_fail(-child);
    if (!child) {
        alarm(4);
        atomic_store(&state->child_bitmap_unlocked, unlocked(&bitmap.mutex));
        atomic_store(&state->child_returned, 1);
        wait_flag(&state->child_allow_exit);
        _exit(atomic_load(&state->child_bitmap_unlocked) && atomic_load(&state->child_thread_reset) == 1 ? 0 : 93);
    }
    atomic_store(&state->parent_return_value, child);
    atomic_store(&state->parent_bitmap_unlocked, unlocked(&bitmap.mutex));
    atomic_store(&state->parent_returned, 1);
    code = pthread_join(worker, NULL);
    if (code) fixture_fail(code);
    int status;
    pid_t waited;
    do { waited = waitpid(child, &status, 0); } while (waited < 0 && errno == EINTR);
    if (waited != child || !WIFEXITED(status) || WEXITSTATUS(status)) fixture_fail(ECHILD);
    _exit(atomic_load(&state->parent_bitmap_unlocked) ? 0 : 94);
}

enum event {
    E_ATTACH, E_CYCLE, E_RECOVER, E_ENTRY, E_GATE, E_PARK, E_FORK, E_CHILD_STOP,
    E_RECORD, E_PARENT_KILL, E_PARENT_TERMINAL, E_MESSAGE, E_RELEASE, E_POST,
    E_PARENT_RESUME, E_PARENT_CALLBACKS, E_CHILD_RESUME, E_PARENT_EXIT, E_CHILD_EXIT
};
static const char* const event_names[] = {
    "attached", "cycle_dependencies_observed", "cycle_recovery_released_gate",
    "creation_syscall_entry", "entry_gate_closed", "sibling_post_mutation_parked",
    "parent_fork_event", "newborn_initial_stop", "birth_record_retained",
    "parent_kill_requested", "parent_pidfd_terminal", "event_message_attempted",
    "admission_released", "parent_model_mutation_completed", "parent_resumed",
    "parent_callbacks_and_bridge_returned", "child_resumed", "parent_exit", "child_exit"
};
struct result {
    enum mode mode;
    const char* status;
    const char* stage;
    int error, parent, child, worker, parent_wait, child_wait;
    int entry_nr, entry_arch, entry_generation, entry_count;
    int message_pid, message_error, message_attempted;
    bool attached, cycle, entry_after_callbacks, post_parked, fork_event, child_stop;
    bool birth_record, parent_terminal_before_message, post_before_child, child_resumed;
    bool parent_exited, child_exited, cleanup, no_children;
    unsigned event_count;
    enum event events[48];
    unsigned event_ms[48];
    double started;
};
static void record(struct result* result, enum event event) {
    if (result->event_count >= sizeof(result->events) / sizeof(result->events[0])) return;
    result->events[result->event_count] = event;
    result->event_ms[result->event_count++] = (unsigned)((monotonic() - result->started) * 1000.0);
}
static int pidfd_open_local(pid_t pid) { return (int)syscall(SYS_pidfd_open, pid, 0); }
static int pidfd_kill(int fd) { return (int)syscall(SYS_pidfd_send_signal, fd, SIGKILL, NULL, 0); }
static bool terminal(int fd) {
    struct pollfd item = { .fd = fd, .events = POLLIN };
    int code;
    do { code = poll(&item, 1, 0); } while (code < 0 && errno == EINTR);
    return code == 1 && !(item.revents & (POLLERR | POLLNVAL)) && (item.revents & (POLLIN | POLLHUP));
}
static bool until_flag(atomic_int* flag, double deadline) {
    while (!atomic_load(flag) && monotonic() < deadline) tick();
    return atomic_load(flag) != 0;
}
static bool until_terminal(int fd, double deadline) {
    while (!terminal(fd) && monotonic() < deadline) tick();
    return terminal(fd);
}
static bool trace_command(enum __ptrace_request command, pid_t pid, unsigned long data) {
    return ptrace(command, pid, NULL, (void*)data) != -1;
}
static bool creation_call(uint64_t number) {
    return
#ifdef SYS_fork
        number == SYS_fork ||
#endif
#ifdef SYS_clone3
        number == SYS_clone3 ||
#endif
        number == SYS_clone;
}
static bool native_arch(uint32_t arch) {
#if defined(__x86_64__)
    return arch == AUDIT_ARCH_X86_64;
#elif defined(__aarch64__)
    return arch == AUDIT_ARCH_AARCH64;
#else
    (void)arch;
    return false;
#endif
}
static bool is_zero_exit(int status) { return WIFEXITED(status) && WEXITSTATUS(status) == 0; }
static bool is_killed(int status) { return WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL; }

/* Only a known unreaped direct child or a kernel-owned tracee may enter this
 * fallback. Never use a pathname, fixture report, or a reaped numeric PID. */
static void kill_owned(int fd, pid_t pid, bool reaped) {
    if (reaped || pid <= 1) return;
    if (fd >= 0) (void)pidfd_kill(fd);
    else (void)kill(pid, SIGKILL);
}
static bool cleanup(struct result* result, int parent_fd, int child_fd) {
    kill_owned(parent_fd, result->parent, result->parent_exited);
    kill_owned(child_fd, result->child, result->child_exited);
    double deadline = monotonic() + 3.0;
    while (monotonic() < deadline) {
        int status;
        pid_t pid = waitpid(-1, &status, __WALL | WNOHANG);
        if (pid < 0) {
            if (errno == EINTR) continue;
            result->no_children = errno == ECHILD;
            return result->no_children;
        }
        if (!pid) { tick(); continue; }
        if (WIFSTOPPED(status)) {
            /* This wait result is an owned tracee, including an auto-attached
             * newborn whose parent event could not be read. Cleanup authority
             * is not promoted to historical-parent or guest-state authority. */
            (void)kill(pid, SIGKILL);
            (void)trace_command(PTRACE_CONT, pid, 0);
        } else if (WIFEXITED(status) || WIFSIGNALED(status)) {
            if (pid == result->parent) {
                result->parent_exited = true; result->parent_wait = status;
            } else if (pid == result->child) {
                result->child_exited = true; result->child_wait = status;
            }
        }
    }
    return false;
}
static void fail(struct result* result, const char* stage, int error, bool blocked) {
    result->status = blocked ? "blocked" : "failed";
    result->stage = stage;
    result->error = error ? error : EPROTO;
}
static void print_result(const struct result* r) {
    const char* binding = r->birth_record ? "recorded_kernel_parent_event" :
        r->mode == KILL_BEFORE_MESSAGE && r->fork_event ? "unresolved_after_parent_death" : "not_established";
    printf("{\"schema\":1,\"case\":\"%s\",\"status\":\"%s\",\"stage\":\"%s\",\"errno\":%d,",
        case_names[r->mode], r->status, r->stage, r->error);
    printf("\"creator_pid\":%d,\"sibling_tid\":%d,\"observed_child_pid\":%d,\"birth_binding\":\"%s\",",
        r->parent, r->worker, r->child, binding);
    printf("\"attached\":%s,\"cycle_dependencies_observed\":%s,\"entry_after_callbacks\":%s,",
        r->attached ? "true" : "false", r->cycle ? "true" : "false", r->entry_after_callbacks ? "true" : "false");
    printf("\"creation_syscall\":%d,\"creation_arch\":%u,\"creation_entries\":%d,\"entry_generation\":%d,",
        r->entry_nr, (unsigned)r->entry_arch, r->entry_count, r->entry_generation);
    printf("\"post_mutation_parked\":%s,\"parent_fork_event\":%s,\"child_initial_stop\":%s,",
        r->post_parked ? "true" : "false", r->fork_event ? "true" : "false", r->child_stop ? "true" : "false");
    printf("\"event_message_attempted\":%s,\"event_message_pid\":%d,\"event_message_errno\":%d,",
        r->message_attempted ? "true" : "false", r->message_pid, r->message_error);
    printf("\"parent_terminal_before_event_message\":%s,\"post_mutation_before_child_resume\":%s,\"child_resumed\":%s,",
        r->parent_terminal_before_message ? "true" : "false", r->post_before_child ? "true" : "false", r->child_resumed ? "true" : "false");
    printf("\"parent_wait_status\":%d,\"child_wait_status\":%d,\"parent_exit_observed\":%s,\"child_exit_observed\":%s,",
        r->parent_wait, r->child_wait, r->parent_exited ? "true" : "false", r->child_exited ? "true" : "false");
    printf("\"model\":{\"final_generation\":%d,\"child_cow_generation\":%d,\"prepare_completed\":%d,",
        atomic_load(&state->generation), atomic_load(&state->child_generation), atomic_load(&state->prepare_done));
    printf("\"owner_mutation\":%d,\"sibling_pre_mutation\":%d,\"sibling_post_mutation\":%d},",
        atomic_load(&state->owner_mutated), atomic_load(&state->pre_done), atomic_load(&state->post_done));
    printf("\"native_callbacks\":{\"parent\":%d,\"child\":%d,\"child_reported_ppid\":%d},",
        atomic_load(&state->parent_callback), atomic_load(&state->child_callback), atomic_load(&state->child_ppid));
    printf("\"bridge\":{\"parent_returned\":%d,\"child_returned\":%d,\"parent_bitmap_unlocked\":%d,\"child_bitmap_unlocked\":%d,\"child_thread_reset\":%d},",
        atomic_load(&state->parent_returned), atomic_load(&state->child_returned), atomic_load(&state->parent_bitmap_unlocked),
        atomic_load(&state->child_bitmap_unlocked), atomic_load(&state->child_thread_reset));
    printf("\"fixture_errno\":%d,\"cleanup_completed\":%s,\"no_children\":%s,\"events\":[",
        atomic_load(&state->fixture_error), r->cleanup ? "true" : "false", r->no_children ? "true" : "false");
    for (unsigned i = 0; i < r->event_count; ++i)
        printf("%s{\"event\":\"%s\",\"elapsed_ms\":%u}", i ? "," : "", event_names[r->events[i]], r->event_ms[i]);
    puts("]}");
    fflush(stdout);
}

static int run_case(enum mode mode) {
    struct result r = { .mode = mode, .status = "measured", .stage = "complete", .entry_nr = -1,
        .parent_wait = -1, .child_wait = -1, .started = monotonic() };
    int parent_fd = -1, child_fd = -1;
    bool child_stopped = false, handled_birth = false, entry_pending = false;
    memset(state, 0, sizeof(*state));
    pid_t supervisor = getpid();
    r.parent = fork();
    if (r.parent < 0) { fail(&r, "fixture_fork", errno, true); goto done; }
    if (!r.parent) fixture(supervisor, mode);
    parent_fd = pidfd_open_local(r.parent);
    if (parent_fd < 0) { fail(&r, "parent_pidfd", errno, true); goto done; }
    if (!until_flag(&state->ready, monotonic() + 2.0)) { fail(&r, "fixture_ready", ETIMEDOUT, false); goto done; }
    r.worker = atomic_load(&state->worker_tid);
    if (atomic_load(&state->owner_tid) != r.parent || r.worker <= 1 || r.worker == r.parent) {
        fail(&r, "fixture_threads", EPROTO, false); goto done;
    }
    if (!trace_command(PTRACE_SEIZE, r.parent, PTRACE_O_TRACEFORK | PTRACE_O_TRACESYSGOOD | PTRACE_O_EXITKILL)) {
        fail(&r, "ptrace_seize", errno, true); goto done;
    }
    r.attached = true; record(&r, E_ATTACH);
    if (!trace_command(PTRACE_INTERRUPT, r.parent, 0)) { fail(&r, "ptrace_interrupt", errno, false); goto done; }
    double deadline = monotonic() + 6.0;
    for (;;) {
        int status;
        pid_t pid = waitpid(r.parent, &status, __WALL | WNOHANG);
        if (pid == r.parent) {
            if (!WIFSTOPPED(status) || (unsigned)status >> 16 != PTRACE_EVENT_STOP) {
                fail(&r, "initial_stop", EPROTO, false); goto done;
            }
            break;
        }
        if ((pid < 0 && errno != EINTR) || monotonic() >= deadline) {
            fail(&r, "initial_stop", pid < 0 ? errno : ETIMEDOUT, false); goto done;
        }
        tick();
    }
    atomic_store(&state->start, 1);
    if (!trace_command(PTRACE_SYSCALL, r.parent, 0)) { fail(&r, "start_trace", errno, false); goto done; }

    while (monotonic() < deadline) {
        if (mode == PREPARE && !r.cycle && atomic_load(&state->pre_parked) &&
            atomic_load(&state->owner_mutex_busy) && atomic_load(&state->worker_holds_mutex) &&
            atomic_load(&state->gate) && !atomic_load(&state->pre_done)) {
            r.cycle = true; record(&r, E_CYCLE);
            atomic_store(&state->gate, 0); record(&r, E_RECOVER);
        }
        if (r.fork_event && child_stopped && !handled_birth) {
            handled_birth = true;
            if (mode == KILL_BEFORE_MESSAGE) {
                if (pidfd_kill(child_fd)) { fail(&r, "unbound_child_cleanup_signal", errno, false); goto done; }
            } else {
                r.birth_record = true; record(&r, E_RECORD);
                if (mode == KILL_AFTER_RECORD) {
                    if (pidfd_kill(parent_fd)) { fail(&r, "recorded_parent_signal", errno, false); goto done; }
                    record(&r, E_PARENT_KILL);
                    if (!until_terminal(parent_fd, deadline)) { fail(&r, "recorded_parent_death", ETIMEDOUT, false); goto done; }
                    record(&r, E_PARENT_TERMINAL);
                    atomic_store(&state->gate, 0); record(&r, E_RELEASE);
                } else {
                    atomic_store(&state->gate, 0); atomic_store(&state->post_go, 1); record(&r, E_RELEASE);
                    if (!until_flag(&state->post_done, deadline)) { fail(&r, "post_birth_mutation", ETIMEDOUT, false); goto done; }
                    r.post_before_child = !atomic_load(&state->child_callback) && atomic_load(&state->generation) == r.entry_generation + 1;
                    record(&r, E_POST);
                    if (!trace_command(PTRACE_CONT, r.parent, 0)) { fail(&r, "resume_parent", errno, false); goto done; }
                    record(&r, E_PARENT_RESUME);
                    if (!until_flag(&state->parent_returned, deadline)) { fail(&r, "parent_callbacks", ETIMEDOUT, false); goto done; }
                    record(&r, E_PARENT_CALLBACKS);
                }
                atomic_store(&state->child_allow_exit, 1);
                if (!trace_command(PTRACE_CONT, r.child, 0)) { fail(&r, "resume_child", errno, false); goto done; }
                r.child_resumed = true; child_stopped = false; record(&r, E_CHILD_RESUME);
            }
        }

        int status;
        pid_t pid = waitpid(-1, &status, __WALL | WNOHANG);
        if (!pid) { tick(); continue; }
        if (pid < 0) {
            if (errno == EINTR) continue;
            if (errno == ECHILD) { r.no_children = true; break; }
            fail(&r, "wait", errno, false); goto done;
        }
        if (WIFEXITED(status) || WIFSIGNALED(status)) {
            if (pid == r.parent) {
                r.parent_exited = true; r.parent_wait = status; record(&r, E_PARENT_EXIT);
            } else if (pid == r.child) {
                r.child_exited = true; r.child_wait = status; record(&r, E_CHILD_EXIT);
            } else { fail(&r, "unexpected_exit", EPROTO, false); goto done; }
            continue;
        }
        if (!WIFSTOPPED(status)) { fail(&r, "unexpected_wait", EPROTO, false); goto done; }
        unsigned event = (unsigned)status >> 16;
        int signal_number = WSTOPSIG(status);
        if (pid != r.parent) {
            if (event != PTRACE_EVENT_STOP || signal_number != SIGTRAP || (r.child && r.child != pid) || r.child_stop) {
                /* We consumed this owned tracee's stop, so signal it now;
                 * cleanup cannot expect the same stop to be reported twice. */
                (void)kill(pid, SIGKILL);
                (void)trace_command(PTRACE_CONT, pid, 0);
                fail(&r, "newborn_stop", EPROTO, false); goto done;
            }
            r.child = pid; r.child_stop = true; child_stopped = true; record(&r, E_CHILD_STOP);
            if (child_fd < 0) child_fd = pidfd_open_local(pid);
            if (child_fd < 0 || terminal(child_fd)) { fail(&r, "child_pidfd", child_fd < 0 ? errno : ESRCH, false); goto done; }
            if (!trace_command(PTRACE_SETOPTIONS, pid, PTRACE_O_EXITKILL)) { fail(&r, "child_options", errno, false); goto done; }
            continue;
        }
        if (event == PTRACE_EVENT_FORK) {
            if (r.fork_event || !entry_pending) { fail(&r, "unexpected_fork", EPROTO, false); goto done; }
            r.fork_event = true; record(&r, E_FORK);
            if (mode == KILL_BEFORE_MESSAGE) {
                if (pidfd_kill(parent_fd)) { fail(&r, "unrecorded_parent_signal", errno, false); goto done; }
                record(&r, E_PARENT_KILL);
                if (!until_terminal(parent_fd, deadline)) { fail(&r, "unrecorded_parent_death", ETIMEDOUT, false); goto done; }
                r.parent_terminal_before_message = true; record(&r, E_PARENT_TERMINAL);
            }
            unsigned long message = 0;
            r.message_attempted = 1; errno = 0;
            long message_result = ptrace(PTRACE_GETEVENTMSG, pid, NULL, &message);
            r.message_error = message_result < 0 ? errno : 0;
            r.message_pid = message <= INT_MAX ? (int)message : -1; record(&r, E_MESSAGE);
            if (mode == KILL_BEFORE_MESSAGE) {
                /* A result after confirmed death is a recorded observation,
                 * never silently interpreted as a still-valid fork stop. */
                continue;
            }
            if (message_result < 0 || message <= 1 || message > INT_MAX || message == (unsigned long)r.parent ||
                message == (unsigned long)getpid() || (r.child && r.child != (int)message)) {
                fail(&r, "fork_event_message", message_result < 0 ? r.message_error : EPROTO, false); goto done;
            }
            r.child = (int)message;
            if (child_fd < 0) child_fd = pidfd_open_local(r.child);
            if (child_fd < 0 || terminal(child_fd)) { fail(&r, "record_child_pidfd", child_fd < 0 ? errno : ESRCH, false); goto done; }
            continue;
        }
        if (!event && signal_number == (SIGTRAP | 0x80)) {
            struct ptrace_syscall_info information;
            memset(&information, 0, sizeof(information));
            long available = ptrace(PTRACE_GET_SYSCALL_INFO, pid, sizeof(information), &information);
            if (available < 0 || !native_arch(information.arch)) { fail(&r, "syscall_information", available < 0 ? errno : EPROTONOSUPPORT, true); goto done; }
            if (information.op == PTRACE_SYSCALL_INFO_ENTRY && creation_call(information.entry.nr)) {
                if (available < (long)(offsetof(struct ptrace_syscall_info, entry.nr) + sizeof(information.entry.nr)) || ++r.entry_count != 1) {
                    fail(&r, "creation_sequence", EPROTONOSUPPORT, false); goto done;
                }
                entry_pending = true; r.entry_nr = (int)information.entry.nr; r.entry_arch = (int)information.arch;
                r.entry_after_callbacks = atomic_load(&state->prepare_done) && atomic_load(&state->pre_done) && atomic_load(&state->owner_mutex_acquired);
                r.entry_generation = atomic_load(&state->generation); record(&r, E_ENTRY);
                if (!r.entry_after_callbacks || r.entry_generation != 2) { fail(&r, "callback_order", EPROTO, false); goto done; }
                if (mode != PREPARE) {
                    atomic_store(&state->gate, 1); record(&r, E_GATE);
                    atomic_store(&state->post_go, 1);
                    if (!until_flag(&state->post_parked, deadline)) { fail(&r, "entry_gate_park", ETIMEDOUT, false); goto done; }
                    r.post_parked = atomic_load(&state->generation) == r.entry_generation && !atomic_load(&state->post_done); record(&r, E_PARK);
                    if (!r.post_parked) { fail(&r, "entry_gate_changed", EPROTO, false); goto done; }
                }
                if (mode == KILL_BEFORE_CREATE) {
                    if (pidfd_kill(parent_fd)) { fail(&r, "precreation_parent_signal", errno, false); goto done; }
                    record(&r, E_PARENT_KILL);
                    continue;
                }
            } else if (information.op == PTRACE_SYSCALL_INFO_EXIT && entry_pending && !r.fork_event) {
                fail(&r, "creation_return_without_birth", information.exit.is_error ? (int)-information.exit.rval : EPROTO, false); goto done;
            }
            if (!trace_command(PTRACE_SYSCALL, pid, 0)) { fail(&r, "syscall_resume", errno, false); goto done; }
            continue;
        }
        if (!event && signal_number == SIGCHLD) {
            if (!trace_command(PTRACE_CONT, pid, SIGCHLD)) { fail(&r, "child_signal_resume", errno, false); goto done; }
            continue;
        }
        fail(&r, "unexpected_parent_stop", EPROTO, false); goto done;
    }
    if (!r.no_children) { fail(&r, "case_deadline", ETIMEDOUT, false); goto done; }
    bool common = r.parent_exited && r.entry_after_callbacks && r.entry_count == 1 && !atomic_load(&state->fixture_error);
    bool valid = common;
    if (mode == KILL_BEFORE_CREATE) {
        valid &= is_killed(r.parent_wait) && !r.fork_event && !r.child && !atomic_load(&state->child_callback) && r.post_parked;
    } else if (mode == KILL_BEFORE_MESSAGE) {
        valid &= is_killed(r.parent_wait) && r.child_exited && is_killed(r.child_wait) && r.child_stop &&
            r.parent_terminal_before_message && r.message_attempted && !r.birth_record && !atomic_load(&state->child_callback);
    } else {
        valid &= r.birth_record && r.child_exited && is_zero_exit(r.child_wait) &&
            atomic_load(&state->child_generation) == r.entry_generation && atomic_load(&state->child_callback) == 1 &&
            atomic_load(&state->child_returned) && atomic_load(&state->child_bitmap_unlocked) && atomic_load(&state->child_thread_reset) == 1;
        if (mode == KILL_AFTER_RECORD) {
            valid &= is_killed(r.parent_wait) && !atomic_load(&state->parent_callback) && atomic_load(&state->child_ppid) == supervisor;
        } else {
            valid &= is_zero_exit(r.parent_wait) && r.post_before_child && atomic_load(&state->parent_callback) == 1 &&
                atomic_load(&state->parent_bitmap_unlocked) && atomic_load(&state->generation) == 3 &&
                atomic_load(&state->parent_return_value) == r.child;
            valid &= mode == PREPARE ? r.cycle : r.post_parked;
        }
    }
    if (!valid) fail(&r, "observation_contract", EPROTO, false);

done:
    r.cleanup = cleanup(&r, parent_fd, child_fd);
    if (!r.cleanup) fail(&r, "cleanup", ETIMEDOUT, false);
    if (parent_fd >= 0) close(parent_fd);
    if (child_fd >= 0) close(child_fd);
    print_result(&r);
    return !strcmp(r.status, "measured") ? 0 : !strcmp(r.status, "blocked") ? 2 : 1;
}

int main(int argc, char** argv) {
    (void)argv;
    if (argc != 1) return 64;
    /* A crashed supervisor kills its own fixture through PDEATHSIG before
     * attachment and EXITKILL after attachment, including auto-attached births. */
    alarm(45);
    state = mmap(NULL, sizeof(*state), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    if (state == MAP_FAILED) return 2;
    if (!atomic_is_lock_free(&state->gate) || geteuid() == 0 || prctl(PR_SET_CHILD_SUBREAPER, 1)) {
        struct result r = { .mode = PREPARE, .status = "blocked", .stage = "ordinary_native_setup",
            .error = geteuid() == 0 ? EPERM : errno, .cleanup = true, .no_children = true, .started = monotonic() };
        print_result(&r); munmap(state, sizeof(*state)); return 2;
    }
    int result = 0;
    for (enum mode mode = PREPARE; mode < CASES; ++mode) {
        int code = run_case(mode);
        if (code && !result) result = code;
        if (code) break;
    }
    munmap(state, sizeof(*state));
    return result;
}
