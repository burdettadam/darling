/* Native mechanism control only. Packet credentials are explicitly synthetic;
 * the Linux process never changes any native UID, GID or installed group. */
#define _GNU_SOURCE 1
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "protocol.h"

static char *path, *nonce, *mode;
static unsigned uid, gid;
static int synthetic_changed;

static void put(unsigned char *p, unsigned field, unsigned value)
{
    p += field * 4;
    p[0] = value >> 24; p[1] = value >> 16; p[2] = value >> 8; p[3] = value;
}

static int connect_endpoint(void)
{
    struct sockaddr_un address = { .sun_family = AF_UNIX };
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (strlen(path) >= sizeof(address.sun_path)) _exit(91);
    strcpy(address.sun_path, path);
    if (fd < 0 || connect(fd, (void *)&address, sizeof(address))) _exit(92);
    return fd;
}

static void send_packet(int fd, unsigned kind, unsigned detail, int changed)
{
    unsigned char data[CB_SIZE] = {0};
    unsigned pid = (unsigned)getpid(), tid = (unsigned)syscall(SYS_gettid);
    size_t done = 0;
    if (kind == CB_MAIN && !strcmp(mode, "bad-tid")) ++tid;
    if (kind == CB_CHANGED && !strcmp(mode, "changed-pid-worker")) pid = tid;
    if (kind == CB_CHILD && !strcmp(mode, "wrong-child-pid")) ++pid;
    if (kind == CB_WORKER && !strcmp(mode, "worker-is-main")) tid = pid;
    put(data, CB_F_MAGIC, CB_MAGIC); put(data, CB_F_VERSION, CB_VERSION);
    put(data, CB_F_KIND, kind); put(data, CB_F_PID, pid); put(data, CB_F_TID, tid);
    put(data, CB_F_RUID, uid); put(data, CB_F_EUID, changed ? uid : 0);
    put(data, CB_F_RGID, gid); put(data, CB_F_EGID, changed ? gid : 0);
    put(data, CB_F_COUNT, changed ? 1 : 2); put(data, CB_F_DETAIL, detail);
    put(data, CB_F_GROUPS, changed ? gid : 0);
    if (!changed) put(data, CB_F_GROUPS + 1, gid);
    if (kind == CB_ERROR) put(data, CB_F_ERROR, EINVAL);
    memcpy(data + CB_WORDS * 4, nonce, CB_NONCE);
    if (kind == CB_MAIN && !strcmp(mode, "bad-nonce")) data[CB_WORDS * 4] ^= 1;
    if (kind == CB_MAIN && !strcmp(mode, "bad-version")) put(data, CB_F_VERSION, 99);
    while (done != sizeof(data)) {
        ssize_t n = write(fd, data + done, sizeof(data) - done);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) _exit(93);
        done += (size_t)n;
    }
}

static void expect_command(int fd, char value)
{
    char actual;
    ssize_t n;
    do { n = read(fd, &actual, 1); } while (n < 0 && errno == EINTR);
    if (n != 1 || actual != value) _exit(94);
}

static void *worker(void *unused)
{
    int fd = connect_endpoint();
    (void)unused;
    send_packet(fd, CB_WORKER, 0, 0);
    expect_command(fd, 'M');
    if (!strcmp(mode, "change-blocks")) for (;;) pause();
    if (!strcmp(mode, "change-fails")) {
        send_packet(fd, CB_ERROR, CB_E_MUTATION, 0);
        for (;;) pause();
    }
    synthetic_changed = 1;
    send_packet(fd, CB_CHANGED, 0, 1);
    close(fd);
    return NULL;
}

int main(int argc, char **argv)
{
    pthread_t changer;
    int main_fd, child_fd, status;
    pid_t child, waited;
    if (argc != 6) return 90;
    path = argv[1]; nonce = argv[2]; uid = (unsigned)strtoul(argv[3], NULL, 10);
    gid = (unsigned)strtoul(argv[4], NULL, 10); mode = argv[5];
    signal(SIGPIPE, SIG_IGN);
    if (!strcmp(mode, "early-exit")) return 17;
    main_fd = connect_endpoint();
    if (!strcmp(mode, "entry-error")) {
        send_packet(main_fd, CB_ERROR, CB_E_ENTRY, 0);
        return 1;
    }
    send_packet(main_fd, CB_MAIN, 0106755, 0);
    if (!strncmp(mode, "bad-", 4) || !strcmp(mode, "linger")) for (;;) pause();
    child_fd = connect_endpoint();
    send_packet(child_fd, CB_CHILD_CHANNEL, 0, 0);
    if (pthread_create(&changer, NULL, worker, NULL)) return 95;
    expect_command(main_fd, 'F');
    if (!strcmp(mode, "no-fork")) for (;;) pause();
    child = fork();
    if (child == 0) {
        close(main_fd);
        if (!strcmp(mode, "signal-child")) {
            raise(SIGTERM);
            _exit(96);
        }
        send_packet(child_fd, CB_CHILD, 0,
                    !strcmp(mode, "wrong-snapshot") ? 1 : synthetic_changed);
        close(child_fd);
        _exit(0);
    }
    close(child_fd);
    if (child < 0) return 97;
    do { waited = waitpid(child, &status, 0); } while (waited < 0 && errno == EINTR);
    if (waited != child || !WIFEXITED(status) || WEXITSTATUS(status)) {
        send_packet(main_fd, CB_ERROR, CB_E_WAIT, 0);
        return 1;
    }
    if (pthread_join(changer, NULL)) return 98;
    send_packet(main_fd, CB_PARENT, (unsigned)child,
                !strcmp(mode, "parent-drift") ? 0 : synthetic_changed);
    close(main_fd);
    return 0;
}
