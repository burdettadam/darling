#!/bin/sh
# Exercise the selected loader in forked processes with modeled RPC replies.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat >"$work/main.c" <<'C'
#define _GNU_SOURCE
#include <darlingserver/exec-startup.h>
#include <darlingserver/native-standard-descriptors.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/sysmacros.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <linux/capability.h>

static volatile sig_atomic_t delivered;
static int completion_calls, completion_error, mutation;
static void handler(int signo) { if (signo == SIGUSR1) ++delivered; }
static int dserver_rpc_exec_complete(uint64_t identity, uint64_t attempt) {
    if (identity != 17 || attempt != 3 || delivered || raise(SIGUSR1) || delivered) return -EPROTO;
    ++completion_calls;
    if (mutation == 7 && close(2)) return -EIO;
    if (mutation == 8) {
        int other = open("/dev/null", O_RDWR | O_CLOEXEC);
        if (other < 3 || dup2(other, 1) != 1) return -EIO;
        close(other);
    }
    if (mutation == 9 && fcntl(0, F_SETFL, O_NONBLOCK)) return -EIO;
    if (mutation == 10 && fcntl(2, F_SETFD, FD_CLOEXEC)) return -EIO;
    return completion_error;
}
#include "exec_guard.h"
static struct mldr_exec_guard exec_guard;
struct load_results {
    bool exec_path_is_guest, has_exec_transition, has_exec_image, has_exec_environment, selected_startup_admitted;
    int exec_environment_fd, exec_image_fd;
    dserver_exec_transition_t exec_transition;
    char **envp, *root_path;
    size_t envc, root_path_length;
};
static int mode, calls, null_source, original_mask, env_reads;
static int read_selected_environment(int fd, char*** env, size_t* count) {
    static char* ordinary[] = {"USER=test", NULL};
    if (fd < 3) return -EINVAL;
    *env = ordinary;
    *count = 1;
    ++env_reads;
    return 0;
}
static int reply(int a, int b, int c, uint32_t phase, uint32_t* version, uint32_t* disposition,
                 uint32_t* length, uint8_t* root, uint32_t* kind, uint32_t* mask, int* x, int* y, int* z) {
    int* outputs[] = {x,y,z};
    int slots[] = {a,b,c};
    if (mode && prctl(PR_GET_DUMPABLE) != 0) return -EPERM;
    ++calls;
    *version = DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
    *disposition = mode ? dserver_exec_startup_restricted : dserver_exec_startup_ordinary_restore;
    *length = 1;
    root[0] = '/';
    if (phase == dserver_exec_startup_confirm) {
        if (mode == 4) *disposition = dserver_exec_startup_ordinary_restore;
        for (int i = 0; i < 3; ++i)
            if (mode && slots[i] != i) return -EPROTO;
        return 0;
    }
    if (phase != dserver_exec_startup_admit) return -EINVAL;
    *kind = mode ? dserver_exec_standard_plan_repair : dserver_exec_standard_plan_preserve;
    *mask = mode ? 7 : original_mask;
    if (mode == 2) *mask = 3;
    for (int i = 0; i < 3; ++i) {
        if (!(*mask & (1u << i))) continue;
        int src = slots[i] < 0 ? null_source : slots[i];
        if (mode == 3 && slots[i] < 0) *outputs[i] = open("/dev/zero", O_RDWR | O_CLOEXEC);
        else if (mode && !(mode == 5 && slots[i] >= 0)) *outputs[i] = open("/dev/null", O_RDWR | O_CLOEXEC);
        else *outputs[i] = fcntl(src, F_DUPFD_CLOEXEC, 0);
        if (*outputs[i] < 0) return -errno;
    }
    return 0;
}
#define dserver_rpc_exec_startup(pid,id,img,env,a,b,c,f,g,h,phase,cap,...) reply(a,b,c,phase,__VA_ARGS__)
C
sed -n '/^static int capture_standard_descriptors(/,/^static int checkin_process(/ { /^static int checkin_process(/!p; }' \
    "$root/src/startup/mldr/mldr.c" >>"$work/main.c"
