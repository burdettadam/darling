/* Synthetic credential model for exercising the fixture; no host ID changes. */
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

static uid_t euid, suid;
static gid_t egid, sgid;
static pthread_t main_thread;
static pid_t original_pid;
static const char *fault;

static bool broken(const char *name)
{
    return fault && !strcmp(fault, name);
}

static unsigned read_id(const char *name)
{
    const char *value = getenv(name);
    return value ? (unsigned)strtoul(value, NULL, 10) : 0;
}

__attribute__((constructor)) static void initialize(void)
{
    euid = read_id("CONTROL_EUID");
    egid = read_id("CONTROL_EGID");
    suid = read_id("CONTROL_SUID");
    sgid = read_id("CONTROL_SGID");
    main_thread = pthread_self();
    original_pid = getpid();
    fault = getenv("CREDENTIAL_CONTROL_FAULT");
}

uid_t control_getuid(void) { return 101; }
gid_t control_getgid(void) { return 202; }
uid_t control_geteuid(void)
{
    if (broken("thread-cache") && !pthread_equal(pthread_self(), main_thread))
        return 0;
    if (broken("fork-state") && getpid() != original_pid)
        return 101;
    return euid;
}
gid_t control_getegid(void) { return egid; }
int control_issetugid(void) { return 1; }

int control_seteuid(uid_t value)
{
    if (euid == 0 || value == 101 || value == suid || broken("allow-third")) {
        euid = value;
        return 0;
    }
    if (broken("failed-setter-mutates"))
        euid = value;
    errno = EPERM;
    return -1;
}

int control_setegid(gid_t value)
{
    if (euid == 0 || value == 202 || value == sgid) {
        egid = value;
        return 0;
    }
    errno = EPERM;
    return -1;
}

static void export_id(const char *name, unsigned value)
{
    char number[32];
    snprintf(number, sizeof(number), "%u", value);
    if (setenv(name, number, 1) != 0)
        _exit(125);
}

int control_execv(const char *path, char *const arguments[])
{
    const char *base = strrchr(path, '/');
    int result;
    base = base ? base + 1 : path;
    if (!*path || !strcmp(base, "invalid")) {
        result = execv(path, arguments);
        if (broken("failed-exec-saved")) {
            suid = euid;
            sgid = egid;
        }
        return result;
    }
    if (!strcmp(base, "privileged")) {
        euid = 0;
        egid = 0;
    }
    if (!broken("exec-keeps-saved")) {
        suid = euid;
        sgid = egid;
    }
    export_id("CONTROL_EUID", euid);
    export_id("CONTROL_EGID", egid);
    export_id("CONTROL_SUID", suid);
    export_id("CONTROL_SGID", sgid);
    return execv(path, arguments);
}
