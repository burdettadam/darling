/* Host-only transport controls. No kernel IDs, PAM stack or host utmpx are changed. */
#ifndef DARLING_AUTH_DRIVER_CONTROL
#error This source belongs only to the explicit host control executables.
#endif
#define _DEFAULT_SOURCE
#define _POSIX_C_SOURCE 200809L
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <pwd.h>
#include <stdbool.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <utmpx.h>

#ifdef AUTH_PROBE_CONTROL
static uid_t real_uid, effective_uid;
static gid_t real_gid, effective_gid, supplemental;
#else
static uid_t real_uid = 60100, effective_uid;
static gid_t real_gid = 60100, effective_gid = 60100, supplemental = 60100;
#endif
static bool accounting_read;

int open(const char *path, int flags, ...)
{
    int (*real_open)(const char *, int, ...) = dlsym(RTLD_NEXT, "open");
    mode_t mode = 0;
    if (flags & O_CREAT) {
        va_list arguments;
        va_start(arguments, flags);
        mode = (mode_t)va_arg(arguments, int);
        va_end(arguments);
    }
    if (strcmp(path, "/opt/darling-pam-contracts/correct-password") == 0)
        path = getenv("AUTH_CONTROL_CORRECT");
    else if (strcmp(path, "/opt/darling-pam-contracts/wrong-password") == 0)
        path = getenv("AUTH_CONTROL_WRONG");
    if (real_open == NULL || path == NULL) {
        errno = EINVAL;
        return -1;
    }
    return real_open(path, flags, mode);
}

static bool selected(const char *control)
{
    const char *value = getenv("SUDO_AUTH_CONTROL");
    return value != NULL && strcmp(value, control) == 0;
}

uid_t getuid(void) { return selected("native-root") ? 0 : real_uid; }
uid_t geteuid(void) { return selected("unprivileged-entry") ? getuid() : effective_uid; }
gid_t getgid(void) { return real_gid; }
gid_t getegid(void) { return effective_gid; }

int setuid(uid_t value)
{
    if (selected("failed-drop") || effective_uid != 0) {
        errno = EPERM;
        return -1;
    }
    real_uid = value;
    effective_uid = selected("retain-root") ? 0 : value;
    return 0;
}

int setgid(gid_t value)
{
    if (effective_uid != 0) {
        errno = EPERM;
        return -1;
    }
    real_gid = effective_gid = value;
    return 0;
}

#ifdef __APPLE__
int setgroups(int count, const gid_t *groups)
#else
int setgroups(size_t count, const gid_t *groups)
#endif
{
    if (effective_uid != 0 || count != 1) {
        errno = EPERM;
        return -1;
    }
    supplemental = groups[0];
    return 0;
}

int getgroups(int count, gid_t *groups)
{
    if (count == 0)
        return 1;
    if (count < 1) {
        errno = EINVAL;
        return -1;
    }
    groups[0] = selected("bad-groups") ? 0 : supplemental;
    return 1;
}

struct passwd *getpwnam(const char *name)
{
    static struct passwd entry;
    bool locked = strcmp(name, "darling-sudo-test-auth-locked") == 0;
    if (!locked && strcmp(name, "darling-sudo-test-auth") != 0)
        return NULL;
    memset(&entry, 0, sizeof(entry));
    entry.pw_name = (char *)name;
    entry.pw_uid = locked ? 60011 : 60010;
    entry.pw_gid = 60020;
    entry.pw_passwd = locked ? "*" : "host-control-placeholder";
    entry.pw_dir = "/disposable";
    entry.pw_shell = "/bin/sh";
    return &entry;
}

struct passwd *getpwuid(uid_t value)
{
    if (value == 60013 && selected("unknown-exists"))
        return getpwnam("darling-sudo-test-auth");
    return NULL;
}

static struct utmpx *accounting(void)
{
    static struct utmpx entry;
    const char *path = getenv("AUTH_CONTROL_STATE");
    char terminal[128], user[64];
    long process;
    int type;
    FILE *stream;
    if (path == NULL || (stream = fopen(path, "r")) == NULL)
        return NULL;
    int parsed = fscanf(stream, "%d %ld %127s %63s", &type, &process, terminal, user);
    fclose(stream);
    if (parsed != 4 || strlen(terminal) >= sizeof(entry.ut_line) || strlen(user) >= sizeof(entry.ut_user))
        return NULL;
    memset(&entry, 0, sizeof(entry));
    entry.ut_type = (short)type;
    entry.ut_pid = (pid_t)process;
    memcpy(entry.ut_line, terminal, strlen(terminal) + 1);
    memcpy(entry.ut_user, user, strlen(user) + 1);
    memcpy(entry.ut_id, "auth", sizeof(entry.ut_id));
    return &entry;
}

void setutxent(void) { accounting_read = false; }
void endutxent(void) { accounting_read = false; }
struct utmpx *getutxline(const struct utmpx *query)
{
    struct utmpx *entry = accounting();
    if (entry == NULL || entry->ut_type != USER_PROCESS ||
        memcmp(query->ut_line, entry->ut_line, sizeof(entry->ut_line)) != 0)
        return NULL;
    return entry;
}
struct utmpx *getutxent(void)
{
    if (accounting_read)
        return NULL;
    accounting_read = true;
    return accounting();
}

int execve(const char *path, char *const arguments[], char *const environment[])
{
    /* Test controls cross exec only in this separately linked host executable. */
    int (*real_execve)(const char *, char *const [], char *const []) = dlsym(RTLD_NEXT, "execve");
    const char *control = getenv("SUDO_AUTH_CONTROL"), *state = getenv("AUTH_CONTROL_STATE");
    size_t count = 0;
    char control_entry[128], state_entry[1024];
    while (environment[count] != NULL)
        ++count;
    if (real_execve == NULL || control == NULL || state == NULL || strlen(control) > 80 || strlen(state) > 950) {
        errno = EINVAL;
        return -1;
    }
    char **extended = calloc(count + 3, sizeof(*extended));
    if (extended == NULL)
        return -1;
    for (size_t index = 0; index < count; ++index)
        extended[index] = environment[index];
    snprintf(control_entry, sizeof(control_entry), "SUDO_AUTH_CONTROL=%s", control);
    snprintf(state_entry, sizeof(state_entry), "AUTH_CONTROL_STATE=%s", state);
    extended[count] = control_entry;
    extended[count + 1] = state_entry;
    int status = real_execve(path, arguments, extended);
    free(extended);
    return status;
}