cat >>"$work/main.c" <<'C'
static int run(void) {
    null_source = open("/dev/null", O_RDWR | O_CLOEXEC);
    if (null_source < 3) return 1;
    struct load_results lr = {.exec_path_is_guest=true, .has_exec_transition=true, .has_exec_image=true,
        .has_exec_environment=true, .exec_environment_fd=dup(null_source)};
    if (lr.exec_environment_fd < 3) return 2;
    for (int i = 0; i < 3; ++i) {
        if (!(original_mask & (1 << i))) close(i);
        else if (dup2(null_source, i) != i) return 3;
    }
    lr.exec_transition = (dserver_exec_transition_t){17, 3};
    const dserver_exec_transition_t stale = {17, 4};
    if (signal(SIGUSR1, handler) == SIG_ERR) return 10;
    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, SIGUSR2);
    if (sigprocmask(SIG_SETMASK, &mask, NULL)) return 11;
    if (mldr_exec_guard_begin(&exec_guard, &lr.exec_transition) ||
        mldr_exec_guard_begin(&exec_guard, &lr.exec_transition) != -EINVAL ||
        mldr_exec_guard_complete(&exec_guard, &stale) != -ESTALE || completion_calls) return 12;
    if (mldr_exec_checked_in(&exec_guard, 77) != -EPROTO ||
        mldr_exec_checked_in(&exec_guard, mode ? DSERVER_EXEC_CHECKIN_PROTECT : 0)) return 19;
    int error = admit_selected_startup(&lr);
    if (mode >= 2 && mode <= 5)
        return error >= 0 || lr.selected_startup_admitted || env_reads || calls != (mode == 4 ? 2 : 1);
    if (error || !lr.selected_startup_admitted || calls != 2 || env_reads != !mode ||
        lr.envc != (size_t)!mode || !lr.envp || lr.envp[lr.envc]) return 4;
    for (int i = 0; i < 3; ++i) {
        if (!mode && !(original_mask & (1 << i))) {
            if (fcntl(i, F_GETFD) >= 0 || errno != EBADF) return 5;
        } else if (fcntl(i, F_GETFD) != 0 ||
            dserver_native_standard_verify_alias(i, null_source) != (mode ? -ESTALE : 0)) return 6;
    }
    if (mode && (prctl(PR_GET_DUMPABLE) != 0 || fcntl(null_source, F_SETFL, O_NONBLOCK))) return 18;
    if (raise(SIGUSR1) || delivered) return 13;
    completion_error = mode == 6 ? -EPERM : 0;
    mutation = mode;
    if (mode == 11 && close(0)) return 16;
    int expected = mode >= 7 ? -ESTALE : completion_error;
    int pins[3];
    memcpy(pins, exec_guard.sources, sizeof(pins));
    if (mldr_exec_guard_complete(&exec_guard, &lr.exec_transition) != expected ||
        completion_calls != (mode != 11) || mldr_exec_guard_complete(&exec_guard, &lr.exec_transition) != -ESTALE)
        return 14;
    if (sigprocmask(SIG_SETMASK, NULL, &mask) || !sigismember(&mask, SIGUSR2)) return 15;
    if (mode) for (int i = 0; i < 3; ++i)
        if (pins[i] < 3 || fcntl(pins[i], F_GETFD) != -1 || errno != EBADF) return 17;
    if (expected) return delivered || !sigismember(&mask, SIGUSR1);
    return delivered != 1 || sigismember(&mask, SIGUSR1);
}
// Exercise both ordinary and namespace-authorized parents. Protection
// denies fresh unprivileged inspection but leaves earlier aliases live.
static int observer_control(void) {
    int ready[2], resume[2];
    if (pipe(ready) || pipe(resume)) return 1;
    pid_t child = fork();
    if (child < 0) return 2;
    char token = 0;
    if (!child) {
        close(ready[0]); close(resume[1]);
        if (write(ready[1], &token, 1) != 1 || read(resume[0], &token, 1) != 1 ||
            mldr_exec_protect() || write(ready[1], &token, 1) != 1 ||
            read(resume[0], &token, 1) != 1) _exit(1);
        _exit(0);
    }
    close(ready[1]); close(resume[0]);
    int subject = syscall(SYS_pidfd_open, child, 0);
    if (subject < 0 || read(ready[0], &token, 1) != 1) return 3;
    int retained = syscall(SYS_pidfd_getfd, subject, ready[1], 0);
    if (retained < 0 || write(resume[1], &token, 1) != 1 || read(ready[0], &token, 1) != 1) return 4;
    // In a private user namespace an authorized parent can still
    // inspect the nondumpable child. A separate peer drops all capabilities.
    struct __user_cap_header_struct hdr = {_LINUX_CAPABILITY_VERSION_3, 0};
    struct __user_cap_data_struct caps[2] = {0};
    if (syscall(SYS_capget, &hdr, caps)) return 6;
    int authorized = !!(caps[0].effective & (1u << CAP_SYS_PTRACE));
    int inspected = syscall(SYS_pidfd_getfd, subject, ready[1], 0);
    if (authorized) {
        if (inspected < 0 || dserver_native_standard_verify_alias(inspected, retained)) return 7;
        close(inspected);
    } else if (inspected != -1 || errno != EPERM) return 8;
    pid_t peer = fork();
    if (peer < 0) return 9;
    if (!peer) {
        close(retained);
        memset(caps, 0, sizeof(caps));
        if (syscall(SYS_capset, &hdr, caps)) _exit(2);
        int fresh = syscall(SYS_pidfd_getfd, subject, ready[1], 0);
        _exit(fresh == -1 && errno == EPERM ? 0 : 1);
    }
    int peer_status;
    if (waitpid(peer, &peer_status, 0) != peer || !WIFEXITED(peer_status) || WEXITSTATUS(peer_status)) return 10;
    int status;
    if (write(resume[1], &token, 1) != 1 || waitpid(child, &status, 0) != child ||
        !WIFEXITED(status) || WEXITSTATUS(status)) return 5;
    int valid = fcntl(retained, F_GETFD);
    close(subject); close(retained); close(ready[0]); close(resume[1]);
    return valid < 0;
}

int main(void) {
    alarm(20);
    if (observer_control()) return 2;
    for (mode = 0; mode <= 11; ++mode) {
        for (original_mask = 0; original_mask < 8; ++original_mask) {
            if ((mode == 3 && original_mask == 7) || (mode == 5 && !original_mask)) continue;
            pid_t pid = fork();
            if (!pid) _exit(run());
            int status;
            if (pid < 0 || waitpid(pid, &status, 0) != pid || !WIFEXITED(status) || WEXITSTATUS(status)) return 1;
        }
    }
    return 0;
}
C
"${CC:-cc}" -std=gnu11 -Wall -Wextra -Werror -I"$root/src/external/darlingserver/include" -I"$root/src/startup/mldr" "$work/main.c" -o "$work/test"
"$work/test"
