/* Ordinary account evidence, independent of privileged sudo/PAM execution.
 * Public contracts and selected backend provenance are recorded in README.md.
 * Password fields are neither inspected nor emitted by this fixture.
 */
#define _DARWIN_C_SOURCE 1
#define _DEFAULT_SOURCE 1
#include "account-check.h"
#include <errno.h>
#include <grp.h>
#include <inttypes.h>
#include <pwd.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <security/pam_appl.h>

#define ACCOUNT_BUFFER 32768
#define ENUMERATION_LIMIT 65536
static unsigned checks, failures;

void account_check(bool passed, const char *description)
{
    ++checks;
    if (!passed) ++failures;
    printf("%s: %s\n", passed ? "PASS" : "FAIL", description);
}

static bool identity(const char *text, uint32_t *value)
{
    char *end;
    uintmax_t parsed;
    if (*text < '1' || *text > '9') return false;
    errno = 0;
    parsed = strtoumax(text, &end, 10);
    if (errno || *end || parsed >= UINT32_MAX) return false;
    *value = (uint32_t)parsed;
    return true;
}

static bool token(const char *text)
{
    if (!*text || strlen(text) > 64) return false;
    for (; *text; ++text)
        if (!((*text >= 'a' && *text <= 'z') || (*text >= '0' && *text <= '9') || *text == '-'))
            return false;
    return true;
}

static bool caller_ids(uid_t uid, gid_t gid)
{
    return uid != 0 && gid != 0 && getuid() == uid && geteuid() == uid &&
        getgid() == gid && getegid() == gid;
}

static bool user_fields(const struct passwd *record, const char *name, uid_t uid, gid_t gid, unsigned index)
{
    char home[160];
    snprintf(home, sizeof(home), "/Users/%s", name);
    return record && record->pw_name && strcmp(record->pw_name, name) == 0 &&
        record->pw_uid == uid && record->pw_gid == gid && record->pw_dir &&
        strcmp(record->pw_dir, home) == 0 && record->pw_shell &&
        strcmp(record->pw_shell, index == 2 ? "/usr/bin/false" : "/bin/sh") == 0;
}

static void lookup(const char *const names[4], uid_t uid, gid_t gid, uid_t unknown)
{
    struct passwd record, *found;
    char buffer[ACCOUNT_BUFFER];
    unsigned seen[3] = {0};
    for (unsigned index = 0; index < 3; ++index) {
        found = NULL;
        int status = getpwnam_r(names[index], &record, buffer, sizeof(buffer), &found);
        account_check(status == 0 && user_fields(found, names[index], uid + index, gid, index),
            "lookup by name returns the staged public user fields");
        found = NULL;
        status = getpwuid_r(uid + index, &record, buffer, sizeof(buffer), &found);
        account_check(status == 0 && user_fields(found, names[index], uid + index, gid, index),
            "lookup by UID returns the same staged public user fields");
    }
    found = NULL;
    int status = getpwnam_r(names[3], &record, buffer, sizeof(buffer), &found);
    account_check(status == 0 && found == NULL, "the reserved unknown name has no passwd record");
    found = NULL;
    status = getpwuid_r(unknown, &record, buffer, sizeof(buffer), &found);
    account_check(status == 0 && found == NULL, "the reserved unknown UID has no passwd record");
    setpwent();
    unsigned count = 0;
    while (count < ENUMERATION_LIMIT && (found = getpwent()) != NULL) {
        ++count;
        for (unsigned index = 0; index < 3; ++index) {
            if (found->pw_name && strcmp(found->pw_name, names[index]) == 0) {
                ++seen[index];
                account_check(user_fields(found, names[index], uid + index, gid, index),
                    "passwd enumeration agrees with the known record");
            }
        }
    }
    endpwent();
    account_check(count < ENUMERATION_LIMIT && seen[0] == 1 && seen[1] == 1 && seen[2] == 1,
        "bounded passwd enumeration finds each disposable account exactly once");
}

static bool group_fields(const struct group *record, const char *const names[4], gid_t gid)
{
    unsigned seen[3] = {0}, count = 0;
    if (!record || !record->gr_name || strcmp(record->gr_name, names[0]) || record->gr_gid != gid || !record->gr_mem)
        return false;
    for (; count < 4 && record->gr_mem[count]; ++count)
        for (unsigned index = 0; index < 3; ++index)
            if (!strcmp(record->gr_mem[count], names[index])) ++seen[index];
    return count == 3 && seen[0] == 1 && seen[1] == 1 && seen[2] == 1;
}

