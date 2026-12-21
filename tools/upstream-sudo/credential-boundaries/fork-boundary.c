#define _DARWIN_C_SOURCE 1
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "protocol.h"
#include "installed-groups.h"

static const char *endpoint;
static unsigned char nonce[CB_NONCE];
static uid_t ordinary_uid;
static gid_t ordinary_gid;
static int worker_result;

static void word(unsigned char *record, unsigned field, uint32_t value)
{
    unsigned i = field * 4;
    record[i] = (unsigned char)(value >> 24);
    record[i + 1] = (unsigned char)(value >> 16);
    record[i + 2] = (unsigned char)(value >> 8);
    record[i + 3] = (unsigned char)value;
}

static int observe(struct cb_observation *value, uint32_t tid)
{
    value->ruid = getuid();
    value->euid = geteuid();
    value->rgid = getgid();
    value->egid = getegid();
    value->count = darling_installed_groups(CB_GROUPS, value->groups);
    value->pid = getpid();
    value->tid = tid ? tid : value->pid;
    return value->count < 0 ? -1 : 0;
}

static void record(unsigned char *out, enum cb_kind kind, int error,
    unsigned detail, const struct cb_observation *value)
{
    unsigned i;
    word(out, CB_F_MAGIC, CB_MAGIC);
    word(out, CB_F_VERSION, CB_VERSION);
    word(out, CB_F_KIND, kind);
    word(out, CB_F_ERROR, (uint32_t)error);
    word(out, CB_F_PID, value->pid);
    word(out, CB_F_TID, value->tid);
    word(out, CB_F_RUID, value->ruid);
    word(out, CB_F_EUID, value->euid);
    word(out, CB_F_RGID, value->rgid);
    word(out, CB_F_EGID, value->egid);
    word(out, CB_F_COUNT, (uint32_t)value->count);
    word(out, CB_F_DETAIL, detail);
    for (i = 0; i < CB_GROUPS; ++i)
        word(out, CB_F_GROUPS + i,
            value->count >= 0 && i < (unsigned)value->count ? value->groups[i] : 0);
    for (i = 0; i < CB_NONCE; ++i)
        out[CB_WORDS * 4 + i] = nonce[i];
}

static int send_record(int fd, const unsigned char *data)
{
    size_t done = 0;
    while (done != CB_SIZE) {
        ssize_t n = write(fd, data + done, CB_SIZE - done);
        if (n < 0 && errno == EINTR)
            continue;
        if (n <= 0)
            return -1;
        done += (size_t)n;
    }
    return 0;
}

static int command(int fd, char expected)
{
    char c;
    ssize_t n;
    do { n = read(fd, &c, 1); } while (n < 0 && errno == EINTR);
    return n == 1 && c == expected ? 0 : -1;
}

static int connect_controller(void)
{
    struct sockaddr_un address;
    int fd;
    size_t length = strlen(endpoint);
    if (length >= sizeof(address.sun_path)) {
        errno = ENAMETOOLONG;
        return -1;
    }
    memset(&address, 0, sizeof(address));
    address.sun_family = AF_UNIX;
    memcpy(address.sun_path, endpoint, length + 1);
    fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0)
        return -1;
    if (connect(fd, (struct sockaddr *)&address, sizeof(address)) < 0) {
        int error = errno;
        close(fd);
        errno = error;
        return -1;
    }
    return fd;
}

static int expected(const struct cb_observation *value, int changed)
{
    unsigned i, zero = 0, ordinary = 0;
    if (value->ruid != ordinary_uid || value->rgid != ordinary_gid ||
        value->euid != (changed ? ordinary_uid : 0) ||
        value->egid != (changed ? ordinary_gid : 0) ||
        value->count != (changed ? 1 : 2))
        return 0;
    for (i = 0; i < (unsigned)value->count; ++i) {
        zero += value->groups[i] == 0;
        ordinary += value->groups[i] == ordinary_gid;
    }
    return ordinary == 1 && zero == (changed ? 0u : 1u);
}

static int fail_record(int fd, unsigned stage, int error)
{
    struct cb_observation value;
    unsigned char data[CB_SIZE];
    (void)observe(&value, 0);
    /* An assertion can reject entry without a syscall setting errno. */
    error = error ? error : EINVAL;
    record(data, CB_ERROR, error, stage, &value);
    (void)send_record(fd, data);
    fprintf(stderr, "FAIL: fork-boundary fixture stage %u, errno %d\n", stage, error);
    return 1;
}

static void *change_parent(void *unused)
{
    struct cb_observation value;
    unsigned char data[CB_SIZE];
    uint64_t tid = 0;
    int fd = connect_controller();
    (void)unused;
    if (fd < 0 || pthread_threadid_np((pthread_t)0, &tid) || tid > UINT32_MAX ||
        observe(&value, (uint32_t)tid) < 0 || !expected(&value, 0)) {
        worker_result = 1;
        if (fd >= 0) {
            (void)fail_record(fd, CB_E_THREAD, errno);
            close(fd);
        }
        return NULL;
    }
    record(data, CB_WORKER, 0, 0, &value);
    if (send_record(fd, data) < 0 || command(fd, 'M') < 0) {
        worker_result = 1;
        close(fd);
        return NULL;
    }
    /* Keep guest effective root until the group operations have completed. */
    if (setgroups(1, &ordinary_gid) < 0 || setegid(ordinary_gid) < 0 ||
        seteuid(ordinary_uid) < 0 || observe(&value, (uint32_t)tid) < 0 ||
        !expected(&value, 1)) {
        worker_result = fail_record(fd, CB_E_MUTATION, errno);
        close(fd);
        return NULL;
    }
    record(data, CB_CHANGED, 0, 0, &value);
    worker_result = send_record(fd, data) < 0;
    close(fd);
    return NULL;
}

