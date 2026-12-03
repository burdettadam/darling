/* Fixed native managed-volume identity discriminator.
 * Local supervisor/receipt scaffolding follows this project's ownership-backend
 * control. This candidate recipe is independent of the production launcher.
 * No guest, package operation, arbitrary command, or open_by_handle_at call. */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/capability.h>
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
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define OBJECTS 128
#define DEPTH 8
#define DATA_BYTES 512
#define PATH_BYTES 1024
#define MAGIC UINT32_C(0x4d564c31)
#define HANDLE_BYTES 256
#define HANDLE_REQUEST_BYTES ((MAX_HANDLE_SZ < HANDLE_BYTES) ? MAX_HANDLE_SZ : HANDLE_BYTES)
#define OBSERVATIONS 40
_Static_assert(MAX_HANDLE_SZ > 0, "The native file-handle ABI must declare a positive bound");
static const char lower_bytes[] = "Darling managed-volume lower payload.\n";
static const char changed_bytes[] = "Darling managed-volume changed payload.\n";
static const char leaf_bytes[] = "Darling managed-volume directory leaf.\n";
static const char created_bytes[] = "Darling managed-volume created file.\n";
static const char orphan_bytes[] = "Darling managed-volume orphan before.\n";
static const char orphan_changed_bytes[] = "Darling managed-volume orphan changed.\n";
static const char reused_bytes[] = "Darling managed-volume reused name.\n";
struct observation_profile { const char *name, *options; int handle_flags; };
static const struct observation_profile profiles[] = {
    {"indexed-export", ",index=on,nfs_export=on,uuid=on,metacopy=off,redirect_dir=on,xino=on", AT_EMPTY_PATH},
    {"indexed-fid", ",index=on,nfs_export=off,uuid=on,metacopy=off,redirect_dir=on,xino=on", AT_EMPTY_PATH | AT_HANDLE_FID},
};
_Static_assert(AT_EMPTY_PATH == 4096 && AT_HANDLE_FID == 512, "Receipt flags match the public Linux ABI");
static const struct observation_profile *selected_profile = &profiles[0];

static bool select_profile(int argc, char **argv)
{
    selected_profile = &profiles[0];
    if (argc == 4) return true;
    if (argc != 6 || strcmp(argv[4], "--profile")) return false;
    for (size_t i = 0; i < sizeof(profiles) / sizeof(profiles[0]); ++i) {
        if (!strcmp(argv[5], profiles[i].name)) { selected_profile = &profiles[i]; return true; }
    }
    return false;
}

struct opaque_handle {
    int error, type, mount_id, flags;
    unsigned int bytes, reported_bytes, requested_bytes, abi_max_handle_bytes;
    unsigned char data[HANDLE_BYTES];
};

