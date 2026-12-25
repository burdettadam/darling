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

struct load_results {
    bool exec_path_is_guest, has_exec_transition, has_exec_image, has_exec_environment, selected_startup_admitted;
    int exec_environment_fd, exec_image_fd;
    struct { uint64_t process_identity, attempt; } exec_transition;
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
        else if (mode == 5 && slots[i] >= 0) *outputs[i] = open("/dev/null", O_RDWR | O_CLOEXEC);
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
    int error = admit_selected_startup(&lr);
    if (mode >= 2)
        return error >= 0 || lr.selected_startup_admitted || env_reads || calls != (mode == 4 ? 2 : 1);
    if (error || !lr.selected_startup_admitted || calls != 2 || env_reads != !mode ||
        lr.envc != (size_t)!mode || !lr.envp || lr.envp[lr.envc]) return 4;
    for (int i = 0; i < 3; ++i) {
        if (!mode && !(original_mask & (1 << i))) {
            if (fcntl(i, F_GETFD) >= 0 || errno != EBADF) return 5;
        } else if (fcntl(i, F_GETFD) != 0 || dserver_native_standard_verify_alias(i, null_source)) return 6;
    }
    return 0;
}
int main(void) {
    for (mode = 0; mode <= 5; ++mode) {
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
"${CC:-cc}" -std=gnu11 -Wall -Wextra -Werror -I"$root/src/external/darlingserver/include" "$work/main.c" -o "$work/test"
"$work/test"