static void groups(const char *const names[4], gid_t gid)
{
    struct group record, *found = NULL;
    char buffer[ACCOUNT_BUFFER];
    int status = getgrnam_r(names[0], &record, buffer, sizeof(buffer), &found);
    account_check(status == 0 && group_fields(found, names, gid),
        "group lookup by name returns the staged GID and explicit members");
    found = NULL;
    status = getgrgid_r(gid, &record, buffer, sizeof(buffer), &found);
    account_check(status == 0 && group_fields(found, names, gid),
        "group lookup by GID returns the same public membership");
    unsigned count = 0, seen = 0;
    setgrent();
    while (count < ENUMERATION_LIMIT && (found = getgrent()) != NULL) {
        ++count;
        if (found->gr_name && !strcmp(found->gr_name, names[0])) {
            ++seen;
            account_check(group_fields(found, names, gid), "group enumeration agrees with direct lookup");
        }
    }
    endgrent();
    account_check(count < ENUMERATION_LIMIT && seen == 1, "bounded group enumeration finds the fixture once");
    for (unsigned index = 0; index < 3; ++index) {
#ifdef __APPLE__
        int discovered[64] = {0};
#else
        gid_t discovered[64] = {0};
#endif
        int size = 64;
        status = getgrouplist(names[index], gid, discovered, &size);
        account_check(status == 0 && size == 1 && (gid_t)discovered[0] == gid,
            "the staged membership does not duplicate the supplied base group");

        /* A supplied base group is included even without directory results.
         * Use a distinct fixed-width value to make membership discovery observable.
         * This query does not install either group in the process credentials.
         */
        gid_t other_base = gid == (gid_t)1 ? (gid_t)2 : (gid_t)1;
        memset(discovered, 0, sizeof(discovered));
        size = 64;
        status = getgrouplist(names[index], other_base, discovered, &size);
        bool membership = status == 0 && size == 2 &&
            (((gid_t)discovered[0] == other_base && (gid_t)discovered[1] == gid) ||
             ((gid_t)discovered[1] == other_base && (gid_t)discovered[0] == gid));
        account_check(membership, "directory discovery adds the staged membership beyond a distinct supplied base group");
    }
}

struct conversation { unsigned prompts, errors, callback_failures; };

static int conversation_failure(struct conversation *conversation, int status)
{
    ++conversation->callback_failures;
    return status;
}

static int no_secret_conversation(int count, const struct pam_message **messages,
    struct pam_response **responses, void *opaque)
{
    struct conversation *conversation = opaque;
    if (responses) *responses = NULL;
    if (!responses || count <= 0 || count > 32 || !messages)
        return conversation_failure(conversation, PAM_CONV_ERR);
    for (int index = 0; index < count; ++index) {
        if (!messages[index]) return conversation_failure(conversation, PAM_CONV_ERR);
        if (messages[index]->msg_style == PAM_PROMPT_ECHO_ON || messages[index]->msg_style == PAM_PROMPT_ECHO_OFF) {
            ++conversation->prompts;
            return conversation_failure(conversation, PAM_CONV_ERR);
        }
        if (messages[index]->msg_style == PAM_ERROR_MSG) ++conversation->errors;
        else if (messages[index]->msg_style != PAM_TEXT_INFO)
            return conversation_failure(conversation, PAM_CONV_ERR);
    }
    *responses = calloc((size_t)count, sizeof(**responses));
    return *responses ? PAM_SUCCESS : conversation_failure(conversation, PAM_BUF_ERR);
}

static bool account_transaction(const char *service, const char *user, const char *caller, int expected)
{
    pam_handle_t *handle = NULL;
    struct conversation conversation = {0};
    struct pam_conv callback = {no_secret_conversation, &conversation};
    unsigned before = failures;
    int status = pam_start(service, user, &callback, &handle);
    printf("ACCOUNT_PAM stage=start result=%d\n", status);
    account_check(status == PAM_SUCCESS && handle != NULL, "the real PAM service starts successfully");
    if (status == PAM_SUCCESS && handle) {
        status = pam_set_item(handle, PAM_RUSER, caller);
        account_check(status == PAM_SUCCESS, "PAM records the established ordinary caller");
        if (status == PAM_SUCCESS) {
            status = pam_acct_mgmt(handle, 0);
            printf("ACCOUNT_PAM stage=account result=%d expected=%d\n", status, expected);
            account_check(status == expected, "the account facility returns the exact expected result");
            const void *selected = NULL;
            int item_status = pam_get_item(handle, PAM_USER, &selected);
            account_check(item_status == PAM_SUCCESS && selected && !strcmp(selected, user),
                "PAM retains the exact requested account name");
        }
    }
    if (handle) {
        int ended = pam_end(handle, status);
        printf("ACCOUNT_PAM stage=end result=%d\n", ended);
        account_check(ended == PAM_SUCCESS, "the PAM transaction ends successfully");
    }
    account_check(conversation.prompts == 0, "account validation requests no authentication token");
    account_check(conversation.callback_failures == 0, "the transaction has no failed conversation callback");
    if (expected == PAM_SUCCESS)
        account_check(conversation.errors == 0, "the positive account check reports no error message");
    return failures == before;
}

