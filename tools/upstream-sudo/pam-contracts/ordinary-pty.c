/* Ordinary PTY accounting only. No authentication or credential changes. */
#include <stdbool.h>
#include <errno.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <pwd.h>
#include <security/pam_appl.h>
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#include <utmpx.h>
#include <util.h>

#include "terminal-accounting.h"
#include "sudo_plugin.h"

#include "../policy/runtime-dependencies.h"

/* The PAM module owns its utmpx stream until close. A fresh process can
 * inspect the live record without resetting that stream in the PAM caller. */
static int observe_live_record(const char *terminal, struct utmpx *record, int slave)
{
    char executable[PATH_MAX];
    uint32_t size = sizeof(executable);
    if (_NSGetExecutablePath(executable, &size) || executable[0] != '/')
        return -1;
    int report[2];
    if (pipe(report) != 0)
        return -1;
    pid_t observer = fork();
    if (observer == 0) {
        close(report[0]);
        if (dup2(report[1], STDOUT_FILENO) < 0)
            _exit(31);
        if (report[1] != STDOUT_FILENO)
            close(report[1]);
        if (slave >= 0 && dup2(slave, STDIN_FILENO) < 0)
            _exit(31);
        execl(executable, "pam-tty", slave >= 0 ? "nested" : "observe",
              terminal, (char *)NULL);
        _exit(32);
    }
    close(report[1]);
    if (observer < 0) {
        close(report[0]);
        return -1;
    }

    size_t used = 0;
    while (used < sizeof(*record)) {
        ssize_t count = read(report[0], (char *)record + used, sizeof(*record) - used);
        if (count < 0 && errno == EINTR)
            continue;
        if (count <= 0)
            break;
        used += (size_t)count;
    }
    close(report[0]);
    int wait_status;
    pid_t waited;
    do {
        waited = waitpid(observer, &wait_status, 0);
    } while (waited < 0 && errno == EINTR);
    if (waited != observer || !WIFEXITED(wait_status))
        return -1;
    if (WEXITSTATUS(wait_status) == 0 && used == sizeof(*record))
        return 1;
    if (WEXITSTATUS(wait_status) == 33 && used == 0)
        return 0;
    return -1;
}

static int check_session(const char *terminal, int slave)
{
    struct utmpx before = {0}, opened = {0}, after = {0};
    struct passwd entry, *account = NULL;
    char buffer[4096];
    if (getpwuid_r(getuid(), &entry, buffer, sizeof(buffer), &account) ||
        !account || account->pw_uid != getuid() || !account->pw_name ||
        !*account->pw_name || strlen(account->pw_name) >= sizeof(opened.ut_user))
        return 20;
    const char *user = account->pw_name;
    bool had_entry = active_accounting(terminal, &before);
    if (had_entry && before.ut_type != USER_PROCESS)
        return 20;
    const bool nested = slave < 0;
    if (nested && (!had_entry || before.ut_pid != getppid() ||
                   strncmp(before.ut_user, user, sizeof(before.ut_user)) != 0))
        return 20;

    pam_handle_t *handle = NULL;
    int calls = 0;
    const struct pam_conv conversation = { reject_pam_prompt, &calls };
    int status = pam_start("sudo", user, &conversation, &handle);
    if (status != PAM_SUCCESS)
        return 21;

    status = pam_set_item(handle, PAM_TTY, terminal);
    if (status != PAM_SUCCESS) {
        pam_end(handle, status);
        return 22;
    }
    status = pam_open_session(handle, 0);
    if (!nested)
        printf("PAM_PTY_OPEN code=%d text=%s\n", status, pam_strerror(handle, status));
    if (status != PAM_SUCCESS) {
        int ended = pam_end(handle, status);
        if (!nested)
            printf("PAM_PTY_REFUSED end=%d conversation=%d\n", ended, calls);
        return 23;
    }

    int active = observe_live_record(terminal, &opened, slave);
    bool opened_expected = active == 1 && opened.ut_type == USER_PROCESS &&
                           opened.ut_pid == getpid() &&
                           strncmp(opened.ut_user, user, sizeof(opened.ut_user)) == 0;
    status = pam_close_session(handle, 0);
    bool active_after = active_accounting(terminal, &after);
    bool closed_expected = had_entry ? active_after && same_accounting(&before, &after) :
                                      !active_after && closed_accounting(&opened);
    if (!nested)
        printf("PAM_PTY_ACCOUNTING active=%d close_code=%d retired=%d\n",
               opened_expected, status, closed_expected);
    int ended = pam_end(handle, status);
    if (!opened_expected || status != PAM_SUCCESS || !closed_expected || ended != PAM_SUCCESS || calls)
        return 24;
    return 0;
}

