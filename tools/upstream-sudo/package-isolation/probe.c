/* Fixed native filesystem/process separation control; no package installation.
 * Linux namespace, pivot_root and pidfd public interfaces; see README.md. */
#define _GNU_SOURCE 1
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define MAGIC 0x44504953u
#define STACK_BYTES (1024 * 1024)

struct identity { uint64_t device, inode; };
struct observed {
    uint32_t magic;
    int stage, error, pid, worker_pid, proc_count, pipe_descriptors;
    int query_status, query_bytes;
    struct identity root, usr, etc, database, user_namespace, mount_namespace, pid_namespace;
};
struct context {
    int root_fd, message_fd, control_fd, parent_message_fd, parent_control_fd;
    struct identity root, usr, etc, database, outer_usr, outer_etc, outer_database;
    struct identity user_namespace, mount_namespace, pid_namespace;
    char root_path[PATH_MAX];
    char marker[96];
};

enum stage {
    READY = 1, PROPAGATION, ROOT_MOUNT, PIVOT, DETACH, DESCRIPTORS, PROC_MOUNT,
    IDENTITIES, PACKAGE_QUERY, CANARIES, WORKER, COMPLETE
};
static volatile sig_atomic_t watched_pid = -1, watched_pidfd = -1;

static int pidfd_open_native(pid_t pid) { return (int)syscall(SYS_pidfd_open, pid, 0); }
static int pidfd_kill(int fd) { return (int)syscall(SYS_pidfd_send_signal, fd, SIGKILL, NULL, 0); }

static void expired(int unused)
{
    (void)unused;
    if (watched_pidfd >= 0)
        (void)pidfd_kill((int)watched_pidfd);
    else if (watched_pid > 0)
        (void)kill((pid_t)watched_pid, SIGKILL); /* still our unreaped child */
    _exit(124);
}