struct identity { uint64_t dev, ino; };
struct entry {
    char path[PATH_BYTES];
    struct stat state;
    int error;
    size_t length;
    unsigned char data[DATA_BYTES];
    bool attempted_handle;
    struct stat before_handle;
    struct opaque_handle handle;
};
struct tree { size_t count; struct entry entries[OBJECTS]; };
struct observation { char phase[32], object[32]; struct entry entry; };
struct actor_result {
    uint32_t magic;
    int inner_pid, host_pid, parent_host_pid, error;
    unsigned int uids[4], gids[4];
    int groups, capabilities_zero, no_new_privs, death_signal;
    int before, write_done, rename_done, directory_done, symlink_done, unlink_reuse_done, remount;
    int raw_lower_error, readonly_lower_error;
    unsigned count;
    struct observation observations[OBSERVATIONS];
};
struct notice { uint32_t magic; int stage, error, inner_pid; struct identity mountns, pidns, userns; };
struct context {
    char root[PATH_MAX], merged[PATH_MAX];
    uid_t uid;
    gid_t gid;
    struct identity pinned;
    int root_fd, message, control, unused_message, unused_control;
    int lower_fd, upper_fd, work_fd, target_fd, lower_readonly_fd;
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

static void capture_handle(int fd, struct opaque_handle *out)
{
    /* The request must fit both the public ABI maximum and our receipt cap.
     * Each profile uses one fixed flag set for every object; EOVERFLOW
     * does not select another buffer size, flag set, or identity API. */
    _Alignas(struct file_handle) unsigned char storage[sizeof(struct file_handle) + HANDLE_REQUEST_BYTES];
    memset(storage, 0, sizeof(storage));
    memset(out, 0, sizeof(*out));
    struct file_handle *value = (struct file_handle *)storage;
    value->handle_bytes = HANDLE_REQUEST_BYTES;
    out->requested_bytes = HANDLE_REQUEST_BYTES;
    out->abi_max_handle_bytes = MAX_HANDLE_SZ;
    out->flags = selected_profile->handle_flags;
    int number = 0;
    int result = name_to_handle_at(fd, "", value, &number, out->flags);
    out->error = result == 0 ? 0 : errno;
    out->reported_bytes = value->handle_bytes;
    out->mount_id = number;
    if (result == 0) {
        if (!value->handle_bytes || value->handle_bytes > HANDLE_REQUEST_BYTES) {
            out->error = EOVERFLOW;
            return;
        }
        out->type = value->handle_type;
        out->bytes = value->handle_bytes;
        memcpy(out->data, value->f_handle, out->bytes);
    }
}

static bool capture_fd(int fd, const char *path, bool handles, struct entry *out)
{
    memset(out, 0, sizeof(*out));
    if (snprintf(out->path, sizeof(out->path), "%s", path) >= (int)sizeof(out->path)) { errno = EOVERFLOW; return false; }
    /* Encoding a directory can itself cause copy-up on some configurations.
     * Take this observation after encoding; the paused-actor upper snapshot
     * separately records what exists before the first writable data open. */
    out->attempted_handle = handles;
    if (handles) {
        if (fstat(fd, &out->before_handle)) return false;
        capture_handle(fd, &out->handle);
    }
    if (fstat(fd, &out->state)) return false;
    if (S_ISREG(out->state.st_mode)) {
        if (out->state.st_size < 0 || out->state.st_size > DATA_BYTES) { errno = EFBIG; return false; }
        /* A descriptor retained before copy-up may expose bytes from a lower
         * file while fstat reports another size. Preserve both observations. */
        while (out->length < DATA_BYTES) {
            ssize_t amount = pread(fd, out->data + out->length,
                                  DATA_BYTES - out->length, (off_t)out->length);
            if (amount < 0 && errno == EINTR) continue;
            if (amount < 0) return false;
            if (!amount) break;
            out->length += (size_t)amount;
        }
        unsigned char extra;
        if (pread(fd, &extra, 1, (off_t)out->length) != 0) { errno = EIO; return false; }
    } else if (S_ISLNK(out->state.st_mode)) {
        ssize_t count = readlinkat(fd, "", (char *)out->data, sizeof(out->data));
        if (count < 0) return false;
        if ((size_t)count == sizeof(out->data)) { errno = EOVERFLOW; return false; }
        out->length = (size_t)count;
    }
    struct stat after;
    if (fstat(fd, &after) || !unchanged(out->state, after)) { errno = ESTALE; return false; }
    return true;
}

static bool capture_at(int directory, const char *name, const char *path, bool missing,
                       bool handles, struct entry *out)
{
    int pin = openat(directory, name, O_PATH | O_NOFOLLOW | O_CLOEXEC);
    if (pin < 0) {
        int error = errno;
        memset(out, 0, sizeof(*out));
        if (snprintf(out->path, sizeof(out->path), "%s", path) >= (int)sizeof(out->path)) { errno = EOVERFLOW; return false; }
        out->error = error;
        errno = error;
        return missing && error == ENOENT;
    }
    struct stat held, opened;
    int read_fd = -1;
    bool okay = fstat(pin, &held) == 0;
    if (okay && S_ISREG(held.st_mode)) {
        read_fd = openat(directory, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
        okay = read_fd >= 0 && fstat(read_fd, &opened) == 0 && unchanged(held, opened);
    }
    if (okay) okay = capture_fd(read_fd >= 0 ? read_fd : pin, path, handles, out);
    int saved = errno;
    if (read_fd >= 0) close(read_fd);
    close(pin);
    errno = saved;
    return okay;
}

static bool capture(int directory, const char *name, const char *path, bool missing, struct entry *out)
{
    return capture_at(directory, name, path, missing, false, out);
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

static void print_metadata(const struct stat *s)
{
    printf("{\"kind\":"); string(kind(s->st_mode));
    printf(",\"dev\":%ju,\"ino\":%ju,\"uid\":%ju,\"gid\":%ju,\"mode\":%u,\"nlink\":%ju,\"rdev\":%ju,\"size\":%jd,\"mtime_ns\":%jd,\"ctime_ns\":%jd}",
           (uintmax_t)s->st_dev, (uintmax_t)s->st_ino, (uintmax_t)s->st_uid, (uintmax_t)s->st_gid,
           (unsigned)(s->st_mode & 07777), (uintmax_t)s->st_nlink, (uintmax_t)s->st_rdev, (intmax_t)s->st_size,
           (intmax_t)s->st_mtim.tv_sec * 1000000000 + s->st_mtim.tv_nsec,
           (intmax_t)s->st_ctim.tv_sec * 1000000000 + s->st_ctim.tv_nsec);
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
        if (entry->attempted_handle) {
            const struct opaque_handle *h = &entry->handle;
            printf(",\"before_handle\":"); print_metadata(&entry->before_handle);
            printf(",\"handle\":{\"errno\":%d,\"flags\":%d,\"type\":%d,\"bytes\":%u,\"reported_bytes\":%u,"
                   "\"requested_bytes\":%u,\"abi_max_handle_bytes\":%u,\"mount_id\":%d,\"hex\":\"",
                   h->error, h->flags, h->type, h->bytes, h->reported_bytes,
                   h->requested_bytes, h->abi_max_handle_bytes, h->mount_id);
            for (unsigned i = 0; i < h->bytes; ++i) printf("%02x", h->data[i]);
            printf("\"}");
        }
    }
    putchar('}');
}

static bool snapshot_fd(int fd, const char *phase)
{
    unsigned long number;
    struct tree *tree = calloc(1, sizeof(*tree));
    bool okay = fd >= 0 && tree && mount_id(fd, &number) && scan_tree(fd, "", 0, number, tree);
    if (okay) {
        printf("{\"event\":\"backing-snapshot\",\"phase\":"); string(phase);
        printf(",\"mount_id\":%lu,\"entries\":[", number);
        for (size_t i = 0; i < tree->count; ++i) { if (i) putchar(','); print_entry(&tree->entries[i]); }
        puts("]}");
    }
    free(tree);
    return okay;
}

static bool observe_name(struct actor_result *result, int directory, const char *name,
                         const char *phase, const char *object, bool missing)
{
    if (result->count >= OBSERVATIONS) { errno = EOVERFLOW; return false; }
    struct observation *value = &result->observations[result->count];
    if (snprintf(value->phase, sizeof(value->phase), "%s", phase) >= (int)sizeof(value->phase) ||
        snprintf(value->object, sizeof(value->object), "%s", object) >= (int)sizeof(value->object)) { errno = EOVERFLOW; return false; }
    if (!capture_at(directory, name, object, missing, true, &value->entry)) return false;
    ++result->count;
    return true;
}

static bool observe_fd(struct actor_result *result, int fd, const char *phase, const char *object)
{
    if (result->count >= OBSERVATIONS) { errno = EOVERFLOW; return false; }
    struct observation *value = &result->observations[result->count];
    if (snprintf(value->phase, sizeof(value->phase), "%s", phase) >= (int)sizeof(value->phase) ||
        snprintf(value->object, sizeof(value->object), "%s", object) >= (int)sizeof(value->object)) { errno = EOVERFLOW; return false; }
    if (!capture_fd(fd, object, true, &value->entry)) return false;
    ++result->count;
    return true;
}

static void print_observations(const struct actor_result *result, unsigned first)
{
    for (unsigned i = first; i < result->count && i < OBSERVATIONS; ++i) {
        const struct observation *value = &result->observations[i];
        printf("{\"event\":\"object-observation\",\"phase\":"); string(value->phase);
        printf(",\"object\":"); string(value->object);
        printf(",\"entry\":"); print_entry(&value->entry); puts("}");
    }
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

static bool pinned_root(struct context *ctx)
{
    ctx->root_fd = open(ctx->root, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    struct stat actual;
    if (ctx->root_fd < 0 || fstat(ctx->root_fd, &actual)) return false;
    if (!same(identity_of(actual), ctx->pinned) || !S_ISDIR(actual.st_mode) ||
        actual.st_uid != ctx->uid || actual.st_gid != ctx->gid || (actual.st_mode & 07777) != 0700) {
        errno = ESTALE;
        return false;
    }
    return fchdir(ctx->root_fd) == 0;
}

static bool make_directory(int parent, const char *name, mode_t mode, uid_t uid, gid_t gid)
{
    if (mkdirat(parent, name, 0700)) return false;
    int fd = openat(parent, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    bool okay = fd >= 0 && fchown(fd, uid, gid) == 0 && fchmod(fd, mode) == 0;
    if (fd >= 0) close(fd);
    return okay;
}

static bool put_file(int parent, const char *name, const char *bytes, mode_t mode)
{
    int fd = openat(parent, name, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (fd < 0) return false;
    size_t length = strlen(bytes), used = 0;
    bool okay = true;
    while (used < length) {
        ssize_t count = write(fd, bytes + used, length - used);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { okay = false; break; }
        used += (size_t)count;
    }
    okay = okay && fchmod(fd, mode) == 0 && fsync(fd) == 0;
    int saved = errno;
    if (close(fd) && okay) { okay = false; saved = errno; }
    errno = saved;
    return okay;
}

static bool prepare(struct context *ctx)
{
    /* The original lower is not searchable by the ordinary actor. Its read-only
     * bind is additional protection, not a claim about writable aliases. */
    bool okay = make_directory(ctx->root_fd, "lower", 0700, 0, 0) &&
        make_directory(ctx->root_fd, "lower-ro", 0700, 0, 0) &&
        make_directory(ctx->root_fd, "upper", 0700, ctx->uid, ctx->gid) &&
        make_directory(ctx->root_fd, "work", 0700, 0, 0) &&
        make_directory(ctx->root_fd, "merged", 0700, 0, 0);
    if (!okay) return false;
    ctx->lower_fd = openat(ctx->root_fd, "lower", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    ctx->upper_fd = openat(ctx->root_fd, "upper", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    ctx->work_fd = openat(ctx->root_fd, "work", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    ctx->target_fd = openat(ctx->root_fd, "merged", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    int links = -1, directory = -1;
    okay = ctx->lower_fd >= 0 && ctx->upper_fd >= 0 && ctx->work_fd >= 0 && ctx->target_fd >= 0 &&
        make_directory(ctx->lower_fd, "links", 0777, 0, 0);
    if (okay) {
        links = openat(ctx->lower_fd, "links", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        okay = links >= 0 && put_file(links, "source", lower_bytes, 0666) &&
            linkat(links, "source", links, "alias", 0) == 0 &&
            put_file(links, "orphan", orphan_bytes, 0666) &&
            make_directory(links, "directory", 0777, 0, 0) && symlinkat("source", links, "symlink") == 0;
    }
    if (okay) {
        directory = openat(links, "directory", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        okay = directory >= 0 && put_file(directory, "leaf", leaf_bytes, 0444) && fsync(directory) == 0 &&
            fsync(links) == 0 && fsync(ctx->lower_fd) == 0;
    }
    if (directory >= 0) close(directory);
    if (links >= 0) close(links);
    return okay;
}

static void fd_path(char *output, size_t size, int fd)
{
    snprintf(output, size, "/proc/self/fd/%d", fd);
}

static bool readonly_lower(struct context *ctx)
{
    int target = openat(ctx->root_fd, "lower-ro", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (target < 0) return false;
    char source_path[64], target_path[64];
    fd_path(source_path, sizeof(source_path), ctx->lower_fd);
    fd_path(target_path, sizeof(target_path), target);
    struct stat lower, bound;
    unsigned long original_mount, bound_mount;
    if (fstat(ctx->lower_fd, &lower) || !mount_id(ctx->lower_fd, &original_mount)) { close(target); return false; }
    int bind_error = mount(source_path, target_path, NULL, MS_BIND, NULL) == 0 ? 0 : errno;
    close(target);
    int remount_error = 0;
    if (!bind_error) {
        /* Reopen through the pinned namespace-local parent to obtain the new
         * bind mount, not the descriptor of the covered mountpoint. */
        ctx->lower_readonly_fd = openat(ctx->root_fd, "lower-ro", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        if (ctx->lower_readonly_fd < 0 || fstat(ctx->lower_readonly_fd, &bound) ||
            !same(identity_of(lower), identity_of(bound)) || !mount_id(ctx->lower_readonly_fd, &bound_mount) ||
            bound_mount == original_mount) remount_error = ESTALE;
        else {
            fd_path(target_path, sizeof(target_path), ctx->lower_readonly_fd);
            remount_error = mount(NULL, target_path, NULL, MS_BIND | MS_REMOUNT | MS_RDONLY, NULL) == 0 ? 0 : errno;
        }
    }
    printf("{\"event\":\"lower-bind\",\"source\":"); string(source_path);
    printf(",\"target\":"); string(target_path);
    printf(",\"bind_flags\":%lu,\"remount_flags\":%lu,\"bind_errno\":%d,\"remount_errno\":%d,\"retained_lower_identity\":[%ju,%ju]}\n",
           (unsigned long)MS_BIND, (unsigned long)(MS_BIND | MS_REMOUNT | MS_RDONLY), bind_error, remount_error,
           (uintmax_t)lower.st_dev, (uintmax_t)lower.st_ino);
    if (bind_error || remount_error) { errno = bind_error ? bind_error : remount_error; return false; }
    struct statfs fs;
    if (fstatfs(ctx->lower_readonly_fd, &fs) || !(fs.f_flags & ST_RDONLY)) { errno = EROFS; return false; }
    return mount_record(ctx->lower_readonly_fd, "lower-readonly");
}

static bool mount_overlay(const struct context *ctx, int cycle)
{
    char options[512], target[64];
    snprintf(options, sizeof(options), "lowerdir=/proc/self/fd/%d,upperdir=/proc/self/fd/%d,workdir=/proc/self/fd/%d%s",
             ctx->lower_readonly_fd, ctx->upper_fd, ctx->work_fd, selected_profile->options);
    fd_path(target, sizeof(target), ctx->target_fd);
    struct stat lower, upper, work, point;
    if (fstat(ctx->lower_readonly_fd, &lower) || fstat(ctx->upper_fd, &upper) ||
        fstat(ctx->work_fd, &work) || fstat(ctx->target_fd, &point)) return false;
    int error = mount("overlay", target, "overlay", 0, options) == 0 ? 0 : errno;
    printf("{\"event\":\"mount-attempt\",\"cycle\":%d,\"target\":", cycle); string(target);
    printf(",\"profile\":"); string(selected_profile->name);
    printf(",\"source\":\"overlay\",\"type\":\"overlay\",\"flags\":0,\"attempts\":[{\"options\":"); string(options);
    printf(",\"errno\":%d}],\"lower_object\":[%ju,%ju],\"upper_object\":[%ju,%ju],\"work_object\":[%ju,%ju],\"target_object\":[%ju,%ju]}\n",
           error, (uintmax_t)lower.st_dev, (uintmax_t)lower.st_ino, (uintmax_t)upper.st_dev, (uintmax_t)upper.st_ino,
           (uintmax_t)work.st_dev, (uintmax_t)work.st_ino, (uintmax_t)point.st_dev, (uintmax_t)point.st_ino);
    if (error) { errno = error; return false; }
    int merged = openat(ctx->root_fd, "merged", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    char label[32]; snprintf(label, sizeof(label), "overlay-%d", cycle);
    bool okay = merged >= 0 && mount_record(merged, label);
    if (merged >= 0) close(merged);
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
    if (syscall(SYS_capset, &header, data) || prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) ||
        prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != 1 || !credentials(value)) return false;
    for (int i = 0; i < 4; ++i) if (value->uids[i] != ctx->uid || value->gids[i] != ctx->gid) return false;
    return value->groups == 0 && value->capabilities_zero == 1 && value->death_signal == SIGKILL &&
        value->no_new_privs == 1 && process_status(0, value, false);
}

static bool actor_descriptors(int message, int control)
{
    int m = fcntl(message, F_DUPFD_CLOEXEC, 10), c = fcntl(control, F_DUPFD_CLOEXEC, 10);
    if (m < 0 || c < 0 || dup2(m, 3) != 3 || dup2(c, 4) != 4 || syscall(SYS_close_range, 5u, ~0u, 0u)) return false;
    /* No inherited directory or writable fixture FD survives into the actor. */
    close(0); close(1); close(2);
    return chdir("/") == 0;
}

static bool overwrite(int fd, const char *bytes)
{
    size_t length = strlen(bytes), used = 0;
    while (used < length) {
        ssize_t count = pwrite(fd, bytes + used, length - used, (off_t)used);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { if (!count) errno = EIO; return false; }
        used += (size_t)count;
    }
    return ftruncate(fd, (off_t)length) == 0 && fsync(fd) == 0;
}

static int access_error(int root, const char *path)
{
    int fd = openat(root, path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd >= 0) { close(fd); return 0; }
    return errno;
}

static bool bytes_are(const struct entry *value, const char *bytes)
{
    return !value->error && S_ISREG(value->state.st_mode) && value->length == strlen(bytes) &&
        memcmp(value->data, bytes, value->length) == 0;
}

static void actor(const struct context *ctx, int message, int control, bool remount)
{
    struct actor_result result = {.magic = MAGIC, .inner_pid = (int)getpid()};
    if (!actor_descriptors(message, control) || !drop_actor(ctx, &result) ||
        !transfer(3, &result, sizeof(result), true, 2000)) _exit(1);
    char go;
    if (!transfer(4, &go, 1, false, 3000) || go != 'G' || getppid() != 1) _exit(1);
    int root = -1, merged = -1, directory = -1, before_fd = -1, after_fd = -1, write_fd = -1, orphan_fd = -1, child_dir = -1;
    struct stat pinned;
    root = open(ctx->root, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (root < 0 || fstat(root, &pinned) || !same(identity_of(pinned), ctx->pinned)) { errno = ESTALE; goto done; }
    result.raw_lower_error = access_error(root, "lower/links/source");
    result.readonly_lower_error = access_error(root, "lower-ro/links/source");
    if (result.raw_lower_error != EACCES || result.readonly_lower_error != EACCES) { errno = EACCES; goto done; }
    merged = openat(root, "merged", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    directory = merged < 0 ? -1 : openat(merged, "links", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (directory < 0) goto done;
    if (remount) {
        if (!observe_name(&result, directory, "source", "remounted", "source", false) ||
            !observe_name(&result, directory, "renamed", "remounted", "renamed", false) ||
            !observe_name(&result, directory, "alias", "remounted", "old-alias", true) ||
            !observe_name(&result, directory, "directory-renamed", "remounted", "directory", false) ||
            !observe_name(&result, directory, "directory-renamed/leaf", "remounted", "leaf", false) ||
            !observe_name(&result, directory, "directory-renamed/created", "remounted", "created", false) ||
            !observe_name(&result, directory, "directory", "remounted", "old-directory", true) ||
            !observe_name(&result, directory, "symlink-renamed", "remounted", "symlink", false) ||
            !observe_name(&result, directory, "symlink", "remounted", "old-symlink", true) ||
            !observe_name(&result, directory, "orphan", "remounted", "orphan", false)) goto done;
        result.remount = 1;
        goto done;
    }

    /* Retain a real readable descriptor before any writable open. Its later
     * bytes are independent evidence from the opaque handle and fstat data. */
    before_fd = openat(directory, "source", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (before_fd < 0 ||
        !observe_name(&result, directory, "source", "initial", "source", false) ||
        !observe_name(&result, directory, "alias", "initial", "alias", false) ||
        !observe_name(&result, directory, "directory", "initial", "directory", false) ||
        !observe_name(&result, directory, "directory/leaf", "initial", "leaf", false) ||
        !observe_name(&result, directory, "symlink", "initial", "symlink", false) ||
        !observe_name(&result, directory, "orphan", "initial", "orphan", false) ||
        !observe_fd(&result, before_fd, "initial", "held-before-copy")) goto done;
    const struct entry *source = &result.observations[0].entry, *alias = &result.observations[1].entry;
    if (!bytes_are(source, lower_bytes) || !bytes_are(alias, lower_bytes) ||
        !same(identity_of(source->state), identity_of(alias->state)) || source->state.st_nlink != 2 || alias->state.st_nlink != 2) {
        errno = EINVAL; goto done;
    }
    result.before = 1;
    if (!transfer(3, &result, sizeof(result), true, 2000) ||
        !transfer(4, &go, 1, false, 3000) || go != 'W' || getppid() != 1) goto done;

    write_fd = openat(directory, "source", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (write_fd < 0 || !overwrite(write_fd, changed_bytes)) goto done;
    if (close(write_fd)) { write_fd = -1; goto done; }
    write_fd = -1;
    result.write_done = 1;
    after_fd = openat(directory, "source", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (after_fd < 0 || !observe_name(&result, directory, "source", "copied", "source", false) ||
        !observe_name(&result, directory, "alias", "copied", "alias", false) ||
        !observe_fd(&result, before_fd, "copied", "held-before-copy") ||
        !observe_fd(&result, after_fd, "copied", "held-after-copy")) goto done;
    if (renameat(directory, "alias", directory, "renamed")) goto done;
    result.rename_done = 1;
    if (!observe_name(&result, directory, "source", "renamed", "source", false) ||
        !observe_name(&result, directory, "renamed", "renamed", "renamed", false) ||
        !observe_name(&result, directory, "alias", "renamed", "old-alias", true)) goto done;

    child_dir = openat(directory, "directory", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (child_dir < 0 || !put_file(child_dir, "created", created_bytes, 0600) || fsync(child_dir)) goto done;
    if (close(child_dir)) { child_dir = -1; goto done; }
    child_dir = -1;
    if (!observe_name(&result, directory, "directory", "directory-copied", "directory", false) ||
        !observe_name(&result, directory, "directory/created", "directory-copied", "created", false) ||
        renameat(directory, "directory", directory, "directory-renamed") ||
        !observe_name(&result, directory, "directory-renamed", "directory-renamed", "directory", false) ||
        !observe_name(&result, directory, "directory-renamed/leaf", "directory-renamed", "leaf", false) ||
        !observe_name(&result, directory, "directory-renamed/created", "directory-renamed", "created", false) ||
        !observe_name(&result, directory, "directory", "directory-renamed", "old-directory", true)) goto done;
    result.directory_done = 1;

    if (renameat(directory, "symlink", directory, "symlink-renamed") ||
        !observe_name(&result, directory, "symlink-renamed", "symlink-renamed", "symlink", false) ||
        !observe_name(&result, directory, "symlink", "symlink-renamed", "old-symlink", true)) goto done;
    result.symlink_done = 1;

    orphan_fd = openat(directory, "orphan", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (orphan_fd < 0 || !overwrite(orphan_fd, orphan_changed_bytes) ||
        !observe_name(&result, directory, "orphan", "orphan-copied", "orphan", false) ||
        !observe_fd(&result, orphan_fd, "orphan-copied", "held") || unlinkat(directory, "orphan", 0) ||
        !observe_name(&result, directory, "orphan", "orphan-unlinked", "name", true) ||
        !observe_fd(&result, orphan_fd, "orphan-unlinked", "held") ||
        !put_file(directory, "orphan", reused_bytes, 0600) ||
        !observe_name(&result, directory, "orphan", "name-reused", "name", false) ||
        !observe_fd(&result, orphan_fd, "name-reused", "held-old") || fsync(directory)) goto done;
    result.unlink_reuse_done = 1;
done:
    if (!(remount ? result.remount : result.unlink_reuse_done)) result.error = errno ? errno : EIO;
    const int descriptors[] = {child_dir, orphan_fd, write_fd, after_fd, before_fd, directory, merged, root};
    for (size_t i = 0; i < sizeof(descriptors) / sizeof(descriptors[0]); ++i)
        if (descriptors[i] >= 0 && close(descriptors[i]) && !result.error) result.error = errno;
    (void)transfer(3, &result, sizeof(result), true, 2000);
    _exit(result.error ? 1 : 0);
}

static bool run_actor(const struct context *ctx, bool remount)
{
    int messages[2], controls[2];
    if (pipe2(messages, O_CLOEXEC | O_NONBLOCK)) return false;
    if (pipe2(controls, O_CLOEXEC | O_NONBLOCK)) { close(messages[0]); close(messages[1]); return false; }
    pid_t child = fork();
    if (!child) actor(ctx, messages[1], controls[0], remount);
    close(messages[1]); close(controls[0]);
    if (child < 0) { close(messages[0]); close(controls[1]); return false; }
    int pidfd = lifetime(child), status = 0;
    struct actor_result ready = {0}, initial = {0}, result = {0}, observer = {0};
    bool okay = pidfd >= 0;
    int failure = okay ? 0 : (errno ? errno : EIO);
    int protocol_error = failure;
    if (okay && !transfer(messages[0], &ready, sizeof(ready), false, 4000)) {
        okay = false; failure = protocol_error = errno ? errno : EIO;
    }
    if (okay) {
        okay = ready.magic == MAGIC && ready.inner_pid == child && ready.groups == 0 &&
            ready.capabilities_zero == 1 && ready.no_new_privs == 1 && ready.death_signal == SIGKILL &&
            process_status(0, &observer, false) && ready.parent_host_pid == observer.host_pid &&
            process_status(ready.host_pid, &ready, true) && running(pidfd);
        for (int i = 0; i < 4; ++i)
            if (ready.uids[i] != ctx->uid || ready.gids[i] != ctx->gid) okay = false;
        if (!okay) failure = protocol_error = EPROTO;
    }
    bool observed_drop = okay, initial_handshake = false, upper_observed = false;
    unsigned printed = 0;
    char go = 'G';
    if (okay && !transfer(controls[1], &go, 1, true, 1000)) {
        okay = false; failure = protocol_error = errno ? errno : EIO;
    }
    if (okay && !remount) {
        if (!transfer(messages[0], &initial, sizeof(initial), false, 5000)) {
            okay = false; failure = protocol_error = errno ? errno : EIO;
        } else if (initial.magic != MAGIC || initial.count > OBSERVATIONS) {
            okay = false; failure = protocol_error = EPROTO;
        } else if (initial.error) {
            okay = false; failure = initial.error; result = initial;
        } else if (initial.before != 1 || initial.count != 7) {
            okay = false; failure = protocol_error = EPROTO;
        }
        initial_handshake = okay;
        if (okay) {
            print_observations(&initial, 0);
            printed = 7;
            upper_observed = snapshot_fd(ctx->upper_fd, "upper-after-handles");
            if (!upper_observed) {
                okay = false; failure = protocol_error = errno ? errno : EIO;
            }
            go = 'W';
            if (okay && !transfer(controls[1], &go, 1, true, 1000)) {
                okay = false; failure = protocol_error = errno ? errno : EIO;
            }
        }
    }
    if (okay && !transfer(messages[0], &result, sizeof(result), false, 9000)) {
        okay = false; failure = protocol_error = errno ? errno : EIO;
    }
    if (okay && (result.magic != MAGIC || result.count > OBSERVATIONS ||
        (!remount && memcmp(initial.observations, result.observations, sizeof(initial.observations[0]) * 7)))) {
        okay = false; failure = protocol_error = EPROTO;
    }
    if (okay && result.error) failure = result.error;
    close(messages[0]); close(controls[1]);
    bool exited = pidfd >= 0 && terminal(pidfd, 2000);
    if (!exited) {
        if (pidfd >= 0) (void)kill_lifetime(pidfd);
        else (void)kill(child, SIGKILL); /* exact unreaped direct child, cleanup only */
        exited = pidfd >= 0 && terminal(pidfd, 2000);
        okay = false;
        protocol_error = ETIMEDOUT;
        if (!failure) failure = protocol_error;
    }
    bool reaped = exited && waitpid(child, &status, WNOHANG) == child;
    if (!reaped && !protocol_error) protocol_error = errno ? errno : ECHILD;
    if (pidfd >= 0) close(pidfd);
    printf("{\"event\":\"actor\",\"cycle\":%d,\"inner_pid\":%d,\"host_pid\":%d,\"parent_host_pid\":%d,"
           "\"drop_observed_before_open\":%s,\"terminal_observed\":%s,\"reaped\":%s,\"uids\":[%u,%u,%u,%u],\"gids\":[%u,%u,%u,%u],"
           "\"groups\":%d,\"capabilities_zero\":%s,\"no_new_privs\":%d,\"death_signal\":%d,\"wait_status\":%d,\"errno\":%d,"
           "\"write_completed\":%s,\"rename_completed\":%s,\"directory_completed\":%s,\"symlink_completed\":%s,\"unlink_reuse_completed\":%s,"
           "\"initial_handshake_observed\":%s,\"upper_observed_before_write\":%s,\"raw_lower_errno\":%d,\"readonly_lower_errno\":%d,"
           "\"observation_count\":%u,\"protocol_errno\":%d,\"remount_observed\":%s}\n",
           remount ? 2 : 1, ready.inner_pid, ready.host_pid, ready.parent_host_pid,
           observed_drop ? "true" : "false", exited ? "true" : "false", reaped ? "true" : "false",
           ready.uids[0], ready.uids[1], ready.uids[2], ready.uids[3], ready.gids[0], ready.gids[1], ready.gids[2], ready.gids[3],
           ready.groups, ready.capabilities_zero ? "true" : "false", ready.no_new_privs, ready.death_signal, status, result.error,
           result.write_done ? "true" : "false", result.rename_done ? "true" : "false", result.directory_done ? "true" : "false",
           result.symlink_done ? "true" : "false", result.unlink_reuse_done ? "true" : "false",
           initial_handshake ? "true" : "false", upper_observed ? "true" : "false", result.raw_lower_error, result.readonly_lower_error,
           result.count, protocol_error, result.remount ? "true" : "false");
    print_observations(&result, printed);
    bool success = okay && reaped && WIFEXITED(status) && WEXITSTATUS(status) == 0 && !result.error &&
        (remount ? result.remount && result.count == 10 : result.before && result.write_done && result.rename_done &&
            result.directory_done && result.symlink_done && result.unlink_reuse_done && result.count == 28);
    if (!success) errno = failure ? failure : EIO;
    return success;
}

static bool unmount_name(const struct context *ctx, const char *name, int cycle)
{
    char target[96];
    snprintf(target, sizeof(target), "/proc/self/fd/%d/%s", ctx->root_fd, name);
    int error = umount2(target, UMOUNT_NOFOLLOW) == 0 ? 0 : errno;
    if (cycle) printf("{\"event\":\"unmount\",\"cycle\":%d,\"flags\":%d,\"errno\":%d}\n", cycle, UMOUNT_NOFOLLOW, error);
    else printf("{\"event\":\"lower-unmount\",\"flags\":%d,\"errno\":%d}\n", UMOUNT_NOFOLLOW, error);
    if (error) errno = error;
    return !error;
}

static int namespace_init(void *argument)
{
    const struct context *input = argument;
    struct context current = *input;
    struct context *ctx = &current;
    close(ctx->unused_message); close(ctx->unused_control); close(ctx->root_fd);
    ctx->root_fd = ctx->lower_fd = ctx->upper_fd = ctx->work_fd = ctx->target_fd = ctx->lower_readonly_fd = -1;
    struct notice value = {.magic = MAGIC, .stage = 1, .inner_pid = (int)getpid()};
    if (prctl(PR_SET_PDEATHSIG, SIGKILL) || !identify("/proc/self/ns/mnt", &value.mountns) ||
        !identify("/proc/self/ns/pid", &value.pidns) || !identify("/proc/self/ns/user", &value.userns) ||
        !transfer(ctx->message, &value, sizeof(value), true, 1000)) _exit(1);
    char go;
    if (!transfer(ctx->control, &go, 1, false, 3000) || go != 'G') _exit(1);
    value.stage = 2;
    if (mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL) || !pinned_root(ctx)) goto failed;
    value.stage = 3;
    if (!prepare(ctx)) goto failed;
    if (!mount_record(ctx->lower_fd, "lower") || !mount_record(ctx->upper_fd, "upper") ||
        !mount_record(ctx->work_fd, "work") || !mount_record(ctx->target_fd, "merged")) goto failed;
    value.stage = 4;
    if (!snapshot_fd(ctx->lower_fd, "lower-before") || !snapshot_fd(ctx->upper_fd, "upper-before") ||
        !readonly_lower(ctx)) goto failed;
    value.stage = 5;
    if (!mount_overlay(ctx, 1)) goto failed;
    value.stage = 6;
    if (!run_actor(ctx, false)) goto failed;
    value.stage = 7;
    if (!unmount_name(ctx, "merged", 1) || !snapshot_fd(ctx->lower_fd, "lower-after-write") ||
        !snapshot_fd(ctx->upper_fd, "upper-after-write")) goto failed;
    value.stage = 8;
    if (!mount_overlay(ctx, 2)) goto failed;
    value.stage = 9;
    if (!run_actor(ctx, true)) goto failed;
    value.stage = 10;
    if (!unmount_name(ctx, "merged", 2) || !snapshot_fd(ctx->lower_fd, "lower-after-remount") ||
        !snapshot_fd(ctx->upper_fd, "upper-after-remount")) goto failed;
    /* Every descriptor referring to the read-only bind is closed before its
     * normal unmount. The original lower object remains separately retained. */
    if (close(ctx->lower_readonly_fd)) { ctx->lower_readonly_fd = -1; goto failed; }
    ctx->lower_readonly_fd = -1;
    if (!unmount_name(ctx, "lower-ro", 0)) goto failed;
    value.stage = 11;
    value.error = 0;
    goto send;
failed:
    value.error = errno ? errno : EIO;
send:
    (void)transfer(ctx->message, &value, sizeof(value), true, 2000);
    /* The parent observes and terminates this exact pidfd. PID namespace
     * teardown also terminates a failed actor; unverified cleanup never retries. */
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
            strcmp(item->d_name, "work") && strcmp(item->d_name, "merged") && strcmp(item->d_name, "lower-ro")) { okay = false; errno = EINVAL; break; }
        int pin = openat(fd, item->d_name, O_PATH | O_NOFOLLOW | O_CLOEXEC);
        struct stat before, now;
        if (pin < 0 || fstat(pin, &before) || !mount_id(pin, &number) || number != wanted_mount) {
            if (pin >= 0) close(pin);
            okay = false; errno = EXDEV; break;
        }
        /* A symlink is a pinned leaf and is never followed. Kernel whiteouts
         * are the only device nodes permitted in this test-owned cleanup. */
        if (!(S_ISDIR(before.st_mode) || S_ISREG(before.st_mode) || S_ISLNK(before.st_mode) ||
              (S_ISCHR(before.st_mode) && before.st_rdev == 0))) {
            close(pin); okay = false; errno = EINVAL; break;
        }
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

static bool numeric_id(const char *text, unsigned long *output)
{
    if (!text || *text < '1' || *text > '9') return false;
    for (const char *at = text; *at; ++at) if (*at < '0' || *at > '9') return false;
    char *end;
    errno = 0;
    unsigned long value = strtoul(text, &end, 10);
    if (errno || *end || value >= UINT_MAX) return false;
    *output = value;
    return true;
}

static bool fixed_fixture_path(const char *path)
{
    const char *fixture = strrchr(path, '/');
    if (!fixture || strcmp(fixture, "/fixture")) return false;
    const char *parent = fixture;
    while (parent != path && parent[-1] != '/') --parent;
    const char prefix[] = "managed-volume-backend-";
    if ((size_t)(fixture - parent) <= sizeof(prefix) - 1 || strncmp(parent, prefix, sizeof(prefix) - 1)) return false;
    const char *at = parent + sizeof(prefix) - 1;
    if (*at < '1' || *at > '9') return false;
    while (*at >= '0' && *at <= '9') ++at;
    if (*at++ != '-' || *at < '1' || *at > '9') return false;
    while (*at >= '0' && *at <= '9') ++at;
    return at == fixture;
}

static bool identity_maps(void)
{
    const char *paths[] = {"/proc/self/uid_map", "/proc/self/gid_map"};
    for (size_t i = 0; i < sizeof(paths) / sizeof(paths[0]); ++i) {
        char bytes[256], trailing;
        unsigned long long inside, outside, length;
        if (read_text(paths[i], bytes, sizeof(bytes)) < 0 ||
            sscanf(bytes, "%llu %llu %llu %c", &inside, &outside, &length, &trailing) != 3 ||
            inside || outside || length != UINT64_C(4294967295)) return false;
    }
    return true;
}

static bool unsupported_setup(int stage, int error)
{
    if (stage < 2 || stage > 8 || stage == 6 || stage == 7) return false;
    return error == ENOSYS || error == EOPNOTSUPP || error == ENODEV || error == EINVAL ||
        error == EPERM || error == EACCES;
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    uid_t real_uid, effective_uid, saved_uid;
    gid_t real_gid, effective_gid, saved_gid;
    if (!select_profile(argc, argv) || getresuid(&real_uid, &effective_uid, &saved_uid) ||
        getresgid(&real_gid, &effective_gid, &saved_gid) || real_uid || effective_uid || saved_uid ||
        real_gid || effective_gid || saved_gid || !identity_maps()) {
        puts("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"privilege-or-arguments\",\"child_started\":false,\"cleanup_observed\":true}");
        return 2;
    }
    umask(077);
    /* No process in this fixed fixture may create a core file outside its
     * recorded object tree if an unexpected native fault occurs. */
    const struct rlimit no_core = {0, 0};
    if (setrlimit(RLIMIT_CORE, &no_core) || prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)) {
        puts("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"observation-capability\",\"child_started\":false,\"cleanup_observed\":true}");
        return 2;
    }
    signal(SIGPIPE, SIG_IGN);
    signal(SIGCHLD, SIG_DFL);
    struct context ctx = {0};
    char canonical[PATH_MAX];
    unsigned long uid = 0, gid = 0;
    bool valid = numeric_id(argv[2], &uid) && numeric_id(argv[3], &gid) &&
        plain_path(argv[1]) && fixed_fixture_path(argv[1]) &&
        realpath(argv[1], canonical) && !strcmp(canonical, argv[1]);
    if (!valid) { puts("{\"event\":\"supervisor\",\"status\":\"blocked\",\"stage\":\"root-guard\",\"child_started\":false,\"cleanup_observed\":false}"); return 2; }
    strcpy(ctx.root, canonical);
    if (!child_path(ctx.merged, sizeof(ctx.merged), canonical, "merged")) return 1;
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
        transfer(messages[0], &result, sizeof(result), false, 50000) && result.magic == MAGIC && result.stage == 11 && !result.error;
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
    okay = okay && cleanup;
    bool blocked = !okay && cleanup && unsupported_setup(result.stage, result.error);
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