/* Inspect the pinned build's public descriptors while the bundle is held.
 * Do not invoke the plugin entry points. */
static int compatible_plugin(const char *name, const void *address)
{
    if (!strcmp(name, "sudoers_policy")) {
        const struct policy_plugin *p = address;
        return p->type == SUDO_POLICY_PLUGIN && p->version == SUDO_API_VERSION && p->open && p->check_policy;
    }
    if (!strcmp(name, "sudoers_io")) {
        const struct io_plugin *p = address;
        return p->type == SUDO_IO_PLUGIN && p->version == SUDO_API_VERSION && p->open;
    }
    if (!strcmp(name, "sudoers_audit") || !strcmp(name, "audit_json")) {
        const struct audit_plugin *p = address;
        return p->type == SUDO_AUDIT_PLUGIN && p->version == SUDO_API_VERSION && p->open;
    }
    if (!strcmp(name, "group_plugin")) {
        const struct sudoers_group_plugin *p = address;
        return p->version == GROUP_API_VERSION && p->init && p->query;
    }
    return 0;
}

int main(int argc, char **argv)
{
    if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000)
        return 10;
    if (argc == 2 && !strcmp(argv[1], "system-policy"))
        return check_pam_service();
    if (argc == 2 && (!strcmp(argv[1], "dependencies") || !strcmp(argv[1], "system-bundles"))) {
        const bool system_layout = !strcmp(argv[1], "system-bundles");
        const char *policy = system_layout ? "/usr/libexec/sudo/sudoers.so" : "/opt/sudo-upstream/libexec/sudo/sudoers.so";
        if (check_policy_bundle(policy, compatible_plugin) || (!system_layout && check_pam_service()))
            return 36;
        if (!system_layout)
            puts("FORK_POLICY_DEPENDENCIES");
        static const char *const audit[] = {"audit_json"};
        static const char *const group[] = {"group_plugin"};
        if (check_bundle_exports(system_layout ? "/usr/libexec/sudo/audit_json.so" :
                "/opt/sudo-upstream/libexec/sudo/audit_json.so", audit, 1, compatible_plugin) ||
            check_bundle_exports(system_layout ? "/usr/libexec/sudo/group_file.so" :
                "/opt/sudo-upstream/libexec/sudo/group_file.so", group, 1, compatible_plugin) ||
            check_bundle_exports(system_layout ? "/usr/libexec/sudo/system_group.so" :
                "/opt/sudo-upstream/libexec/sudo/system_group.so", group, 1, compatible_plugin))
            return 37;
        if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000)
            return 38;
        puts(system_layout ? "SYSTEM_PLUGIN_ABI policy io audit audit_json group_file system_group" :
            "FORK_PLUGIN_EXPORTS audit_json group_file system_group");
        return 0;
    }
    if (argc == 3 && (!strcmp(argv[1], "observe") || !strcmp(argv[1], "nested"))) {
        // Keep the outer PAM stream untouched. The nested caller must see
        // its parent's entry, install its own PID and restore the original.
        if (!strcmp(argv[1], "nested")) {
            char terminal[128];
            if (ttyname_r(STDIN_FILENO, terminal, sizeof(terminal)) ||
                strcmp(terminal, argv[2]))
                return 35;
            int status = check_session(terminal, -1);
            if (status)
                return status;
        }
        struct utmpx live = {0};
        if (!active_accounting(argv[2], &live))
            return 33;
        return fwrite(&live, sizeof(live), 1, stdout) == 1 && fflush(stdout) == 0 ? 0 : 34;
    }
    if (argc != 1)
        return 35;
    int master = -1, slave = -1;
    if (openpty(&master, &slave, NULL, NULL, NULL) != 0) {
        perror("openpty");
        return 11;
    }
    char terminal[128];
    struct termios settings;
    int result = 12;
    if (isatty(slave) && tcgetattr(slave, &settings) == 0 &&
        ttyname_r(slave, terminal, sizeof(terminal)) == 0 &&
        strlen(terminal) < sizeof(((struct utmpx *)0)->ut_line)) {
        puts("ORDINARY_PTY_OK");
        result = check_session(terminal, slave);
    }
    int slave_status = close(slave);
    if (close(master) || slave_status)
        return 13;
    if (!result)
        puts("PAM_PTY_SESSION_OK");
    return result;
}