static int64_t milliseconds(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) return -1;
    return (int64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

static bool same(struct identity first, struct identity second)
{
    return first.device == second.device && first.inode == second.inode;
}

static bool identify(const char *path, struct identity *value)
{
    struct stat state;
    if (stat(path, &state)) return false;
    *value = (struct identity){ (uint64_t)state.st_dev, (uint64_t)state.st_ino };
    return true;
}

static bool identify_fd(int fd, struct identity *value)
{
    struct stat state;
    if (fstat(fd, &state)) return false;
    *value = (struct identity){ (uint64_t)state.st_dev, (uint64_t)state.st_ino };
    return true;
}

static bool transfer(int fd, void *memory, size_t length, bool writing, int timeout)
{
    unsigned char *bytes = memory;
    size_t used = 0;
    int64_t end = milliseconds() + timeout;
    while (used < length) {
        int64_t remaining = end - milliseconds();
        if (remaining <= 0) { errno = ETIMEDOUT; return false; }
        struct pollfd ready = { .fd = fd, .events = writing ? POLLOUT : POLLIN };
        int result = poll(&ready, 1, (int)remaining);
        if (result < 0 && errno == EINTR) continue;
        if (result <= 0) { if (!result) errno = ETIMEDOUT; return false; }
        ssize_t count = writing ? write(fd, bytes + used, length - used) : read(fd, bytes + used, length - used);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { if (!count) errno = EPIPE; return false; }
        used += (size_t)count;
    }
    return true;
}

static void child_failure(int fd, int stage)
{
    struct observed value = { .magic = MAGIC, .stage = stage, .error = errno ? errno : EINVAL };
    (void)transfer(fd, &value, sizeof(value), true, 1000);
    _exit(1);
}

static int directory_at(int root, const char *path)
{
    char name[PATH_MAX];
    if (strlen(path) >= sizeof(name)) { errno = ENAMETOOLONG; return -1; }
    strcpy(name, path);
    int current = fcntl(root, F_DUPFD_CLOEXEC, 3);
    if (current < 0) return -1;
    char *save = NULL;
    for (char *part = strtok_r(name, "/", &save); part; part = strtok_r(NULL, "/", &save)) {
        if (!strcmp(part, ".") || !strcmp(part, "..")) { close(current); errno = EINVAL; return -1; }
        int next = openat(current, part, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        close(current);
        if (next < 0) return -1;
        current = next;
    }
    return current;
}

static bool child_descriptors(int message, int control)
{
    /* Relocate both protocol pipes before closing every inherited descriptor.
     * The surviving descriptors are pipes; none can name the detached root. */
    int first = fcntl(message, F_DUPFD_CLOEXEC, 64);
    int second = fcntl(control, F_DUPFD_CLOEXEC, 64);
    if (first < 0 || second < 0 || dup2(first, 3) != 3 || dup2(second, 4) != 4 ||
            syscall(SYS_close_range, 5u, ~0u, 0u) || dup2(3, 1) != 1 || dup2(3, 2) != 2)
        return false;
    int empty[2];
    if (pipe2(empty, O_CLOEXEC)) return false;
    close(empty[1]);
    if (dup2(empty[0], 0) != 0) { close(empty[0]); return false; }
    close(empty[0]);
    return fcntl(3, F_SETFD, FD_CLOEXEC) == 0 && fcntl(4, F_SETFD, FD_CLOEXEC) == 0;
}

static int pipe_descriptor_count(void)
{
    DIR *directory = opendir("/proc/self/fd");
    if (!directory) return -1;
    int count = 0, own = dirfd(directory);
    struct dirent *entry;
    while ((entry = readdir(directory))) {
        if (entry->d_name[0] == '.') continue;
        char *end;
        long number = strtol(entry->d_name, &end, 10);
        if (*end || number < 0 || number > INT_MAX) { count = -1; break; }
        if (number == own) continue;
        struct stat state;
        if (number > 4 || fstat((int)number, &state) || !S_ISFIFO(state.st_mode)) { count = -1; break; }
        ++count;
    }
    closedir(directory);
    return count;
}

static int process_count(void)
{
    DIR *directory = opendir("/proc");
    if (!directory) return -1;
    int count = 0;
    struct dirent *entry;
    while ((entry = readdir(directory)))
        if (entry->d_name[0] >= '0' && entry->d_name[0] <= '9') ++count;
    closedir(directory);
    return count;
}

static bool wait_dead(int fd, int timeout)
{
    int64_t end = milliseconds() + timeout;
    for (;;) {
        int64_t remaining = end - milliseconds();
        if (remaining <= 0) { errno = ETIMEDOUT; return false; }
        struct pollfd item = { .fd = fd, .events = POLLIN };
        int result = poll(&item, 1, (int)remaining);
        if (result < 0 && errno == EINTR) continue;
        /* A retained pidfd is readable at exit and reports hangup after
         * reaping. Namespace init can reap the worker before this observer. */
        return result > 0 && (item.revents & (POLLIN | POLLHUP)) && !(item.revents & (POLLERR | POLLNVAL));
    }
}

static bool still_running(int fd)
{
    if (fd < 0) return false;
    struct pollfd item = { .fd = fd, .events = POLLIN };
    int result;
    do { result = poll(&item, 1, 0); } while (result < 0 && errno == EINTR);
    return result == 0 && item.revents == 0;
}

static bool query_empty_database(struct observed *value)
{
    int outputs[2];
    if (pipe2(outputs, O_CLOEXEC | O_NONBLOCK)) return false;
    pid_t child = fork();
    if (child == 0) {
        if (dup2(outputs[1], 1) != 1 || dup2(outputs[1], 2) != 2 ||
                syscall(SYS_close_range, 3u, ~0u, 0u)) _exit(127);
        char *const command[] = { "/usr/bin/dpkg-query", "--show", "--showformat=${binary:Package}\\n", NULL };
        char *const environment[] = { "PATH=/usr/bin:/bin", "LC_ALL=C", "LANG=C", "HOME=/", NULL };
        execve(command[0], command, environment);
        _exit(127);
    }
    close(outputs[1]);
    if (child < 0) { close(outputs[0]); return false; }
    int lifetime = pidfd_open_native(child), status = 0, bytes = 0;
    bool valid = lifetime >= 0;
    int64_t end = milliseconds() + 4000;
    while (valid) {
        char buffer[4096];
        ssize_t count = read(outputs[0], buffer, sizeof(buffer));
        if (count > 0) { bytes += (int)count; if (bytes > 4096) valid = false; continue; }
        if (count == 0) break;
        if (errno != EAGAIN && errno != EINTR) { valid = false; break; }
        int64_t remaining = end - milliseconds();
        if (remaining <= 0) { valid = false; break; }
        struct pollfd item = { .fd = outputs[0], .events = POLLIN };
        if (poll(&item, 1, (int)remaining) < 0 && errno != EINTR) valid = false;
    }
    close(outputs[0]);
    if (!valid || !wait_dead(lifetime, 1000)) {
        if (lifetime >= 0) (void)pidfd_kill(lifetime);
        else (void)kill(child, SIGKILL); /* unreaped direct child, cleanup only */
        if (lifetime >= 0) close(lifetime);
        return false; /* PID 1 teardown also collects this failed command. */
    }
    close(lifetime);
    if (waitpid(child, &status, 0) != child) return false;
    value->query_status = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
    value->query_bytes = bytes;
    return value->query_status == 0 && bytes == 0;
}

static bool create_canary(const char *directory, struct identity expected, const char *name)
{
    int root = open(directory, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    struct identity actual;
    if (root < 0 || !identify_fd(root, &actual) || !same(actual, expected)) {
        if (root >= 0) close(root);
        return false;
    }
    int fd = openat(root, name, O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW | O_CLOEXEC, 0600);
    close(root);
    if (fd < 0) return false;
    size_t length = strlen(name);
    /* The ordinary controller verifies this inert marker after teardown.
     * Its private staging root remains owned by that user with mode 0700. */
    bool okay = fchmod(fd, 0644) == 0 && transfer(fd, (void *)name, length, true, 1000) && fsync(fd) == 0;
    if (close(fd)) okay = false;
    return okay;
}

static bool enter_pinned_root(const struct context *context)
{
    struct identity actual;
    if (chdir(context->root_path) || !identify(".", &actual)) return false;
    if (!same(actual, context->root)) { errno = ESTALE; return false; }
    return true;
}

static int namespace_init(void *argument)
{
    const struct context *context = argument;
    close(context->parent_message_fd);
    close(context->parent_control_fd);
    int message = context->message_fd;
    struct observed value = { .magic = MAGIC, .stage = READY, .pid = (int)getpid() };
    /* The control-pipe handshake closes the pre-prctl parent-death race. */
    if (prctl(PR_SET_PDEATHSIG, SIGKILL) || !transfer(message, &value, sizeof(value), true, 1000)) _exit(1);
    char acknowledgement;
    if (!transfer(context->control_fd, &acknowledgement, 1, false, 3000) || acknowledgement != 'G') _exit(1);
    if (mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL)) child_failure(message, PROPAGATION);
    /* root_fd was opened before CLONE_NEWNS and still refers to an outer
     * mount. Resolve the path through the child's copied root, and retain
     * the pinned object check before attempting any bind mount. */
    if (!enter_pinned_root(context) || mount(".", ".", NULL, MS_BIND | MS_REC, NULL))
        child_failure(message, ROOT_MOUNT);
    /* The pre-bind cwd names the covered mount. Resolve the canonical path
     * again to enter the new mount, and check it is still the pinned root. */
    if (!enter_pinned_root(context)) child_failure(message, ROOT_MOUNT);
    if (syscall(SYS_pivot_root, ".", ".old-root") || chdir("/")) child_failure(message, PIVOT);
    if (umount2("/.old-root", MNT_DETACH) || rmdir("/.old-root")) child_failure(message, DETACH);
    if (!child_descriptors(message, context->control_fd)) _exit(1);
    message = 3;
    if (mount("proc", "/proc", "proc", MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL))
        child_failure(message, PROC_MOUNT);
    char current[8];
    struct stat status;
    if (getpid() != 1 || !getcwd(current, sizeof(current)) || strcmp(current, "/") ||
            !identify("/", &value.root) || !same(value.root, context->root) ||
            !identify("/usr", &value.usr) || !same(value.usr, context->usr) || same(value.usr, context->outer_usr) ||
            !identify("/etc", &value.etc) || !same(value.etc, context->etc) || same(value.etc, context->outer_etc) ||
            !identify("/var/lib/dpkg", &value.database) || !same(value.database, context->database) ||
            same(value.database, context->outer_database) ||
            !identify("/proc/self/ns/user", &value.user_namespace) || !same(value.user_namespace, context->user_namespace) ||
            !identify("/proc/self/ns/mnt", &value.mount_namespace) || same(value.mount_namespace, context->mount_namespace) ||
            !identify("/proc/self/ns/pid", &value.pid_namespace) || same(value.pid_namespace, context->pid_namespace) ||
            stat("/var/lib/dpkg/status", &status) || !S_ISREG(status.st_mode) || status.st_size != 0 ||
            process_count() != 1 || pipe_descriptor_count() != 5)
        child_failure(message, IDENTITIES);
    if (!query_empty_database(&value)) child_failure(message, PACKAGE_QUERY);
    if (!create_canary("/usr", context->usr, context->marker) ||
            !create_canary("/etc", context->etc, context->marker) ||
            !create_canary("/var/lib/dpkg", context->database, context->marker)) child_failure(message, CANARIES);

    int ready[2];
    if (pipe2(ready, O_CLOEXEC)) child_failure(message, WORKER);
    pid_t worker = fork();
    if (worker == 0) {
        close(ready[0]);
        /* Deliberately escape the caller's process group. PID-namespace
         * teardown, rather than a group signal, must terminate this child. */
        if (setsid() < 0 || prctl(PR_SET_PDEATHSIG, 0)) _exit(1);
        signal(SIGTERM, SIG_IGN);
        signal(SIGHUP, SIG_IGN);
        char okay = 'R';
        if (!transfer(ready[1], &okay, 1, true, 1000)) _exit(1);
        close(ready[1]);
        for (int fd = 0; fd <= 4; ++fd) close(fd);
        for (;;) pause();
    }
    close(ready[1]);
    char okay;
    if (worker < 0 || !transfer(ready[0], &okay, 1, false, 3000) || okay != 'R') child_failure(message, WORKER);
    close(ready[0]);
    value.worker_pid = (int)worker;
    value.proc_count = process_count();
    value.pipe_descriptors = pipe_descriptor_count();
    if (value.proc_count != 2 || value.pipe_descriptors != 5) child_failure(message, WORKER);
    value.stage = COMPLETE;
    if (!transfer(message, &value, sizeof(value), true, 1000)) _exit(1);
    /* The outer supervisor intentionally kills PID 1 after retaining both
     * pidfds and observing the detached child. There is no success exit here. */
    while (read(4, &okay, 1) < 0 && errno == EINTR) {}
    _exit(1);
}

static bool read_worker(pid_t init, pid_t *worker)
{
    char path[128], contents[128], *end;
    if (snprintf(path, sizeof(path), "/proc/%d/task/%d/children", init, init) >= (int)sizeof(path)) return false;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return false;
    ssize_t length = read(fd, contents, sizeof(contents) - 1);
    close(fd);
    if (length <= 0 || length >= (ssize_t)sizeof(contents) - 1) return false;
    contents[length] = 0;
    errno = 0;
    long result = strtol(contents, &end, 10);
    while (*end == ' ' || *end == '\n' || *end == '\t') ++end;
    if (errno || *end || result <= 1 || result > INT_MAX) return false;
    *worker = (pid_t)result;
    return true;
}

static void print_identity(struct identity value)
{
    printf("[%llu,%llu]", (unsigned long long)value.device, (unsigned long long)value.inode);
}

static int early_failure(const char *stage, int error, bool blocked)
{
    printf("{\"format\":1,\"kind\":\"native-package-isolation-control\",\"status\":\"%s\","
           "\"stage\":\"%s\",\"errno\":%d,\"child_started\":false,\"cleanup_observed\":true}\n",
           blocked ? "blocked" : "failed", stage, error);
    return blocked ? 2 : 1;
}

int main(int argc, char **argv)
{
    if (argc != 4) return early_failure("arguments", EINVAL, false);
    if (geteuid() != 0) return early_failure("privilege", EPERM, true);
    char *end;
    errno = 0;
    unsigned long owner = strtoul(argv[2], &end, 10);
    if (errno || *end || !owner || owner >= UINT_MAX || strlen(argv[3]) != 64 ||
            strspn(argv[3], "0123456789abcdef") != 64) return early_failure("arguments", EINVAL, false);
    const char *sudo_uid = getenv("SUDO_UID");
    if (!sudo_uid || strcmp(sudo_uid, argv[2])) return early_failure("invoking-user", EINVAL, false);
    char canonical[PATH_MAX];
    if (!realpath(argv[1], canonical) || strcmp(canonical, argv[1]) || !strcmp(canonical, "/"))
        return early_failure("root-path", EINVAL, false);
    struct context context = { .root_fd = -1 };
    memcpy(context.root_path, canonical, strlen(canonical) + 1);
    context.root_fd = open(canonical, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    struct stat metadata;
    if (context.root_fd < 0 || fstat(context.root_fd, &metadata) || metadata.st_uid != owner ||
            (metadata.st_mode & 07777) != 0700 || !identify_fd(context.root_fd, &context.root))
        return early_failure("root-owner", EINVAL, false);
    const char *names[] = { "usr", "etc", "var/lib/dpkg" };
    struct identity *identities[] = { &context.usr, &context.etc, &context.database };
    for (unsigned index = 0; index < 3; ++index) {
        int fd = directory_at(context.root_fd, names[index]);
        bool valid = fd >= 0 && fstat(fd, &metadata) == 0 && metadata.st_uid == owner &&
            identify_fd(fd, identities[index]);
        if (fd >= 0) close(fd);
        if (!valid) return early_failure("private-directories", EINVAL, false);
    }
    if (!identify("/usr", &context.outer_usr) || !identify("/etc", &context.outer_etc) ||
            !identify("/var/lib/dpkg", &context.outer_database) ||
            !identify("/proc/self/ns/user", &context.user_namespace) ||
            !identify("/proc/self/ns/mnt", &context.mount_namespace) ||
            !identify("/proc/self/ns/pid", &context.pid_namespace))
        return early_failure("outer-identities", errno, false);
    if (snprintf(context.marker, sizeof(context.marker), ".darling-isolation-%s", argv[3]) >= (int)sizeof(context.marker))
        return early_failure("marker", EINVAL, false);
    int self_pidfd = pidfd_open_native(getpid());
    if (self_pidfd < 0) return early_failure("pidfd", errno, true);
    close(self_pidfd);
    pid_t parent = getppid();
    if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent || prctl(PR_SET_CHILD_SUBREAPER, 1))
        return early_failure("supervisor-lifetime", errno, true);
    struct sigaction action = { .sa_handler = expired };
    sigemptyset(&action.sa_mask);
    sigaction(SIGALRM, &action, NULL);
    alarm(25);
    int message[2], control[2];
    if (pipe2(message, O_CLOEXEC) || pipe2(control, O_CLOEXEC)) return early_failure("protocol", errno, false);
    context.message_fd = message[1];
    context.control_fd = control[0];
    context.parent_message_fd = message[0];
    context.parent_control_fd = control[1];
    void *stack = malloc(STACK_BYTES);
    if (!stack) return early_failure("stack", ENOMEM, false);
    pid_t child = clone(namespace_init, (char *)stack + STACK_BYTES, CLONE_NEWNS | CLONE_NEWPID | SIGCHLD, &context);
    if (child < 0) return early_failure("namespaces", errno, true);
    watched_pid = child;
    int child_fd = pidfd_open_native(child), worker_fd = -1, status = 0;
    watched_pidfd = child_fd;
    close(message[1]); close(control[0]); close(context.root_fd);
    struct observed ready = { 0 }, value = { 0 };
    bool passed = child_fd >= 0 && transfer(message[0], &ready, sizeof(ready), false, 4000) &&
        ready.magic == MAGIC && ready.stage == READY && ready.error == 0 && ready.pid == 1;
    char acknowledgement = 'G';
    if (passed) passed = transfer(control[1], &acknowledgement, 1, true, 1000) &&
        transfer(message[0], &value, sizeof(value), false, 12000) &&
        value.magic == MAGIC && value.stage == COMPLETE && value.error == 0;
    pid_t worker = -1;
    struct identity outer_child_mount, outer_child_pid;
    char path[128];
    if (passed) {
        snprintf(path, sizeof(path), "/proc/%d/ns/mnt", child);
        passed = identify(path, &outer_child_mount) && same(outer_child_mount, value.mount_namespace);
        snprintf(path, sizeof(path), "/proc/%d/ns/pid", child);
        passed = passed && identify(path, &outer_child_pid) && same(outer_child_pid, value.pid_namespace) &&
            read_worker(child, &worker) && getpgid(worker) == worker;
        if (passed) { worker_fd = pidfd_open_native(worker); passed = worker_fd >= 0; }
    }
    /* A zombie still has a PID/process group and can yield a pidfd. Both
     * retained lifetimes must be nonterminal before teardown is exercised. */
    bool live_before_teardown = passed && still_running(child_fd) && still_running(worker_fd);
    passed = passed && live_before_teardown;
    bool killed = child_fd >= 0 ? pidfd_kill(child_fd) == 0 : kill(child, SIGKILL) == 0;
    bool cleanup = child_fd >= 0 && wait_dead(child_fd, 4000);
    if (cleanup) cleanup = waitpid(child, &status, 0) == child;
    if (worker_fd >= 0) cleanup = wait_dead(worker_fd, 4000) && cleanup;
    /* Reap any descendant adopted by the supervisor. A live child fails the
     * teardown observation; unrelated host processes are never signaled. */
    if (cleanup) {
        int descendant;
        pid_t reaped;
        do { reaped = waitpid(-1, &descendant, WNOHANG); } while (reaped > 0);
        cleanup = reaped == -1 && errno == ECHILD;
    }
    struct identity final_namespace;
    bool outer_unchanged = identify("/proc/self/ns/mnt", &final_namespace) && same(final_namespace, context.mount_namespace);
    passed = passed && killed && cleanup && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL && outer_unchanged;
    printf("{\"format\":1,\"kind\":\"native-package-isolation-control\",\"status\":\"%s\","
           "\"child_started\":true,\"child_stage\":%d,\"child_errno\":%d,\"cleanup_observed\":%s,"
           "\"outer_mount_namespace_unchanged\":%s,\"init_host_pid\":%d,\"worker_host_pid\":%d,"
           "\"worker_inner_pid\":%d,\"inner_pid\":%d,\"private_proc_count\":%d,"
           "\"inherited_pipe_descriptors\":%d,\"query_status\":%d,\"query_output_bytes\":%d,"
           "\"detached_worker_observed\":%s,\"lifetimes_live_before_teardown\":%s,\"teardown_signal\":%d,\"root\":",
           passed ? "passed" : "failed", value.stage, value.error, cleanup ? "true" : "false",
           outer_unchanged ? "true" : "false", child, worker, value.worker_pid, value.pid,
           value.proc_count, value.pipe_descriptors, value.query_status, value.query_bytes,
           worker_fd >= 0 ? "true" : "false", live_before_teardown ? "true" : "false",
           WIFSIGNALED(status) ? WTERMSIG(status) : 0);
    print_identity(value.root); printf(",\"usr\":"); print_identity(value.usr);
    printf(",\"etc\":"); print_identity(value.etc); printf(",\"database\":"); print_identity(value.database);
    printf(",\"user_namespace\":"); print_identity(value.user_namespace);
    printf(",\"mount_namespace\":"); print_identity(value.mount_namespace);
    printf(",\"pid_namespace\":"); print_identity(value.pid_namespace);
    printf("}\n");
    close(message[0]); close(control[1]);
    if (child_fd >= 0) close(child_fd);
    if (worker_fd >= 0) close(worker_fd);
    free(stack);
    alarm(0);
    return passed ? 0 : 1;
}
