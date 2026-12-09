/* Owned-child /proc memory feasibility fixture. No Darling runtime is launched.
 * Public contract/provenance: ../READ-DELIVERY-DESIGN-2026-12-08.md.
 * This is independently written; no kernel implementation is copied here. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>

struct observation {
    uint64_t address, page;
    int error;
    unsigned char sample[64];
};
struct transfer { ssize_t count; int error; };

static int exact_io(int fd, void *data, size_t count, bool write_data) {
    unsigned char *cursor = data;
    while (count) {
        ssize_t n = write_data ? write(fd, cursor, count) : read(fd, cursor, count);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return -1;
        cursor += n; count -= (size_t)n;
    }
    return 0;
}

static int receive(int fd, struct observation *value) {
    struct pollfd wait = { .fd = fd, .events = POLLIN };
    int status;
    do { status = poll(&wait, 1, 5000); } while (status < 0 && errno == EINTR);
    if (status <= 0) return -1;
    return exact_io(fd, value, sizeof(*value), false);
}

static void child_report(int fd, unsigned char *memory, size_t page, int error,
                         bool sample) {
    struct observation value = { .address = (uintptr_t)memory, .page = page,
                                  .error = error };
    if (!error && sample) {
        memcpy(value.sample, memory, 16);
        memcpy(value.sample + 16, memory + page - 16, 16);
        memcpy(value.sample + 32, memory + page, 16);
        memcpy(value.sample + 48, memory + page + 16, 16);
    }
    if (exact_io(fd, &value, sizeof(value), true)) _exit(3);
}

static int child_main(int control, int replies, uintptr_t requested) {
    long native_page = sysconf(_SC_PAGESIZE);
    if (native_page < 64) return 3;
    size_t page = (size_t)native_page;
    int flags = MAP_PRIVATE | MAP_ANONYMOUS;
    unsigned char *memory = mmap((void *)requested, page * 3, PROT_READ | PROT_WRITE,
                                flags | (requested ? MAP_FIXED_NOREPLACE : 0), -1, 0);
    if (memory == MAP_FAILED && requested && errno == EEXIST)
        memory = mmap(NULL, page * 3, PROT_READ | PROT_WRITE, flags, -1, 0);
    if (memory == MAP_FAILED) {
        child_report(replies, NULL, page, errno, false); return 3;
    }
    memset(memory, requested ? 0x55 : 0x11, page);
    memset(memory + page, requested ? 0x55 : 0x22, page);
    memset(memory + page * 2, 0x33, page);
    child_report(replies, memory, page, 0, true);
    for (;;) {
        char command;
        if (exact_io(control, &command, 1, false)) return 3;
        int error = 0;
        switch (command) {
            case 'N':
                if (mprotect(memory + page, page, PROT_NONE)) error = errno;
                break;
            case 'R':
                memset(memory + page, 0x22, page);
                if (mprotect(memory + page, page, PROT_READ)) error = errno;
                break;
            case 'V':
                if (mprotect(memory + page, page, PROT_READ | PROT_WRITE)) error = errno;
                break;
            case 'U':
                if (munmap(memory + page * 2, page)) error = errno;
                break;
            case 'E': {
                char a[24], b[24], c[32];
                snprintf(a, sizeof(a), "%d", control);
                snprintf(b, sizeof(b), "%d", replies);
                snprintf(c, sizeof(c), "%" PRIuPTR, (uintptr_t)memory);
                execl("/proc/self/exe", "retained-memory-probe", "--owned-child", a, b, c, (char *)NULL);
                error = errno;
                break;
            }
            case 'Q': return 0;
            default: error = EINVAL;
        }
        child_report(replies, memory, page, error, command == 'V');
        if (error) return 3;
    }
}

static int command(int control, int replies, char code, struct observation *value) {
    return exact_io(control, &code, 1, true) || receive(replies, value) || value->error;
}

static struct transfer deliver(int fd, uint64_t address, unsigned char fill, size_t size) {
    unsigned char bytes[16];
    memset(bytes, fill, sizeof(bytes));
    if (size > sizeof(bytes) || address > INT64_MAX)
        return (struct transfer){ -1, EOVERFLOW };
    errno = 0;
    ssize_t n = pwrite(fd, bytes, size, (off_t)address);
    return (struct transfer){ n, n < 0 ? errno : 0 };
}

static bool filled(const unsigned char *bytes, size_t count, unsigned char expected) {
    for (size_t i = 0; i < count; ++i) if (bytes[i] != expected) return false;
    return true;
}

static bool memory_fault(struct transfer value) {
    return value.count == -1 && (value.error == EIO || value.error == EFAULT);
}

int main(int argc, char **argv) {
    if (argc == 5 && !strcmp(argv[1], "--owned-child"))
        return child_main(atoi(argv[2]), atoi(argv[3]), (uintptr_t)strtoull(argv[4], NULL, 10));
    if (argc != 1) return 1;
    int controls[2] = {-1, -1}, replies[2] = {-1, -1};
    int proc = -1, memory = -1, replacement = -1, lifetime = -1;
    pid_t child = -1;
    const char *failure = NULL;
    bool permissions = false, image_bound = false, same_address = false, after_exit = false;
    struct transfer whole = {-2, 0}, zero = {-2, 0}, partial = {-2, 0}, inaccessible = {-2, 0};
    struct transfer readonly = {-2, 0}, unmapped = {-2, 0}, old_image = {-2, 0};
    struct transfer new_image = {-2, 0}, dead_old = {-2, 0}, dead_new = {-2, 0};
    struct utsname system = {0};
    (void)uname(&system);
    uid_t uids[3]; gid_t gids[3];
    if (getresuid(&uids[0], &uids[1], &uids[2]) || getresgid(&gids[0], &gids[1], &gids[2]))
        return 1;
    int group_count = getgroups(0, NULL);
    if (!uids[0] || !gids[0] || uids[0] != uids[1] || uids[0] != uids[2] ||
        gids[0] != gids[1] || gids[0] != gids[2] || group_count != 0) {
        failure = "ordinary_identity"; goto done;
    }
    if (pipe(controls) || pipe(replies)) { failure = "pipe"; goto done; }
    child = fork();
    if (child < 0) { failure = "fork"; goto done; }
    if (!child) {
        close(controls[1]); close(replies[0]);
        _exit(child_main(controls[0], replies[1], 0));
    }
    close(controls[0]); controls[0] = -1;
    close(replies[1]); replies[1] = -1;
    struct observation value;
    if (receive(replies[0], &value) || value.error) { failure = "initial_ready"; goto done; }
    const uint64_t address = value.address, page = value.page;
    lifetime = (int)syscall(SYS_pidfd_open, child, 0);
    if (lifetime < 0) { failure = "pidfd_capture"; goto done; }
    char path[64];
    snprintf(path, sizeof(path), "/proc/%ld", (long)child);
    proc = open(path, O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (proc < 0) { failure = "proc_directory_capture"; goto done; }
    memory = openat(proc, "mem", O_RDWR | O_CLOEXEC);
    if (memory < 0) { failure = "memory_capture"; goto done; }
    struct pollfd alive = { .fd = lifetime, .events = POLLIN | POLLHUP };
    if (poll(&alive, 1, 0) != 0) { failure = "capture_lifetime"; goto done; }
    if (command(controls[1], replies[0], 'N', &value)) { failure = "protect_none"; goto done; }
    whole = deliver(memory, address, 0xa1, 16);
    zero = deliver(memory, address + page, 0xa2, 0);
    partial = deliver(memory, address + page - 8, 0xa2, 16);
    inaccessible = deliver(memory, address + page + 16, 0xa3, 8);
    if (command(controls[1], replies[0], 'V', &value)) { failure = "observe_none"; goto done; }
    if (whole.count != 16 || zero.count != 0 || !filled(value.sample, 16, 0xa1) ||
        !filled(value.sample + 24, 8, 0xa2)) { failure = "writable_observation"; goto done; }
    permissions = partial.count == 8 && memory_fault(inaccessible) &&
                  filled(value.sample + 32, 32, 0x22);
    if (command(controls[1], replies[0], 'R', &value)) { failure = "protect_readonly"; goto done; }
    readonly = deliver(memory, address + page, 0xa4, 8);
    if (command(controls[1], replies[0], 'V', &value)) { failure = "observe_readonly"; goto done; }
    permissions = permissions && memory_fault(readonly) && filled(value.sample + 32, 16, 0x22);
    if (command(controls[1], replies[0], 'U', &value)) { failure = "unmap"; goto done; }
    unmapped = deliver(memory, address + page * 2, 0xa5, 8);
    permissions = permissions && memory_fault(unmapped);
    if (command(controls[1], replies[0], 'E', &value)) { failure = "replacement_ready"; goto done; }
    same_address = value.address == address;
    old_image = deliver(memory, value.address, 0xa6, 16);
    if (command(controls[1], replies[0], 'V', &value)) { failure = "observe_old_image"; goto done; }
    image_bound = old_image.count == 0 && filled(value.sample, 16, 0x55);
    replacement = openat(proc, "mem", O_RDWR | O_CLOEXEC);
    if (replacement < 0) { failure = "replacement_capture"; goto done; }
    new_image = deliver(replacement, value.address, 0xa7, 16);
    if (command(controls[1], replies[0], 'V', &value) || new_image.count != 16 ||
        !filled(value.sample, 16, 0xa7)) { failure = "replacement_observation"; goto done; }
    char quit = 'Q';
    if (exact_io(controls[1], &quit, 1, true)) { failure = "exit_request"; goto done; }
    int status;
    pid_t waited;
    do { waited = waitpid(child, &status, 0); } while (waited < 0 && errno == EINTR);
    if (waited != child) { failure = "reap"; goto done; }
    child = -1;
    if (!WIFEXITED(status) || WEXITSTATUS(status)) { failure = "child_exit"; goto done; }
    dead_old = deliver(memory, address, 0xa8, 16);
    dead_new = deliver(replacement, value.address, 0xa8, 16);
    int expired = openat(proc, "mem", O_RDWR | O_CLOEXEC);
    int expired_error = expired < 0 ? errno : 0;
    if (expired >= 0) close(expired);
    after_exit = dead_old.count == 0 && dead_new.count == 0 &&
                 (expired_error == ESRCH || expired_error == ENOENT);
done:
    if (child > 0) {
        (void)kill(child, SIGKILL);
        while (waitpid(child, NULL, 0) < 0 && errno == EINTR) {}
    }
    const int owned[] = {controls[0], controls[1], replies[0], replies[1], proc,
                         memory, replacement, lifetime};
    for (size_t i = 0; i < sizeof(owned) / sizeof(owned[0]); ++i)
        if (owned[i] >= 0) close(owned[i]);
    int result = failure ? 1 : permissions && image_bound && same_address && after_exit ? 0 : 2;
    printf("{\"schema\":1,\"runtime_qualified\":false,\"kernel_release\":\"%s\","
           "\"uids\":[%ju,%ju,%ju],\"gids\":[%ju,%ju,%ju],\"supplementary_groups\":%d,"
           "\"result\":\"%s\",\"failure\":\"%s\",\"permission_controls\":%s,"
           "\"image_binding\":%s,\"same_address_after_exec\":%s,\"post_exit_no_delivery\":%s,\"transfers\":{",
           system.release, (uintmax_t)uids[0], (uintmax_t)uids[1], (uintmax_t)uids[2],
           (uintmax_t)gids[0], (uintmax_t)gids[1], (uintmax_t)gids[2], group_count,
           result == 0 ? "bounded_compatible" : result == 2 ? "provider_limitation" : "fixture_failure",
           failure ? failure : "", permissions ? "true" : "false", image_bound ? "true" : "false",
           same_address ? "true" : "false", after_exit ? "true" : "false");
    const char *names[] = {"whole", "zero", "partial", "inaccessible", "readonly", "unmapped",
                           "old_image", "new_image", "dead_old", "dead_new"};
    struct transfer values[] = {whole, zero, partial, inaccessible, readonly, unmapped,
                                 old_image, new_image, dead_old, dead_new};
    for (size_t i = 0; i < sizeof(values) / sizeof(values[0]); ++i)
        printf("%s\"%s\":{\"count\":%zd,\"errno\":%d}", i ? "," : "", names[i], values[i].count, values[i].error);
    puts("}}");
    return result;
}
