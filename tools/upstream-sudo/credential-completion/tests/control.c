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
long control_sysconf(int name)
{
    if (name == _SC_ARG_MAX && broken("arg-limit-unavailable")) {
        errno = EINVAL;
        return -1;
    }
    if (name == _SC_ARG_MAX && broken("arg-limit-unbounded"))
        return 16 * 1024 * 1024;
    return sysconf(name);
}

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
    uid_t next_euid = euid, next_suid = suid;
    gid_t next_egid = egid, next_sgid = sgid;
    int result, error;
    base = base ? base + 1 : path;
    if (!strcmp(base, "privileged")) {
        next_euid = 0;
        next_egid = 0;
    }
    if (!broken("exec-keeps-saved")) {
        next_suid = next_euid;
        next_sgid = next_egid;
    }
    /* Only a successfully replaced image consumes these exported values.
     * Native execv still decides whether the actual executable/argv are valid;
     * a returning failure must leave the model's committed state untouched. */
    export_id("CONTROL_EUID", next_euid);
    export_id("CONTROL_EGID", next_egid);
    export_id("CONTROL_SUID", next_suid);
    export_id("CONTROL_SGID", next_sgid);
    result = execv(path, arguments);
    error = errno;
    if (broken("failed-exec-saved") || (error == E2BIG && broken("e2big-saved"))) {
        suid = euid;
        sgid = egid;
    }
    if (error == E2BIG && broken("e2big-effective")) {
        euid = 0;
        egid = 0;
    }
    export_id("CONTROL_EUID", euid);
    export_id("CONTROL_EGID", egid);
    export_id("CONTROL_SUID", suid);
    export_id("CONTROL_SGID", sgid);
    errno = error == E2BIG && broken("e2big-errno") ? ENOEXEC : error;
    return result;
}
