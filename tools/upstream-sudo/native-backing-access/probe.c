/* Fixed native backing-access measurement. No guest or arbitrary command. */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/capability.h>
#include <linux/mount.h>
#include <sys/statvfs.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/fsuid.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>


#define OBJECTS 128
#define DEPTH 8
#define DATA_BYTES 512
#define PATH_BYTES 1024
#define MAGIC UINT32_C(0x4e424131)
static const char lower_bytes[] = "Native lower access payload.\n";
static const char changed_bytes[] = "Native copied-up payload.\n";
static const char public_bytes[] = "Native public control.\n";
static const char upper_bytes[] = "Native existing upper.\n";
static const char host_bytes[] = "Native restricted host control.\n";

struct identity { uint64_t dev, ino; };
struct entry {
    char path[PATH_BYTES];
    struct stat state;
    int error;
    size_t length;
    unsigned char data[DATA_BYTES];
};
struct tree { size_t count; struct entry entries[OBJECTS]; };
enum { READ, SEARCH, WRITE, AFTER_WRITE, ZERO, OTHER, PUBLIC, UPPER,
       ORIGINAL, VIEW_READ, VIEW_WRITE, HOST_PRIVATE, HOST_PUBLIC, ACCESS_COUNT };
static const char *access_names[ACCESS_COUNT] = {
    "merged-read", "merged-search", "merged-write", "merged-after-write",
    "merged-zero", "merged-unmapped-owner", "merged-public", "existing-upper",
    "original-lower-read", "lower-view-read", "lower-view-write", "host-restricted", "host-public"
};
struct access_result { int attempted, stage, error; struct entry object; };
struct actor_result {
    uint32_t magic;
    int inner_pid, host_pid, parent_host_pid, error;
    unsigned int uids[4], gids[4];
    int groups, capabilities_zero, no_new_privs, death_signal;
    struct identity userns;
    struct access_result access[ACCESS_COUNT];
};
struct notice {
    uint32_t magic;
    int stage, error, inner_pid, outcome;
    struct identity mountns, pidns, userns;
};
struct context {
    char root[PATH_MAX], merged[PATH_MAX], view[PATH_MAX];
    uid_t uid;
    gid_t gid;
    bool mapped;
    struct identity pinned;
    int root_fd, message, control, unused_message, unused_control;
};
static bool same(struct identity a, struct identity b) { return a.dev == b.dev && a.ino == b.ino; }
static struct identity identity_of(struct stat state) { return (struct identity){state.st_dev, state.st_ino}; }
static bool identify(const char *path, struct identity *out)
{
    struct stat state;
    if (stat(path, &state)) return false;
    *out = identity_of(state);
    return true;
}

static void string(const char *value)
{
    putchar('"');
    for (const unsigned char *p = (const unsigned char *)value; *p; ++p) {
        if (*p == '"' || *p == '\\') printf("\\%c", *p);
        else if (*p < 32 || *p >= 127) printf("\\u%04x", *p);
        else putchar(*p);
    }
    putchar('"');
}