static int parse_id(const char *text, unsigned long *value)
{
    char *end;
    errno = 0;
    *value = strtoul(text, &end, 10);
    return errno || !*text || *end || *value == 0 || *value > UINT32_MAX;
}

int main(int argc, char **argv)
{
    unsigned long uid, gid;
    uint64_t tid = 0;
    struct stat metadata;
    struct cb_observation value;
    unsigned char data[CB_SIZE];
    gid_t initial_groups[2];
    pthread_t worker;
    int main_fd = -1, child_fd = -1, image_fd = -1, status = 0, result = 1;
    pid_t child, waited;
    size_t i;
    if (argc != 5 || parse_id(argv[3], &uid) || parse_id(argv[4], &gid) ||
        strlen(argv[2]) != CB_NONCE) {
        fprintf(stderr, "FAIL: fork-boundary requires SOCKET NONCE UID GID\n");
        return 2;
    }
    for (i = 0; i < CB_NONCE; ++i) {
        if (!((argv[2][i] >= '0' && argv[2][i] <= '9') ||
              (argv[2][i] >= 'a' && argv[2][i] <= 'f')))
            return 2;
        nonce[i] = (unsigned char)argv[2][i];
    }
    endpoint = argv[1];
    ordinary_uid = (uid_t)uid;
    ordinary_gid = (gid_t)gid;
    signal(SIGPIPE, SIG_IGN);
    main_fd = connect_controller();
    if (main_fd < 0) {
        perror("FAIL: fork-boundary controller connection");
        return 1;
    }
    /* Distinguish a failed guest identity assertion from a failed API.
     * pthread_threadid_np returns its error directly, not through errno. */
    int entry_error = 0;
    const char *entry_check = NULL;
    if (pthread_main_np() != 1) {
        entry_check = "main thread";
        entry_error = EINVAL;
    } else if ((entry_error = pthread_threadid_np((pthread_t)0, &tid)) != 0) {
        entry_check = "thread-id observation";
    } else if (tid > UINT32_MAX || tid != (uint64_t)getpid()) {
        entry_check = "main thread identity";
        entry_error = EINVAL;
    } else if (observe(&value, (uint32_t)tid) < 0) {
        entry_check = "credential snapshot";
        entry_error = errno ? errno : EINVAL;
    } else if (value.ruid != ordinary_uid || value.euid != 0 ||
               value.rgid != ordinary_gid || value.egid != 0) {
        entry_check = "guest entry identity";
        entry_error = EINVAL;
    } else if ((image_fd = open(argv[0], O_RDONLY | O_NOFOLLOW)) < 0 ||
               fstat(image_fd, &metadata) < 0) {
        entry_check = "fixture metadata observation";
        entry_error = errno ? errno : EINVAL;
    } else if (!S_ISREG(metadata.st_mode) || metadata.st_uid != 0 ||
               metadata.st_gid != 0 || (metadata.st_mode & 07777) != 06755) {
        entry_check = "fixture metadata assertion";
        entry_error = EINVAL;
    }
    if (entry_check) {
        fprintf(stderr, "FAIL: fork-boundary entry check: %s\n", entry_check);
        result = fail_record(main_fd, CB_E_ENTRY, entry_error);
        goto done;
    }
    close(image_fd);
    image_fd = -1;
    initial_groups[0] = 0;
    initial_groups[1] = ordinary_gid;
    if (setgroups(2, initial_groups) < 0 || observe(&value, (uint32_t)tid) < 0 ||
        !expected(&value, 0)) {
        result = fail_record(main_fd, CB_E_GROUP_SETUP, errno);
        goto done;
    }
    record(data, CB_MAIN, 0, S_IFREG | 06755, &value);
    if (send_record(main_fd, data) < 0)
        goto done;
    child_fd = connect_controller();
    record(data, CB_CHILD_CHANNEL, 0, 0, &value);
    if (child_fd < 0 || send_record(child_fd, data) < 0)
        goto done;
    result = pthread_create(&worker, NULL, change_parent, NULL);
    if (result != 0) {
        result = fail_record(main_fd, CB_E_THREAD, result);
        goto done;
    }
    if (command(main_fd, 'F') < 0) {
        /* Controller owns bounded termination if a worker is still waiting. */
        _exit(1);
    }
    child = fork();
    if (child == 0) {
        /* Only documented async-safe APIs and local arithmetic from here to
         * _exit: ID getters, strict getgroups, getpid, write and close. No
         * pthread, stdio, allocation, sorting library or framework calls. */
        (void)observe(&value, 0);
        close(main_fd);
        record(data, CB_CHILD, value.count < 0 ? errno : 0, 0, &value);
        result = !expected(&value, 0);
        if (send_record(child_fd, data) < 0)
            result = 1;
        close(child_fd);
        _exit(result);
    }
    close(child_fd);
    child_fd = -1;
    if (child < 0) {
        result = fail_record(main_fd, CB_E_FORK, errno);
        goto done;
    }
    do { waited = waitpid(child, &status, 0); } while (waited < 0 && errno == EINTR);
    if (waited != child || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        result = fail_record(main_fd, CB_E_WAIT, errno);
        goto done;
    }
    result = pthread_join(worker, NULL);
    if (result || worker_result || observe(&value, (uint32_t)tid) < 0 ||
        !expected(&value, 1)) {
        result = fail_record(main_fd, CB_E_FINAL, result ? result : errno);
        goto done;
    }
    record(data, CB_PARENT, 0, (unsigned)child, &value);
    result = send_record(main_fd, data) < 0;
done:
    if (image_fd >= 0) close(image_fd);
    if (child_fd >= 0) close(child_fd);
    if (main_fd >= 0) close(main_fd);
    return result;
}
