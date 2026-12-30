/* Compare public caller data only. No credentials or account changes. */
#define _DARWIN_C_SOURCE 1
#include "../account-contracts/account-check.h"
#include <pwd.h>
#include <security/pam_appl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static unsigned checks, failures;

void account_check(bool passed, const char *description)
{
    ++checks;
    if (!passed) {
        ++failures;
        fprintf(stderr, "FAIL: %s\n", description);
    }
}

static bool ordinary(void)
{
    return getuid() == 1000 && geteuid() == 1000 && getgid() == 1000 && getegid() == 1000;
}

/* Cancel at the first hidden prompt. Never collect or supply a response. */
static int cancel_prompt(int count, const struct pam_message **messages,
    struct pam_response **responses, void *data)
{
    unsigned *calls = data;
    ++*calls;
    if (responses) *responses = NULL;
    account_check(responses && count == 1 && messages && messages[0] &&
        messages[0]->msg_style == PAM_PROMPT_ECHO_OFF, "sudo requests one hidden prompt");
    return PAM_CONV_ERR;
}

static void check_cancelled_authentication(const char *user)
{
    unsigned calls = 0;
    struct pam_conv conversation = {cancel_prompt, &calls};
    pam_handle_t *handle = NULL;
    int status = pam_start("sudo", user, &conversation, &handle);
    account_check(status == PAM_SUCCESS && handle, "open the installed sudo service for cancellation");
    if (status != PAM_SUCCESS || !handle) return;
    status = pam_set_item(handle, PAM_RUSER, user);
    account_check(status == PAM_SUCCESS, "record the ordinary caller for cancellation");
    if (status == PAM_SUCCESS) {
        status = pam_authenticate(handle, PAM_DISALLOW_NULL_AUTHTOK);
        account_check(status == PAM_AUTH_ERR, "OpenDirectory denies cancelled authentication");
    }
    account_check(pam_end(handle, status) == PAM_SUCCESS, "close the cancelled transaction");
    account_check(calls == 1, "cancellation ends the conversation without retry");
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--entry")) {
        int entry = issetugid();
        if (!ordinary()) return 1;
        printf("ENTRY_PROGRAM %d\n", entry);
        return 0;
    }
    const char *user = "ubuntu";
    if (argc == 2 && !strcmp(argv[1], "--systemd"))
        user = "ordinary";
    else if (argc != 1)
        return 2;
    struct account_groups before = {0}, after = {0};
    struct passwd record, *found = NULL;
    char buffer[32768];
    account_check(ordinary(), "expected ordinary guest identity");
    account_check(account_groups_read(&before), "read initial supplementary groups");
    if (failures) goto done;
    /* This disposable guest installs only the primary GID. Directory
     * memberships reported by id(1) are independent of the access list. */
    if (argc == 2) {
        account_check(before.count == 0, "ordinary guest starts without supplementary group grants");
        if (failures) goto done;
    }
    account_check(getpwuid_r(1000, &record, buffer, sizeof(buffer), &found) == 0 &&
        found && found->pw_name && !strcmp(found->pw_name, user) &&
        found->pw_uid == 1000 && found->pw_gid == 1000 &&
        found->pw_passwd && !strcmp(found->pw_passwd, "*") &&
        found->pw_dir && found->pw_dir[0] == '/' && found->pw_shell && found->pw_shell[0] == '/',
        "numeric lookup returns the ordinary guest user with masked password and absolute home and shell");
    if (!failures)
        account_directory_user(user, 1000, 1000, record.pw_dir, record.pw_shell);
    account_check(ordinary(), "directory queries preserve caller IDs");
    account_check(account_groups_read(&after) && account_groups_equal(&before, &after),
        "directory queries preserve supplementary groups");
    printf("FORK_DIRECTORY checks=%u failures=%u\n", checks, failures);
    if (failures) goto done;

    if (argc == 2) {
        check_cancelled_authentication(user);
        account_groups_free(&after);
        found = NULL;
        account_check(ordinary() &&
            getpwnam_r(user, &record, buffer, sizeof(buffer), &found) == 0 &&
            found && found->pw_uid == 1000 && found->pw_gid == 1000 &&
            found->pw_passwd && !strcmp(found->pw_passwd, "*"),
            "cancelled authentication preserves caller IDs and the masked public account");
        account_check(account_groups_read(&after) && account_groups_equal(&before, &after),
            "cancelled authentication preserves installed groups");
        if (failures) goto done;
    }
    unsigned start = checks;
    const char *missing = "darling-sudo-test-absent";
    found = NULL;
    account_check(getpwnam_r(missing, &record, buffer, sizeof(buffer), &found) == 0 && found == NULL,
        "the reserved unknown account is absent");
    if (!failures && account_transaction(&failures, "sudo", user, user, PAM_SUCCESS))
        account_transaction(&failures, "sudo", missing, user, PAM_USER_UNKNOWN);
    account_groups_free(&after);
    account_check(ordinary(), "PAM account checks preserve caller IDs");
    account_check(account_groups_read(&after) && account_groups_equal(&before, &after),
        "PAM account checks preserve supplementary groups");
    printf("FORK_PAM_ACCOUNT checks=%u failures=%u\n", checks - start, failures);
done:
    account_groups_free(&before);
    account_groups_free(&after);
    return failures ? 1 : 0;
}