int main(int argc, char **argv)
{
    uint32_t uid, gid, unknown, caller_uid, caller_gid;
    const char *mode;
    char storage[4][128];
    const char *names[4] = {storage[0], storage[1], storage[2], storage[3]};
    struct account_groups before = {0}, after = {0};
    if (argc != 9 || !token(argv[2]) || !token(argv[3]) ||
        strncmp(argv[3], "darling-sudo-test-", 17) || strlen(argv[3]) <= 17 || strlen(argv[3]) > 24 ||
        !identity(argv[4], &uid) || !identity(argv[5], &gid) || !identity(argv[6], &unknown) ||
        !identity(argv[7], &caller_uid) || !identity(argv[8], &caller_gid) ||
        uid < 1000 || uid > UINT32_MAX - 4 || unknown != uid + 3 || gid < 1000) {
        fputs("FAIL: usage: account-contract CASE SERVICE FIXTURE_USER UID GID UNKNOWN_UID CALLER_UID CALLER_GID\n", stderr);
        return 2;
    }
    mode = argv[1];
    if (strcmp(mode, "lookup") && strcmp(mode, "groups") && strcmp(mode, "opendirectory") &&
        strcmp(mode, "reentrant-concurrent") && strcmp(mode, "reentrant-buffers") &&
        strcmp(mode, "pam-same-user") && strcmp(mode, "pam-denied-shell") && strcmp(mode, "pam-unknown")) {
        fputs("FAIL: unknown account case\n", stderr);
        return 2;
    }
    const char *suffixes[] = {"", "-locked", "-shell", "-unknown"};
    for (unsigned index = 0; index < 4; ++index)
        snprintf(storage[index], sizeof(storage[index]), "%s%s", argv[3], suffixes[index]);
    account_check(caller_ids(caller_uid, caller_gid), "all four caller IDs match the ordinary nonroot identity");
    if (failures) goto result;
    account_check(account_groups_read(&before), "the installed process group list is observed before discovery");
    if (failures) goto result;
    if (!strcmp(mode, "lookup")) lookup(names, uid, gid, unknown);
    else if (!strcmp(mode, "groups")) groups(names, gid);
    else if (!strcmp(mode, "opendirectory")) account_directory(names, uid, gid);
    else if (!strcmp(mode, "reentrant-concurrent")) account_reentrant_concurrent(names, uid, gid);
    else if (!strcmp(mode, "reentrant-buffers")) account_reentrant_buffers(names, uid, gid);
    else {
        struct passwd record, *found = NULL;
        char buffer[ACCOUNT_BUFFER], caller[ACCOUNT_BUFFER];
        int status = getpwuid_r(caller_uid, &record, buffer, sizeof(buffer), &found);
        bool exact = status == 0 && found && found->pw_uid == caller_uid && found->pw_gid == caller_gid &&
            found->pw_name && *found->pw_name && strlen(found->pw_name) < sizeof(caller);
        account_check(exact, "the current UID resolves to the exact ordinary caller record");
        if (exact) {
            snprintf(caller, sizeof(caller), "%s", found->pw_name);
            found = NULL;
            status = getpwnam_r(caller, &record, buffer, sizeof(buffer), &found);
            exact = status == 0 && found && found->pw_uid == caller_uid && found->pw_gid == caller_gid &&
                found->pw_name && !strcmp(found->pw_name, caller);
            account_check(exact, "the caller's name and numeric account resolve consistently");
            if (exact) {
                if (!strcmp(mode, "pam-same-user")) account_transaction(argv[2], caller, caller, PAM_SUCCESS);
                else if (account_transaction(argv[2], names[0], caller, PAM_SUCCESS))
                    account_transaction(argv[2], !strcmp(mode, "pam-unknown") ? names[3] : names[2], caller,
                        !strcmp(mode, "pam-unknown") ? PAM_USER_UNKNOWN : PAM_PERM_DENIED);
            }
        }
    }
    account_check(caller_ids(caller_uid, caller_gid), "account discovery and validation preserve all four caller IDs");
    bool observed = account_groups_read(&after);
    account_check(observed && account_groups_equal(&before, &after),
        "account discovery and validation preserve the installed process group list");
result:
    account_groups_free(&before);
    account_groups_free(&after);
    printf("ACCOUNT_CONTRACT_RESULT case=%s checks=%u failures=%u authentication=unqualified session=unqualified\n",
        mode, checks, failures);
    return failures ? 1 : 0;
}
