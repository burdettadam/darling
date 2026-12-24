// Run a real, restricted app container through liblxc rather than qualifying
// mere configuration parsing. The harness is explicit, non-production.
#define _GNU_SOURCE
#include <lxc/lxccontainer.h>
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int launch_container(char **argv, unsigned long base)
{
    char uidmap[64], gidmap[64];
    snprintf(uidmap, sizeof(uidmap), "u 0 %lu 65536", base);
    snprintf(gidmap, sizeof(gidmap), "g 0 %lu 65536", base);
    struct lxc_container *container = lxc_container_new("darling-native-probe", argv[1]);
    if (!container) return 1;
    char *rootfs = NULL;
    int result = 1;
    if (asprintf(&rootfs, "dir:%s", argv[2]) < 0) goto done;
    // Deliberately do not disable AppArmor, seccomp or other host policies.
    container->clear_config(container);
    char mount[256];
    int n = snprintf(mount, sizeof(mount), "%s state none bind,nosuid,nodev,noexec 0 0", argv[4]);
    if (n <= 0 || (size_t)n >= sizeof(mount)) goto done;
    const struct { const char *key, *value; } config[] = {
        {"lxc.rootfs.path", rootfs},
        {"lxc.idmap", uidmap},
        {"lxc.idmap", gidmap},
        {"lxc.net.0.type", "empty"},
        {"lxc.mount.auto", "proc:mixed"},
        {"lxc.mount.entry", mount},
        {"lxc.uts.name", "darling-native-probe"},
        {"lxc.tty.max", "0"},
        {"lxc.pty.max", "0"},
        {"lxc.log.level", "WARN"},
        {"lxc.log.file", "/dev/stderr"}
    };
    for (size_t i = 0; i < sizeof(config)/sizeof(config[0]); ++i) {
        if (!container->set_config_item(container, config[i].key, config[i].value)) {
            fprintf(stderr, "FAIL: liblxc rejected %s\n", config[i].key);
            goto done;
        }
    }
    if (!container->want_daemonize(container, false)) goto done;
    char *const command[] = {"/probe", argv[3], argv[5], NULL};
    if (!container->start(container, 0, command)) {
        fprintf(stderr, "FAIL: liblxc app container start\n");
        goto done;
    }
    result = 0;
done:
    free(rootfs);
    lxc_container_put(container);
    return result;
}

// This is the same kind of handoff needed by the Darling startup supervisor:
// receive peer credentials from the kernel and retain the peer process itself
// rather than reopening a numeric PID after a credential transition.
struct peer_identity {
    struct ucred credentials;
    int pidfd;
    struct stat lifetime;
};

static bool readable(int fd, int milliseconds)
{
    struct pollfd event = { .fd = fd, .events = POLLIN };
    int ret;
    do { ret = poll(&event, 1, milliseconds); } while (ret < 0 && errno == EINTR);
    return ret == 1 && (event.revents & POLLIN);
}

static bool still_alive(int pidfd)
{
    struct pollfd event = { .fd = pidfd, .events = POLLIN };
    return poll(&event, 1, 0) == 0;
}

static int capture_peer(int listener, uid_t uid, gid_t gid, char phase, struct peer_identity *peer)
{
    if (!readable(listener, 20000)) {
        fprintf(stderr, "FAIL: timed out waiting for mapped peer phase %c\n", phase);
        return -1;
    }
    int conn = accept4(listener, NULL, NULL, SOCK_CLOEXEC);
    if (conn < 0) return -1;
    socklen_t size = sizeof(peer->credentials);
    if (getsockopt(conn, SOL_SOCKET, SO_PEERCRED, &peer->credentials, &size) != 0 ||
        size != sizeof(peer->credentials) || peer->credentials.pid <= 0 ||
        peer->credentials.uid != uid || peer->credentials.gid != gid) {
        fprintf(stderr, "FAIL: kernel peer identity does not match mapped phase %c\n", phase);
        goto fail;
    }
    size = sizeof(peer->pidfd);
    if (getsockopt(conn, SOL_SOCKET, SO_PEERPIDFD, &peer->pidfd, &size) != 0 ||
        size != sizeof(peer->pidfd) || peer->pidfd < 0 ||
        fstat(peer->pidfd, &peer->lifetime) != 0 || !still_alive(peer->pidfd)) {
        fprintf(stderr, "FAIL: cannot retain live kernel peer pidfd for phase %c: %s\n", phase, strerror(errno));
        goto fail;
    }
    char request;
    if (!readable(conn, 5000) || recv(conn, &request, 1, 0) != 1 || request != phase) {
        fprintf(stderr, "FAIL: invalid mapped peer handoff phase %c\n", phase);
        goto fail;
    }
    return conn;
fail:
    close(conn);
    return -1;
}

int main(int argc, char **argv)
{
    if (argc != 6 || (strcmp(argv[5], "seed") && strcmp(argv[5], "resume")) || strpbrk(argv[4], " \t\n")) return 1;
    char *end = NULL;
    unsigned long base = strtoul(argv[3], &end, 10);
    if (!end || *end || base < 65536 || base > 2000000000UL) return 1;
    struct sockaddr_un address = { .sun_family = AF_UNIX };
    int length = snprintf(address.sun_path, sizeof(address.sun_path), "%s/control.sock", argv[2]);
    if (length <= 0 || (size_t)length >= sizeof(address.sun_path)) return 1;
    int listener = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (listener < 0) return 1;
    if (bind(listener, (struct sockaddr*)&address, sizeof(address)) != 0 ||
        chown(address.sun_path, (uid_t)base, (gid_t)(base+20)) != 0 ||
        chmod(address.sun_path, 0660) != 0 || listen(listener, 2) != 0) {
        perror("FAIL: mapped control listener");
        close(listener);
        return 1;
    }
    pid_t child = fork();
    if (child < 0) {
        close(listener);
        return 1;
    }
    if (!child) {
        close(listener);
        _exit(launch_container(argv, base));
    }
    // The same task must authenticate after each ID transition and after exec.
    const struct { char phase; unsigned uid, gid; } steps[] = {
        {'R', 0, 0}, {'U', 501, 20}, {'S', 0, 0}, {'E', 501, 20}
    };
    struct peer_identity root = { .pidfd = -1 };
    bool admitted = true;
    for (size_t i = 0; i < sizeof(steps)/sizeof(steps[0]); ++i) {
        struct peer_identity current = { .pidfd = -1 };
        int conn = capture_peer(listener, base + steps[i].uid, base + steps[i].gid, steps[i].phase, &current);
        if (i == 0) root = current;
        admitted = conn >= 0 && root.credentials.pid == current.credentials.pid &&
            root.lifetime.st_dev == current.lifetime.st_dev && root.lifetime.st_ino == current.lifetime.st_ino &&
            still_alive(root.pidfd) && still_alive(current.pidfd) && send(conn, "A", 1, MSG_NOSIGNAL) == 1;
        if (conn >= 0) close(conn);
        if (i && current.pidfd >= 0) close(current.pidfd);
        if (!admitted) break;
    }
    close(listener);
    int status = 0; pid_t exited;
    do { exited = waitpid(child, &status, 0); } while (exited < 0 && errno == EINTR);
    const bool retired = admitted && readable(root.pidfd, 5000);
    if (root.pidfd >= 0) close(root.pidfd);
    if (!retired || exited != child || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        fprintf(stderr, "FAIL: mapped peer handoff, stable identity or exit did not qualify\n");
        return 1;
    }
    puts("PASS: liblxc mapped root and ordinary peers share exact retained process lifetime through exit");
    return 0;
}