static int64_t milliseconds(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return -1;
    return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static bool transfer(int fd, void *buffer, size_t length, bool sending, int timeout)
{
    unsigned char *at = buffer;
    int64_t end = milliseconds() + timeout;
    while (length) {
        int64_t remaining = end - milliseconds();
        if (remaining <= 0) { errno = ETIMEDOUT; return false; }
        struct pollfd item = { .fd = fd, .events = sending ? POLLOUT : POLLIN };
        int ready = poll(&item, 1, (int)remaining);
        if (ready < 0 && errno == EINTR) continue;
        if (ready <= 0 || (item.revents & (POLLERR | POLLNVAL))) { errno = ETIMEDOUT; return false; }
        ssize_t count = sending ? write(fd, at, length) : read(fd, at, length);
        if (count < 0 && (errno == EINTR || errno == EAGAIN)) continue;
        if (count <= 0) { if (!count) errno = EPIPE; return false; }
        at += count;
        length -= (size_t)count;
    }
    return true;
}

static int lifetime(pid_t pid) { return (int)syscall(SYS_pidfd_open, pid, 0); }
static bool running(int fd)
{
    struct pollfd item = { .fd = fd, .events = POLLIN };
    int result;
    do { result = poll(&item, 1, 0); } while (result < 0 && errno == EINTR);
    return fd >= 0 && result == 0 && item.revents == 0;
}
static bool terminal(int fd, int timeout)
{
    if (fd < 0) return false;
    int64_t end = milliseconds() + timeout;
    for (;;) {
        int64_t left = end - milliseconds();
        if (left <= 0) return false;
        struct pollfd item = { .fd = fd, .events = POLLIN };
        int result = poll(&item, 1, (int)left);
        if (result < 0 && errno == EINTR) continue;
        return result > 0 && (item.revents & (POLLIN | POLLHUP)) && !(item.revents & (POLLERR | POLLNVAL));
    }
}
static bool kill_lifetime(int fd) { return syscall(SYS_pidfd_send_signal, fd, SIGKILL, NULL, 0) == 0; }

static ssize_t read_text(const char *path, char *text, size_t capacity)
{
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return -1;
    size_t used = 0;
    for (;;) {
        ssize_t count = read(fd, text + used, capacity - used - 1);
        if (count < 0 && errno == EINTR) continue;
        if (count < 0) { close(fd); return -1; }
        if (!count) break;
        used += (size_t)count;
        if (used == capacity - 1) { close(fd); errno = EOVERFLOW; return -1; }
    }
    close(fd);
    text[used] = 0;
    return (ssize_t)used;
}

static bool mount_id(int fd, unsigned long *number)
{
    char path[64], bytes[4096], *end;
    snprintf(path, sizeof(path), "/proc/self/fdinfo/%d", fd);
    if (read_text(path, bytes, sizeof(bytes)) < 0) return false;
    char *field = strstr(bytes, "mnt_id:");
    if (!field || (field != bytes && field[-1] != '\n')) return false;
    errno = 0;
    *number = strtoul(field + 7, &end, 10);
    return !errno && *number && *end == '\n';
}

static bool mount_record(int fd, const char *label)
{
    unsigned long number;
    struct statfs fs;
    struct stat state;
    if (!mount_id(fd, &number) || fstatfs(fd, &fs) || fstat(fd, &state)) return false;
    FILE *stream = fopen("/proc/self/mountinfo", "re");
    if (!stream) return false;
    char line[65536], found[65536] = "";
    size_t total = 0;
    bool okay = true;
    int matches = 0;
    while (fgets(line, sizeof(line), stream)) {
        size_t length = strlen(line);
        total += length;
        if (!length || line[length - 1] != '\n' || total > 4 * 1024 * 1024) { okay = false; break; }
        char *end;
        errno = 0;
        unsigned long current = strtoul(line, &end, 10);
        if (errno || end == line || *end != ' ') { okay = false; break; }
        if (current == number) {
            if (++matches != 1) { okay = false; break; }
            memcpy(found, line, length + 1);
        }
    }
    if (ferror(stream)) okay = false;
    fclose(stream);
    if (!okay || matches != 1) return false;
    printf("{\"event\":\"mount-observation\",\"label\":"); string(label);
    printf(",\"mount_id\":%lu,\"filesystem_magic\":%ju,\"filesystem_id\":[%d,%d],\"object\":[%ju,%ju],\"mountinfo\":",
           number, (uintmax_t)fs.f_type, fs.f_fsid.__val[0], fs.f_fsid.__val[1],
           (uintmax_t)state.st_dev, (uintmax_t)state.st_ino);
    string(found); puts("}");
    return true;
}

/* Read-atime is intentionally excluded; our own observations can update it. */
static bool unchanged(struct stat a, struct stat b)
{
    return a.st_dev == b.st_dev && a.st_ino == b.st_ino && a.st_uid == b.st_uid && a.st_gid == b.st_gid &&
        a.st_mode == b.st_mode && a.st_nlink == b.st_nlink && a.st_rdev == b.st_rdev && a.st_size == b.st_size &&
        a.st_mtim.tv_sec == b.st_mtim.tv_sec && a.st_mtim.tv_nsec == b.st_mtim.tv_nsec &&
        a.st_ctim.tv_sec == b.st_ctim.tv_sec && a.st_ctim.tv_nsec == b.st_ctim.tv_nsec;
}

static bool capture(int directory, const char *name, const char *path, bool missing, struct entry *out)
{
    memset(out, 0, sizeof(*out));
    if (snprintf(out->path, sizeof(out->path), "%s", path) >= (int)sizeof(out->path)) { errno = EOVERFLOW; return false; }
    if (fstatat(directory, name, &out->state, AT_SYMLINK_NOFOLLOW)) {
        out->error = errno;
        return missing && errno == ENOENT;
    }
    if (!S_ISREG(out->state.st_mode)) return true;
    if (out->state.st_size < 0 || out->state.st_size > DATA_BYTES) { errno = EFBIG; return false; }
    int fd = openat(directory, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return false;
    struct stat before, after;
    bool okay = fstat(fd, &before) == 0 && unchanged(before, out->state);
    size_t used = 0;
    while (okay && used < (size_t)before.st_size) {
        ssize_t amount = read(fd, out->data + used, (size_t)before.st_size - used);
        if (amount < 0 && errno == EINTR) continue;
        if (amount <= 0) { okay = false; break; }
        used += (size_t)amount;
    }
    unsigned char extra;
    if (okay && read(fd, &extra, 1) != 0) okay = false;
    if (fstat(fd, &after) || !unchanged(out->state, after)) okay = false;
    close(fd);
    out->length = used;
    return okay;
}

static bool scan_tree(int fd, const char *prefix, unsigned depth, unsigned long expected_mount, struct tree *out)
{
    if (depth > DEPTH || out->count >= OBJECTS) { errno = EOVERFLOW; return false; }
    struct entry *self = &out->entries[out->count++];
    if (!capture(fd, ".", prefix, false, self)) return false;
    unsigned long current_mount;
    if (!mount_id(fd, &current_mount) || current_mount != expected_mount) { errno = EXDEV; return false; }
    int copy = openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (copy < 0) return false;
    DIR *directory = fdopendir(copy);
    if (!directory) { close(copy); return false; }
    bool okay = true;
    struct dirent *item;
    errno = 0;
    while ((item = readdir(directory))) {
        if (!strcmp(item->d_name, ".") || !strcmp(item->d_name, "..")) continue;
        char path[PATH_BYTES];
        if (snprintf(path, sizeof(path), "%s%s%s", prefix, *prefix ? "/" : "", item->d_name) >= (int)sizeof(path)) { okay = false; errno = EOVERFLOW; break; }
        struct stat state;
        if (fstatat(fd, item->d_name, &state, AT_SYMLINK_NOFOLLOW)) { okay = false; break; }
        if (S_ISDIR(state.st_mode)) {
            int child = openat(fd, item->d_name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
            struct stat opened;
            okay = child >= 0 && fstat(child, &opened) == 0 && unchanged(state, opened) &&
                scan_tree(child, path, depth + 1, expected_mount, out);
            if (child >= 0) close(child);
        } else if (out->count >= OBJECTS) { okay = false; errno = EOVERFLOW; }
        else okay = capture(fd, item->d_name, path, false, &out->entries[out->count++]);
        if (!okay) break;
        errno = 0;
    }
    if (errno) okay = false;
    struct stat final;
    if (fstat(fd, &final) || !unchanged(self->state, final)) okay = false;
    closedir(directory);
    return okay;
}

static const char *kind(mode_t mode)
{
    return S_ISREG(mode) ? "regular" : S_ISDIR(mode) ? "directory" : S_ISCHR(mode) ? "character" :
        S_ISLNK(mode) ? "symlink" : S_ISBLK(mode) ? "block" : S_ISFIFO(mode) ? "fifo" : "other";
}

static void print_entry(const struct entry *entry)
{
    printf("{\"path\":"); string(entry->path);
    printf(",\"errno\":%d", entry->error);
    if (!entry->error) {
        const struct stat *s = &entry->state;
        printf(",\"kind\":"); string(kind(s->st_mode));
        printf(",\"dev\":%ju,\"ino\":%ju,\"uid\":%ju,\"gid\":%ju,\"mode\":%u,\"nlink\":%ju,\"rdev\":%ju,\"size\":%jd,"
               "\"mtime_ns\":%jd,\"ctime_ns\":%jd,\"data_hex\":\"",
               (uintmax_t)s->st_dev, (uintmax_t)s->st_ino, (uintmax_t)s->st_uid, (uintmax_t)s->st_gid,
               (unsigned)(s->st_mode & 07777), (uintmax_t)s->st_nlink, (uintmax_t)s->st_rdev, (intmax_t)s->st_size,
               (intmax_t)s->st_mtim.tv_sec * 1000000000 + s->st_mtim.tv_nsec,
               (intmax_t)s->st_ctim.tv_sec * 1000000000 + s->st_ctim.tv_nsec);
        for (size_t i = 0; i < entry->length; ++i) printf("%02x", entry->data[i]);
        putchar('"');
    }
    putchar('}');
}

static bool snapshot(const char *path, const char *phase)
{
    int fd = open(path, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    unsigned long number;
    struct tree *tree = calloc(1, sizeof(*tree));
    bool okay = fd >= 0 && tree && mount_id(fd, &number) && scan_tree(fd, "", 0, number, tree);
    if (okay) {
        printf("{\"event\":\"backing-snapshot\",\"phase\":"); string(phase);
        printf(",\"mount_id\":%lu,\"entries\":[", number);
        for (size_t i = 0; i < tree->count; ++i) { if (i) putchar(','); print_entry(&tree->entries[i]); }
        puts("]}");
    }
    if (fd >= 0) close(fd);
    free(tree);
    return okay;
}

static bool plain_path(const char *path)
{
    if (path[0] != '/' || strlen(path) >= PATH_MAX - 128) return false;
    for (const unsigned char *p = (const unsigned char *)path; *p; ++p)
        if (*p <= 32 || *p >= 127 || *p == ',' || *p == ':' || *p == '\\') return false;
    return true;
}

static bool child_path(char *out, size_t capacity, const char *parent, const char *name)
{
    size_t a = strlen(parent), b = strlen(name);
    if (a + b + 2 > capacity) { errno = ENAMETOOLONG; return false; }
    memcpy(out, parent, a); out[a] = '/'; memcpy(out + a + 1, name, b + 1);
    return true;
}

static bool pinned_root(const struct context *ctx)
{
    struct stat actual;
    if (chdir(ctx->root) || stat(".", &actual)) return false;
    if (!same(identity_of(actual), ctx->pinned)) { errno = ESTALE; return false; }
    return true;
}

static bool make_directory(int parent, const char *name, mode_t mode, uid_t uid, gid_t gid)
{
    if (mkdirat(parent, name, 0700)) return false;
    int fd = openat(parent, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    bool okay = fd >= 0 && fchown(fd, uid, gid) == 0 && fchmod(fd, mode) == 0;
    if (fd >= 0) close(fd);
    return okay;
}
static bool credentials(struct actor_result *value)
{
    uid_t r, e, s;
    gid_t gr, ge, gs;
    struct __user_cap_header_struct header = {.version = _LINUX_CAPABILITY_VERSION_3};
    struct __user_cap_data_struct data[2] = {{0}};
    if (getresuid(&r, &e, &s) || getresgid(&gr, &ge, &gs) || syscall(SYS_capget, &header, data)) return false;
    value->uids[0] = r; value->uids[1] = e; value->uids[2] = s; value->uids[3] = setfsuid((uid_t)-1);
    value->gids[0] = gr; value->gids[1] = ge; value->gids[2] = gs; value->gids[3] = setfsgid((gid_t)-1);
    value->groups = getgroups(0, NULL);
    value->capabilities_zero = !data[0].effective && !data[0].permitted && !data[0].inheritable &&
        !data[1].effective && !data[1].permitted && !data[1].inheritable;
    for (int cap = 0; cap <= CAP_LAST_CAP; ++cap)
        if (prctl(PR_CAPBSET_READ, cap, 0, 0, 0) != 0 || prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_IS_SET, cap, 0, 0) != 0)
            value->capabilities_zero = 0;
    value->no_new_privs = prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0);
    return prctl(PR_GET_PDEATHSIG, &value->death_signal) == 0;
}

static bool empty_groups(const char *status)
{
    bool found = false;
    for (const char *line = status; *line;) {
        const char *end = strchr(line, '\n');
        if (!end) return false;
        if ((size_t)(end - line) >= 7 && !memcmp(line, "Groups:", 7)) {
            if (found) return false;
            /* proc status may separate an empty list with tabs and spaces.
             * No token, duplicate field or unterminated line is acceptable. */
            for (const char *at = line + 7; at < end; ++at)
                if (*at != ' ' && *at != '\t') return false;
            found = true;
        }
        line = end + 1;
    }
    return found;
}

static bool process_status(int host_pid, struct actor_result *out, bool verify)
{
    char path[64], bytes[16384];
    if (host_pid) snprintf(path, sizeof(path), "/proc/%d/status", host_pid);
    else strcpy(path, "/proc/self/status");
    if (read_text(path, bytes, sizeof(bytes)) < 0) return false;
    char *pid = strstr(bytes, "\nPid:\t"), *ppid = strstr(bytes, "\nPPid:\t");
    char *uid = strstr(bytes, "\nUid:\t"), *gid = strstr(bytes, "\nGid:\t");
    unsigned int u[4], g[4];
    int actual_pid, actual_parent;
    if (!pid || !ppid || !uid || !gid || sscanf(pid, "\nPid:\t%d", &actual_pid) != 1 ||
        sscanf(ppid, "\nPPid:\t%d", &actual_parent) != 1 ||
        sscanf(uid, "\nUid:\t%u %u %u %u", &u[0], &u[1], &u[2], &u[3]) != 4 ||
        sscanf(gid, "\nGid:\t%u %u %u %u", &g[0], &g[1], &g[2], &g[3]) != 4) return false;
    if (verify) {
        if (actual_pid != host_pid || actual_parent != out->parent_host_pid ||
            memcmp(u, out->uids, sizeof(u)) || memcmp(g, out->gids, sizeof(g)) || !empty_groups(bytes)) return false;
        const char *fields[] = {"CapInh:", "CapPrm:", "CapEff:", "CapBnd:", "CapAmb:"};
        for (size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); ++i) {
            char *field = strstr(bytes, fields[i]), *end;
            if (!field) return false;
            errno = 0;
            unsigned long long bits = strtoull(field + strlen(fields[i]), &end, 16);
            if (errno || bits || *end != '\n') return false;
        }
        return strstr(bytes, "\nNoNewPrivs:\t1\n") != NULL;
    }
    out->host_pid = actual_pid;
    out->parent_host_pid = actual_parent;
    return actual_pid > 1 && actual_parent > 1;
}

static bool drop_actor(const struct context *ctx, struct actor_result *value)
{
    if (setgroups(0, NULL) || prctl(PR_SET_KEEPCAPS, 0, 0, 0, 0) ||
        prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0, 0, 0)) return false;
    for (int cap = 0; cap <= CAP_LAST_CAP; ++cap) if (prctl(PR_CAPBSET_DROP, cap, 0, 0, 0)) return false;
    if (setresgid(ctx->gid, ctx->gid, ctx->gid) || setresuid(ctx->uid, ctx->uid, ctx->uid)) return false;
    struct __user_cap_header_struct header = {.version = _LINUX_CAPABILITY_VERSION_3};
    struct __user_cap_data_struct data[2] = {{0}};
    if (syscall(SYS_capset, &header, data) || prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) ||
        prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != 1 || !credentials(value)) return false;
    for (int i = 0; i < 4; ++i) if (value->uids[i] != ctx->uid || value->gids[i] != ctx->gid) return false;
    return value->groups == 0 && value->capabilities_zero == 1 && value->death_signal == SIGKILL &&
        value->no_new_privs == 1 && process_status(0, value, false) && identify("/proc/self/ns/user", &value->userns);
}

static bool actor_descriptors(int message, int control)
{
    int m = fcntl(message, F_DUPFD_CLOEXEC, 10), c = fcntl(control, F_DUPFD_CLOEXEC, 10);
    if (m < 0 || c < 0 || dup2(m, 3) != 3 || dup2(c, 4) != 4 || syscall(SYS_close_range, 5u, ~0u, 0u)) return false;
    /* No inherited directory or writable fixture FD survives into the actor. */
    close(0); close(1); close(2);
    return chdir("/") == 0;
}


static bool make_file(int directory, const char *name, mode_t mode, uid_t uid, gid_t gid, const char *data)
{
    int fd = openat(directory, name, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    size_t length = strlen(data);
    bool okay = fd >= 0 && write(fd, data, length) == (ssize_t)length &&
        fchown(fd, uid, gid) == 0 && fchmod(fd, mode) == 0 && fsync(fd) == 0;
    int saved = errno;
    if (fd >= 0 && close(fd) && okay) { okay = false; saved = errno; }
    errno = saved;
    return okay;
}

static bool prepare(const struct context *ctx)
{
    int root = open(".", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (root < 0) return false;
    bool okay = make_directory(root, "lower", 0755, 0, 0) &&
        make_directory(root, "upper", 0700, ctx->uid, ctx->gid) &&
        make_directory(root, "work", 0700, ctx->uid, ctx->gid) &&
        make_directory(root, "merged", 0700, 0, 0) &&
        make_directory(root, "lower-view", 0700, 0, 0) && make_directory(root, "host", 0755, 0, 0);
    int lower = -1, upper = -1, host = -1, search = -1;
    if (okay) {
        lower = openat(root, "lower", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        upper = openat(root, "upper", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        host = openat(root, "host", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        okay = lower >= 0 && upper >= 0 && host >= 0 &&
            make_file(lower, "read", 0400, 0, 0, lower_bytes) &&
            make_directory(lower, "search", 0700, 0, 0) &&
            make_file(lower, "write", 0600, 0, 0, lower_bytes) &&
            make_file(lower, "zero", 0000, 0, 0, lower_bytes) &&
            make_file(lower, "other", 0400, ctx->uid == 65534 ? 65533 : 65534,
                      ctx->gid == 65534 ? 65533 : 65534, lower_bytes) &&
            make_file(lower, "public", 0444, 0, 0, public_bytes) &&
            make_file(upper, "existing", 0600, ctx->uid, ctx->gid, upper_bytes) &&
            make_file(host, "restricted", 0400, 0, 0, host_bytes) &&
            make_file(host, "public", 0444, 0, 0, public_bytes);
    }
    if (okay) {
        search = openat(lower, "search", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        okay = search >= 0 && make_file(search, "secret", 0400, 0, 0, lower_bytes);
    }
    int saved = errno;
    if (search >= 0) close(search);
    if (host >= 0) close(host);
    if (upper >= 0) close(upper);
    if (lower >= 0) close(lower);
    close(root);
    errno = saved;
    return okay;
}

static void uapi(const char *stage, int error)
{
    printf("{\"event\":\"uapi\",\"stage\":"); string(stage);
    printf(",\"errno\":%d}\n", error);
}

struct map_notice { uint32_t magic; int error, stage, host_pid, parent_host_pid; struct identity userns; };

static bool write_map(int host_pid, const char *name, const char *value)
{
    char path[96];
    if (snprintf(path, sizeof(path), "/proc/%d/%s", host_pid, name) >= (int)sizeof(path)) { errno = EOVERFLOW; return false; }
    int fd = open(path, O_WRONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return false;
    size_t length = strlen(value);
    ssize_t count;
    do { count = write(fd, value, length); } while (count < 0 && errno == EINTR);
    int saved = count == (ssize_t)length ? 0 : count < 0 ? errno : EIO;
    if (close(fd) && !saved) saved = errno;
    if (saved) { errno = saved; return false; }
    return true;
}

/* Only this helper enters the mapping namespace; actors remain in the native
 * user namespace. The retained FD supplies one fixed mount-idmap parameter. */
static int make_mapping(const struct context *ctx, bool *capability_unavailable)
{
    *capability_unavailable = false;
    int messages[2], controls[2];
    if (pipe2(messages, O_CLOEXEC | O_NONBLOCK)) return -1;
    if (pipe2(controls, O_CLOEXEC | O_NONBLOCK)) { close(messages[0]); close(messages[1]); return -1; }
    pid_t child = fork();
    if (!child) {
        close(messages[0]); close(controls[1]);
        struct map_notice value = {.magic = MAGIC, .stage = 1};
        struct actor_result ids = {0};
        if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != 1) goto map_failed;
        value.stage = 2;
        if (unshare(CLONE_NEWUSER)) goto map_failed;
        value.stage = 3;
        if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != 1) goto map_failed;
        value.stage = 4;
        if (!identify("/proc/self/ns/user", &value.userns) || !process_status(0, &ids, false)) goto map_failed;
        goto map_ready;
map_failed:
        value.error = errno ? errno : EIO;
map_ready:
        value.host_pid = ids.host_pid; value.parent_host_pid = ids.parent_host_pid;
        if (!transfer(messages[1], &value, sizeof(value), true, 1000)) _exit(1);
        char go;
        if (!transfer(controls[0], &go, 1, false, 4000) || go != 'G') _exit(1);
        _exit(value.error ? 1 : 0);
    }
    close(messages[1]); close(controls[0]);
    if (child < 0) { close(messages[0]); close(controls[1]); return -1; }
    int pidfd = lifetime(child), result = -1, failure = 0, status = 0;
    struct map_notice ready = {0};
    struct actor_result parent = {0}, child_observed = {0};
    struct identity own, retained;
    bool okay = pidfd >= 0 && transfer(messages[0], &ready, sizeof(ready), false, 3000);
    if (!okay) failure = errno ? errno : EIO;
    if (okay && ready.error) {
        failure = ready.error; okay = false;
        *capability_unavailable = ready.magic == MAGIC && ready.stage == 2;
    }
    if (ready.magic == MAGIC && ready.stage >= 2)
        uapi("unshare-user-namespace", ready.stage == 2 ? ready.error : 0);
    if (okay) {
        okay = ready.magic == MAGIC && ready.host_pid > 1 && process_status(0, &parent, false) &&
            process_status(ready.host_pid, &child_observed, false) && child_observed.host_pid == ready.host_pid &&
            child_observed.parent_host_pid == parent.host_pid && ready.parent_host_pid == parent.host_pid &&
            identify("/proc/self/ns/user", &own) &&
            !same(own, ready.userns) && running(pidfd);
        if (!okay) failure = EPROTO;
    }
    char path[96], uid_map[96], gid_map[96], uid_observed[256] = "", gid_observed[256] = "";
    snprintf(uid_map, sizeof(uid_map), "0 %u 1\n", ctx->uid);
    snprintf(gid_map, sizeof(gid_map), "0 %u 1\n", ctx->gid);
    if (okay) {
        snprintf(path, sizeof(path), "/proc/%d/ns/user", ready.host_pid);
        result = open(path, O_RDONLY | O_CLOEXEC);
        struct stat state;
        okay = result >= 0 && fstat(result, &state) == 0;
        retained = okay ? identity_of(state) : (struct identity){0};
        okay = okay && same(retained, ready.userns) && running(pidfd);
        if (!okay) failure = errno ? errno : ESTALE;
    }
    const char *names[] = {"uid_map", "setgroups", "gid_map"};
    const char *values[] = {uid_map, "deny\n", gid_map};
    for (size_t i = 0; okay && i < 3; ++i) {
        okay = write_map(ready.host_pid, names[i], values[i]);
        if (!okay) { failure = errno; *capability_unavailable = true; }
        uapi(names[i], okay ? 0 : failure);
    }
    if (okay) {
        snprintf(path, sizeof(path), "/proc/%d/uid_map", ready.host_pid);
        okay = read_text(path, uid_observed, sizeof(uid_observed)) >= 0;
        snprintf(path, sizeof(path), "/proc/%d/gid_map", ready.host_pid);
        okay = okay && read_text(path, gid_observed, sizeof(gid_observed)) >= 0 && running(pidfd);
        if (!okay) failure = errno ? errno : ESRCH;
    }
    char go = 'G';
    if (!transfer(controls[1], &go, 1, true, 1000) && !failure) { okay = false; failure = errno; }
    close(messages[0]); close(controls[1]);
    bool dead = pidfd >= 0 && terminal(pidfd, 2000);
    if (!dead) {
        if (pidfd >= 0) (void)kill_lifetime(pidfd); else (void)kill(child, SIGKILL);
        dead = pidfd >= 0 && terminal(pidfd, 2000);
        okay = false; *capability_unavailable = false; if (!failure) failure = ETIMEDOUT;
    }
    bool reaped = dead && waitpid(child, &status, WNOHANG) == child;
    if (pidfd >= 0) close(pidfd);
    if (!reaped || !WIFEXITED(status) || (WEXITSTATUS(status) != 0 && !ready.error)) *capability_unavailable = false;
    okay = okay && reaped && WIFEXITED(status) && WEXITSTATUS(status) == 0;
    printf("{\"event\":\"mapping-namespace\",\"host_pid\":%d,\"terminal_observed\":%s,\"reaped\":%s,"
           "\"wait_status\":%d,\"errno\":%d,\"namespace\":[%ju,%ju],\"uid_map\":",
           ready.host_pid, dead ? "true" : "false", reaped ? "true" : "false", status,
           okay ? 0 : failure ? failure : EIO, (uintmax_t)ready.userns.dev, (uintmax_t)ready.userns.ino);
    string(uid_observed); printf(",\"gid_map\":"); string(gid_observed); puts("}");
    if (!okay) { if (result >= 0) close(result); errno = failure ? failure : EIO; return -1; }
    return result;
}

static bool attach_lower(const struct context *ctx, int lower, int userns)
{
    int tree = (int)syscall(SYS_open_tree, lower, "", OPEN_TREE_CLONE | OPEN_TREE_CLOEXEC | AT_EMPTY_PATH);
    int error = tree < 0 ? errno : 0;
    uapi("open_tree-lower-clone", error);
    if (tree < 0) { errno = error; return false; }
    struct mount_attr attributes = {.attr_set = MOUNT_ATTR_RDONLY};
    if (ctx->mapped) { attributes.attr_set |= MOUNT_ATTR_IDMAP; attributes.userns_fd = (uint64_t)userns; }
    bool okay = syscall(SYS_mount_setattr, tree, "", AT_EMPTY_PATH, &attributes, sizeof(attributes)) == 0;
    error = okay ? 0 : errno;
    printf("{\"event\":\"lower-attributes\",\"readonly_requested\":true,\"idmap_requested\":%s,\"errno\":%d}\n",
           ctx->mapped ? "true" : "false", error);
    uapi("mount_setattr-lower", error);
    if (okay) {
        okay = syscall(SYS_move_mount, tree, "", AT_FDCWD, ctx->view, MOVE_MOUNT_F_EMPTY_PATH) == 0;
        error = okay ? 0 : errno;
        uapi("move_mount-lower", error);
    }
    close(tree);
    if (!okay) errno = error;
    return okay;
}

static bool mount_overlay(const struct context *ctx, int lower)
{
    char options[256], first[272];
    int upper = open("upper", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    int work = open("work", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (upper < 0 || work < 0) {
        int saved = errno;
        if (upper >= 0) close(upper);
        if (work >= 0) close(work);
        errno = saved; return false;
    }
    snprintf(options, sizeof(options), "lowerdir=/proc/self/fd/%d,upperdir=/proc/self/fd/%d,workdir=/proc/self/fd/%d", lower, upper, work);
    snprintf(first, sizeof(first), "%s,index=off", options);
    int first_error = mount("overlay", ctx->merged, "overlay", 0, first) == 0 ? 0 : errno;
    int second_error = -1;
    if (first_error == EINVAL) second_error = mount("overlay", ctx->merged, "overlay", 0, options) == 0 ? 0 : errno;
    printf("{\"event\":\"mount-attempt\",\"target\":"); string(ctx->merged);
    printf(",\"source\":\"overlay\",\"type\":\"overlay\",\"flags\":0,\"lower_fd\":%d,\"upper_fd\":%d,\"work_fd\":%d,\"attempts\":[{\"options\":", lower, upper, work);
    string(first); printf(",\"errno\":%d}", first_error);
    if (second_error >= 0) { printf(",{\"options\":"); string(options); printf(",\"errno\":%d}", second_error); }
    puts("]}");
    close(upper); close(work);
    if (first_error && second_error != 0) { errno = second_error < 0 ? first_error : second_error; return false; }
    return true;
}

/* Every data descriptor below is opened by the already observed ordinary actor.
 * Failed accesses are observations, not skipped controls or feature successes. */
static void access_object(const char *path, bool writing, struct access_result *out)
{
    memset(out, 0, sizeof(*out));
    out->attempted = 1; out->stage = 1;
    int fd = open(path, (writing ? O_RDWR : O_RDONLY) | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) { out->error = errno; return; }
    out->stage = 2;
    if (fstat(fd, &out->object.state)) goto failed;
    if (!S_ISREG(out->object.state.st_mode) || out->object.state.st_size < 0 || out->object.state.st_size > DATA_BYTES) {
        errno = EINVAL; goto failed;
    }
    if (writing) {
        out->stage = 3;
        ssize_t count = pwrite(fd, changed_bytes, sizeof(changed_bytes) - 1, 0);
        if (count != (ssize_t)sizeof(changed_bytes) - 1) { if (count >= 0) errno = EIO; goto failed; }
        out->stage = 4;
        if (ftruncate(fd, sizeof(changed_bytes) - 1)) goto failed;
        out->stage = 5;
        if (fsync(fd)) goto failed;
        if (fstat(fd, &out->object.state)) goto failed;
    }
    out->stage = 6;
    for (;;) {
        ssize_t count = pread(fd, out->object.data + out->object.length, DATA_BYTES - out->object.length, (off_t)out->object.length);
        if (count < 0 && errno == EINTR) continue;
        if (count < 0) goto failed;
        if (!count) break;
        out->object.length += (size_t)count;
        if (out->object.length == DATA_BYTES) { errno = EOVERFLOW; goto failed; }
    }
    struct stat after;
    out->stage = 7;
    if (fstat(fd, &after)) goto failed;
    if (!unchanged(out->object.state, after)) { errno = ESTALE; goto failed; }
    out->stage = 8;
    if (close(fd)) { out->error = errno; return; }
    out->stage = 0;
    return;
failed:
    out->error = errno ? errno : EIO;
    close(fd);
}

static void actor(const struct context *ctx, int message, int control)
{
    struct actor_result result = {.magic = MAGIC, .inner_pid = (int)getpid()};
    if (!actor_descriptors(message, control) || !drop_actor(ctx, &result) ||
        !transfer(3, &result, sizeof(result), true, 2000)) _exit(1);
    char go;
    if (!transfer(4, &go, 1, false, 3000) || go != 'G' || getppid() != 1) _exit(1);
    const char *relative[ACCESS_COUNT] = {
        "merged/read", "merged/search/secret", "merged/write", "merged/write", "merged/zero",
        "merged/other", "merged/public", "merged/existing", "lower/read", "lower-view/read",
        "lower-view/write", "host/restricted", "host/public"
    };
    for (int i = 0; i < ACCESS_COUNT; ++i) {
        char path[PATH_MAX];
        if (!child_path(path, sizeof(path), ctx->root, relative[i])) { result.error = errno; break; }
        access_object(path, i == WRITE || i == VIEW_WRITE, &result.access[i]);
    }
    (void)transfer(3, &result, sizeof(result), true, 2000);
    _exit(result.error ? 1 : 0);
}

static bool run_actor(const struct context *ctx)
{
    int messages[2], controls[2];
    if (pipe2(messages, O_CLOEXEC | O_NONBLOCK)) return false;
    if (pipe2(controls, O_CLOEXEC | O_NONBLOCK)) { close(messages[0]); close(messages[1]); return false; }
    pid_t child = fork();
    if (!child) actor(ctx, messages[1], controls[0]);
    close(messages[1]); close(controls[0]);
    if (child < 0) { close(messages[0]); close(controls[1]); return false; }
    int pidfd = lifetime(child), status = 0;
    struct actor_result ready = {0}, result = {0}, observer = {0};
    bool okay = pidfd >= 0;
    int failure = okay ? 0 : errno;
    if (okay && !transfer(messages[0], &ready, sizeof(ready), false, 4000)) { okay = false; failure = errno; }
    if (okay) {
        okay = ready.magic == MAGIC && ready.inner_pid == child && ready.groups == 0 &&
            ready.capabilities_zero == 1 && ready.no_new_privs == 1 && ready.death_signal == SIGKILL &&
            process_status(0, &observer, false) && ready.parent_host_pid == observer.host_pid &&
            process_status(ready.host_pid, &ready, true) && running(pidfd);
        for (int i = 0; i < 4; ++i)
            if (ready.uids[i] != ctx->uid || ready.gids[i] != ctx->gid) okay = false;
        if (!okay) failure = EPROTO;
    }
    if (okay) {
        char namespace_path[96];
        struct identity expected, observed;
        snprintf(namespace_path, sizeof(namespace_path), "/proc/%d/ns/user", ready.host_pid);
        okay = identify("/proc/self/ns/user", &expected) && identify(namespace_path, &observed) &&
            same(expected, observed) && same(expected, ready.userns);
        if (!okay) failure = EPROTO;
    }
    bool observed_drop = okay;
    char go = 'G';
    if (okay && (!transfer(controls[1], &go, 1, true, 1000) ||
        !transfer(messages[0], &result, sizeof(result), false, 7000))) { okay = false; failure = errno; }
    if (okay && result.magic != MAGIC) { okay = false; failure = EPROTO; }
    if (okay && result.error) { okay = false; failure = result.error; }
    close(messages[0]); close(controls[1]);
    bool exited = pidfd >= 0 && terminal(pidfd, 2000);
    if (!exited) {
        if (pidfd >= 0) (void)kill_lifetime(pidfd); else (void)kill(child, SIGKILL);
        exited = pidfd >= 0 && terminal(pidfd, 2000);
        okay = false; if (!failure) failure = ETIMEDOUT;
    }
    bool reaped = exited && waitpid(child, &status, WNOHANG) == child;
    if (pidfd >= 0) close(pidfd);
    printf("{\"event\":\"actor\",\"inner_pid\":%d,\"host_pid\":%d,\"parent_host_pid\":%d,"
           "\"drop_observed_before_open\":%s,\"terminal_observed\":%s,\"reaped\":%s,\"uids\":[%u,%u,%u,%u],\"gids\":[%u,%u,%u,%u],"
           "\"groups\":%d,\"capabilities_zero\":%s,\"no_new_privs\":%d,\"death_signal\":%d,\"wait_status\":%d,\"errno\":%d,\"user_namespace\":[%ju,%ju]}\n",
           ready.inner_pid, ready.host_pid, ready.parent_host_pid, observed_drop ? "true" : "false",
           exited ? "true" : "false", reaped ? "true" : "false",
           ready.uids[0], ready.uids[1], ready.uids[2], ready.uids[3], ready.gids[0], ready.gids[1], ready.gids[2], ready.gids[3],
           ready.groups, ready.capabilities_zero ? "true" : "false", ready.no_new_privs, ready.death_signal, status, failure,
           (uintmax_t)ready.userns.dev, (uintmax_t)ready.userns.ino);
    if (okay) for (int i = 0; i < ACCESS_COUNT; ++i) {
        const struct access_result *access = &result.access[i];
        printf("{\"event\":\"access\",\"name\":"); string(access_names[i]);
        printf(",\"attempted\":%s,\"stage\":%d,\"errno\":%d,\"object\":",
               access->attempted ? "true" : "false", access->stage, access->error);
        if (access->error) printf("null"); else print_entry(&access->object);
        puts("}");
        if (!access->attempted) { okay = false; failure = EPROTO; }
    }
    bool success = okay && reaped && WIFEXITED(status) && WEXITSTATUS(status) == 0;
    if (!success) errno = failure ? failure : EIO;
    return success;
}

static bool unmount_named(const char *path, const char *label)
{
    int error = umount2(path, 0) == 0 ? 0 : errno;
    printf("{\"event\":\"unmount\",\"label\":"); string(label);
    printf(",\"flags\":0,\"errno\":%d}\n", error);
    if (error) errno = error;
    return !error;
}

static int namespace_init(void *argument)
{
    const struct context *ctx = argument;
    close(ctx->unused_message); close(ctx->unused_control); close(ctx->root_fd);
    struct notice value = {.magic = MAGIC, .stage = 1, .inner_pid = (int)getpid()};
    if (prctl(PR_SET_PDEATHSIG, SIGKILL) || !identify("/proc/self/ns/mnt", &value.mountns) ||
        !identify("/proc/self/ns/pid", &value.pidns) || !identify("/proc/self/ns/user", &value.userns) ||
        !transfer(ctx->message, &value, sizeof(value), true, 1000)) _exit(1);
    char go;
    if (!transfer(ctx->control, &go, 1, false, 3000) || go != 'G') _exit(1);
    int lower = -1, userns = -1, view = -1;
    bool prepared = false, attached = false, mounted = false;
    value.outcome = 1;
    value.stage = 2;
    if (mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL)) {
        int error = errno;
        uapi("mount-private", error);
        value.outcome = 2;
        errno = error;
        goto failed;
    }
    uapi("mount-private", 0);
    if (!pinned_root(ctx)) goto failed;
    value.stage = 3;
    if (!prepare(ctx)) goto failed;
    prepared = true;
    const char *names[] = {"lower", "upper", "work", "merged", "host"};
    for (size_t i = 0; i < sizeof(names) / sizeof(names[0]); ++i) {
        int fd = open(names[i], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        bool okay = fd >= 0 && mount_record(fd, names[i]);
        int saved = errno;
        if (fd >= 0) close(fd);
        if (!okay) { errno = saved; goto failed; }
    }
    value.stage = 4;
    if (!snapshot("lower", "lower-before") || !snapshot("upper", "upper-before") || !snapshot("host", "host-before")) goto failed;
    lower = open("lower", O_PATH | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (lower < 0) goto failed;
    value.stage = 5;
    if (ctx->mapped) {
        bool unavailable = false;
        userns = make_mapping(ctx, &unavailable);
        if (userns < 0) { value.outcome = unavailable ? 2 : 1; goto failed; }
    }
    value.stage = 6;
    if (!attach_lower(ctx, lower, userns)) { value.outcome = 2; goto failed; }
    attached = true;
    value.stage = 7;
    view = open(ctx->view, O_PATH | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    struct stat original_state, view_state;
    struct statvfs view_fs;
    unsigned long original_mount = 0, view_mount = 0;
    if (view < 0 || fstat(lower, &original_state) || fstat(view, &view_state) || fstatvfs(view, &view_fs) ||
        !mount_id(lower, &original_mount) || !mount_id(view, &view_mount) ||
        !same(identity_of(original_state), identity_of(view_state)) || original_mount == view_mount ||
        !(view_fs.f_flag & ST_RDONLY) || !mount_record(view, "lower-view")) goto failed;
    printf("{\"event\":\"lower-binding\",\"source_object\":[%ju,%ju],\"view_object\":[%ju,%ju],"
           "\"source_mount_id\":%lu,\"view_mount_id\":%lu,\"view_fd\":%d,\"readonly_observed\":true,"
           "\"source_uid\":%ju,\"source_gid\":%ju,\"view_uid\":%ju,\"view_gid\":%ju}\n",
           (uintmax_t)original_state.st_dev, (uintmax_t)original_state.st_ino,
           (uintmax_t)view_state.st_dev, (uintmax_t)view_state.st_ino, original_mount, view_mount, view,
           (uintmax_t)original_state.st_uid, (uintmax_t)original_state.st_gid,
           (uintmax_t)view_state.st_uid, (uintmax_t)view_state.st_gid);
    value.stage = 8;
    if (!mount_overlay(ctx, view)) { value.outcome = 2; goto failed; }
    mounted = true;
    value.stage = 9;
    int merged = open(ctx->merged, O_PATH | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    bool observed = merged >= 0 && mount_record(merged, "overlay");
    int saved = errno;
    if (merged >= 0) close(merged);
    if (!observed) { errno = saved; goto failed; }
    value.stage = 10;
    if (!run_actor(ctx)) goto failed;
    value.error = 0;
    value.outcome = 0;
    goto finish;
failed:
    value.error = errno ? errno : EIO;
finish:
    if (view >= 0) close(view);
    if (mounted) {
        if (unmount_named(ctx->merged, "overlay")) mounted = false;
        else { value.stage = 11; value.error = errno; value.outcome = 1; }
    }
    if (attached && !unmount_named(ctx->view, "lower-view")) { value.stage = 11; value.error = errno; value.outcome = 1; }
    if (userns >= 0) close(userns);
    if (lower >= 0) close(lower);
    if (prepared && !mounted && (!snapshot("lower", "lower-after") || !snapshot("upper", "upper-after") || !snapshot("host", "host-after"))) {
        value.stage = 12; value.error = errno ? errno : EIO; value.outcome = 1;
    }
    if (!value.outcome) value.stage = 13;
    (void)transfer(ctx->message, &value, sizeof(value), true, 2000);
    /* The exact init remains alive for pidfd-observed forced namespace teardown. */
    for (;;) pause();
}
/* Cleanup has no path traversal, symlink following, or mount crossing. It
 * handles only the bounded tree created inside the initially empty pin. */
static bool clean_directory(int fd, unsigned long wanted_mount, unsigned depth, size_t *count)
{
    unsigned long number;
    if (depth > DEPTH || !mount_id(fd, &number) || number != wanted_mount) { errno = EXDEV; return false; }
    int copy = openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (copy < 0) return false;
    DIR *directory = fdopendir(copy);
    if (!directory) { close(copy); return false; }
    bool okay = true;
    struct dirent *item;
    errno = 0;
    while ((item = readdir(directory))) {
        if (!strcmp(item->d_name, ".") || !strcmp(item->d_name, "..")) continue;
        if (++*count > OBJECTS) { okay = false; errno = EOVERFLOW; break; }
        if (depth == 0 && strcmp(item->d_name, "lower") && strcmp(item->d_name, "upper") &&
            strcmp(item->d_name, "work") && strcmp(item->d_name, "merged") &&
            strcmp(item->d_name, "lower-view") && strcmp(item->d_name, "host")) { okay = false; errno = EINVAL; break; }
        int pin = openat(fd, item->d_name, O_PATH | O_NOFOLLOW | O_CLOEXEC);
        struct stat before, now;
        if (pin < 0 || fstat(pin, &before) || !mount_id(pin, &number) || number != wanted_mount) {
            if (pin >= 0) close(pin);
            okay = false; errno = EXDEV; break;
        }
        if (S_ISLNK(before.st_mode)) { close(pin); okay = false; errno = ELOOP; break; }
        if (S_ISDIR(before.st_mode)) {
            int child = openat(fd, item->d_name, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
            okay = child >= 0 && fstat(child, &now) == 0 && same(identity_of(before), identity_of(now)) &&
                clean_directory(child, wanted_mount, depth + 1, count);
            if (child >= 0) close(child);
        }
        if (okay) okay = fstatat(fd, item->d_name, &now, AT_SYMLINK_NOFOLLOW) == 0 &&
            same(identity_of(before), identity_of(now)) && unlinkat(fd, item->d_name, S_ISDIR(before.st_mode) ? AT_REMOVEDIR : 0) == 0;
        close(pin);
        if (!okay) break;
        errno = 0;
    }
    if (errno) okay = false;
    closedir(directory);
    return okay;
}

static bool empty_directory(int fd)
{
    int copy = openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (copy < 0) return false;
    DIR *directory = fdopendir(copy);
    if (!directory) { close(copy); return false; }
    bool empty = true;
    struct dirent *item;
    errno = 0;
    while ((item = readdir(directory)))
        if (strcmp(item->d_name, ".") && strcmp(item->d_name, "..")) { empty = false; break; }
    if (errno) empty = false;
    closedir(directory);
    return empty;
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc != 5 || geteuid() != 0 || getuid() != 0) {
        puts("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"privilege-or-arguments\",\"child_started\":false,\"cleanup_observed\":true}");
        return 2;
    }
    signal(SIGPIPE, SIG_IGN);
    signal(SIGCHLD, SIG_DFL);
    struct context ctx = {0};
    char canonical[PATH_MAX], *end;
    errno = 0;
    unsigned long uid = strtoul(argv[2], &end, 10);
    bool valid = !errno && !*end && uid > 0 && uid < UINT_MAX;
    errno = 0;
    unsigned long gid = strtoul(argv[3], &end, 10);
    valid = valid && !errno && !*end && gid > 0 && gid < UINT_MAX && plain_path(argv[1]) &&
        realpath(argv[1], canonical) && !strcmp(canonical, argv[1]);
    if (!valid) { puts("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"root-guard\",\"child_started\":false,\"cleanup_observed\":false}"); return 2; }
    if (strcmp(argv[4], "baseline") && strcmp(argv[4], "mapped-lower")) return 2;
    ctx.mapped = !strcmp(argv[4], "mapped-lower");
    strcpy(ctx.root, canonical);
    if (!child_path(ctx.merged, sizeof(ctx.merged), canonical, "merged") ||
        !child_path(ctx.view, sizeof(ctx.view), canonical, "lower-view")) return 1;
    ctx.uid = (uid_t)uid; ctx.gid = (gid_t)gid;
    ctx.root_fd = open(ctx.root, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    struct stat state;
    unsigned long root_mount;
    if (ctx.root_fd < 0 || fstat(ctx.root_fd, &state) || state.st_uid != ctx.uid || state.st_gid != ctx.gid ||
        (state.st_mode & 07777) != 0700 || !empty_directory(ctx.root_fd) || !mount_id(ctx.root_fd, &root_mount)) {
        puts("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"fresh-root\",\"child_started\":false,\"cleanup_observed\":false}"); return 2;
    }
    ctx.pinned = identity_of(state);
    char *outer_before = malloc(4 * 1024 * 1024), *outer_after = malloc(4 * 1024 * 1024);
    struct identity outer_mnt, outer_pid, outer_user;
    int self = lifetime(getpid());
    if (!outer_before || !outer_after || self < 0 || !running(self) || prctl(PR_SET_CHILD_SUBREAPER, 1) ||
        !identify("/proc/self/ns/mnt", &outer_mnt) || !identify("/proc/self/ns/pid", &outer_pid) ||
        !identify("/proc/self/ns/user", &outer_user) || read_text("/proc/self/mountinfo", outer_before, 4 * 1024 * 1024) < 0) {
        puts("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"observation-capability\",\"child_started\":false,\"cleanup_observed\":true}"); return 2;
    }
    close(self);
    int messages[2], controls[2];
    if (pipe2(messages, O_CLOEXEC | O_NONBLOCK) || pipe2(controls, O_CLOEXEC | O_NONBLOCK)) return 1;
    ctx.message = messages[1]; ctx.control = controls[0]; ctx.unused_message = messages[0]; ctx.unused_control = controls[1];
    const size_t stack_size = 2 * 1024 * 1024;
    void *stack = mmap(NULL, stack_size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK, -1, 0);
    if (stack == MAP_FAILED) return 1;
    pid_t child = clone(namespace_init, (char *)stack + stack_size, CLONE_NEWNS | CLONE_NEWPID | SIGCHLD, &ctx);
    int clone_error = errno;
    close(messages[1]); close(controls[0]);
    if (child < 0) {
        printf("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"namespaces\",\"errno\":%d,\"child_started\":false,\"cleanup_observed\":true}\n", clone_error);
        return 2;
    }
    int pidfd = lifetime(child), status = 0;
    struct notice ready = {0}, result = {0};
    bool okay = pidfd >= 0 && transfer(messages[0], &ready, sizeof(ready), false, 4000) && ready.magic == MAGIC &&
        ready.stage == 1 && ready.inner_pid == 1 && !same(ready.mountns, outer_mnt) && !same(ready.pidns, outer_pid) &&
        same(ready.userns, outer_user) && running(pidfd);
    bool boundaries = okay;
    char go = 'G';
    if (okay) okay = transfer(controls[1], &go, 1, true, 1000) &&
        transfer(messages[0], &result, sizeof(result), false, 50000) && result.magic == MAGIC && result.stage == 13 && !result.error && result.outcome == 0;
    close(messages[0]); close(controls[1]);
    bool alive = running(pidfd);
    bool signaled = pidfd >= 0 && kill_lifetime(pidfd);
    if (pidfd < 0) (void)kill(child, SIGKILL); /* direct unreaped child, cleanup only */
    bool dead = pidfd >= 0 && terminal(pidfd, 5000);
    bool reaped = dead && waitpid(child, &status, WNOHANG) == child;
    if (pidfd >= 0) close(pidfd);
    bool killed = reaped && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL;
    bool no_children = false;
    if (reaped) { int leftover_status = 0; errno = 0; no_children = waitpid(-1, &leftover_status, WNOHANG) == -1 && errno == ECHILD; }
    struct identity after_ns;
    struct stat after_root;
    bool outer_unchanged = identify("/proc/self/ns/mnt", &after_ns) && same(after_ns, outer_mnt) &&
        read_text("/proc/self/mountinfo", outer_after, 4 * 1024 * 1024) >= 0 && !strcmp(outer_before, outer_after);
    bool cleanup = boundaries && alive && signaled && dead && killed && no_children && outer_unchanged;
    size_t removed = 0;
    if (cleanup) cleanup = lstat(ctx.root, &after_root) == 0 && S_ISDIR(after_root.st_mode) && same(identity_of(after_root), ctx.pinned) &&
        clean_directory(ctx.root_fd, root_mount, 0, &removed) && empty_directory(ctx.root_fd);
    bool blocked = boundaries && result.magic == MAGIC && result.outcome == 2 && result.error > 0 && cleanup;
    okay = okay && cleanup;
    printf("{\"event\":\"supervisor\",\"status\":\"%s\",\"stage\":\"native-measurement\",\"child_started\":true,"
           "\"child_stage\":%d,\"child_errno\":%d,\"init_host_pid\":%d,\"init_inner_pid\":%d,"
           "\"mount_namespace\":[%ju,%ju],\"pid_namespace\":[%ju,%ju],\"user_namespace\":[%ju,%ju],"
           "\"namespace_boundaries_observed\":%s,\"init_alive_before_teardown\":%s,\"teardown_signal\":%d,"
           "\"init_terminal_observed\":%s,\"init_reaped\":%s,\"init_wait_status\":%d,\"init_killed_by_sigkill\":%s,\"no_children\":%s,\"outer_mounts_unchanged\":%s,"
           "\"cleanup_observed\":%s,\"removed_objects\":%zu,\"root\":[%ju,%ju]}\n",
           okay ? "completed" : blocked ? "blocked" : "failed", result.stage, result.error, child, ready.inner_pid,
           (uintmax_t)ready.mountns.dev, (uintmax_t)ready.mountns.ino, (uintmax_t)ready.pidns.dev, (uintmax_t)ready.pidns.ino,
           (uintmax_t)ready.userns.dev, (uintmax_t)ready.userns.ino, boundaries ? "true" : "false", alive ? "true" : "false",
           signaled ? SIGKILL : 0, dead ? "true" : "false", reaped ? "true" : "false", status, killed ? "true" : "false", no_children ? "true" : "false",
           outer_unchanged ? "true" : "false", cleanup ? "true" : "false", removed,
           (uintmax_t)ctx.pinned.dev, (uintmax_t)ctx.pinned.ino);
    close(ctx.root_fd); free(outer_before); free(outer_after); munmap(stack, stack_size);
    return okay ? 0 : blocked ? 2 : 1;
}
