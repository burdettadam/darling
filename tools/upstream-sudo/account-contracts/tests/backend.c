/* Host driver control only. This is never installed or used for guest evidence. */
#ifndef DARLING_ACCOUNT_CONTROL
#error "This backend is restricted to the explicit native driver controls"
#endif
#define _DEFAULT_SOURCE 1
#include "../account-check.h"
#include <errno.h>
#include <grp.h>
#include <pwd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <security/pam_appl.h>

static bool selected(const char *name)
{
    const char *mode = getenv("ACCOUNT_CONTROL");
    return mode && !strcmp(mode, name);
}

static struct passwd users[] = {
    {.pw_name="darling-sudo-test-auth", .pw_passwd="DO_NOT_EMIT_PASSWORD_FIELD", .pw_uid=60010, .pw_gid=60020,
     .pw_dir="/Users/darling-sudo-test-auth", .pw_shell="/bin/sh"},
    {.pw_name="darling-sudo-test-auth-locked", .pw_passwd="DO_NOT_EMIT_PASSWORD_FIELD", .pw_uid=60011, .pw_gid=60020,
     .pw_dir="/Users/darling-sudo-test-auth-locked", .pw_shell="/bin/sh"},
    {.pw_name="darling-sudo-test-auth-shell", .pw_passwd="DO_NOT_EMIT_PASSWORD_FIELD", .pw_uid=60012, .pw_gid=60020,
     .pw_dir="/Users/darling-sudo-test-auth-shell", .pw_shell="/usr/bin/false"},
    {.pw_name="ordinary-caller", .pw_passwd="DO_NOT_EMIT_PASSWORD_FIELD", .pw_uid=1001, .pw_gid=1001,
     .pw_dir="/Users/ordinary-caller", .pw_shell="/bin/sh"},
};
static char *members[] = {"darling-sudo-test-auth", "darling-sudo-test-auth-locked", "darling-sudo-test-auth-shell", NULL};
static struct group fixture_group = {.gr_name="darling-sudo-test-auth", .gr_passwd="DO_NOT_EMIT_GROUP_PASSWORD",
    .gr_gid=60020, .gr_mem=members};
static unsigned user_position, group_position, group_reads;

uid_t getuid(void) { return 1001; }
uid_t geteuid(void) { return selected("root-entry") ? 0 : 1001; }
gid_t getgid(void) { return 1001; }
gid_t getegid(void) { return selected("changed-egid") ? 0 : 1001; }

int getgroups(int capacity, gid_t *values)
{
    ++group_reads;
    if (selected("groups-unavailable")) { errno=EIO; return -1; }
    if (capacity == 0) return 3;
    if (capacity < 3) { errno=EINVAL; return -1; }
    values[0]=1001; values[1]=0; values[2]=80;
    if (selected("installed-group-drift") && group_reads > 2) values[2]=81;
    return 3;
}

int getpwnam_r(const char *name, struct passwd *record, char *buffer, size_t capacity, struct passwd **result)
{
    (void)buffer; (void)capacity;
    *result=NULL;
    for (unsigned index=0; index<4; ++index) if (!strcmp(name, users[index].pw_name)) {
        *record=users[index]; *result=record;
        if (selected("wrong-user-fields") || (index==3 && selected("caller-name-drift"))) record->pw_uid++;
    }
    return selected("lookup-error") ? EIO : 0;
}

int getpwuid_r(uid_t uid, struct passwd *record, char *buffer, size_t capacity, struct passwd **result)
{
    (void)buffer; (void)capacity;
    *result=NULL;
    for (unsigned index=0; index<4; ++index) if (users[index].pw_uid==uid) {
        *record=users[index]; *result=record;
        if (selected("uid-lookup-drift")) record->pw_gid++;
    }
    return 0;
}

void setpwent(void) { user_position=0; }
void endpwent(void) { user_position=0; }
struct passwd *getpwent(void)
{
    if (selected("missing-enumeration") && user_position==1) user_position++;
    if (user_position==4 && selected("duplicate-enumeration")) { user_position++; return users; }
    return user_position<4 ? &users[user_position++] : NULL;
}

int getgrnam_r(const char *name, struct group *record, char *buffer, size_t capacity, struct group **result)
{
    (void)buffer; (void)capacity;
    *result=NULL;
    if (!strcmp(name, fixture_group.gr_name)) {
        *record=fixture_group; *result=record;
        if (selected("wrong-group-fields")) record->gr_gid++;
    }
    return 0;
}

int getgrgid_r(gid_t gid, struct group *record, char *buffer, size_t capacity, struct group **result)
{
    (void)buffer; (void)capacity;
    *result=NULL;
    if (gid==fixture_group.gr_gid) { *record=fixture_group; *result=record; }
    return 0;
}

void setgrent(void) { group_position=0; }
void endgrent(void) { group_position=0; }
struct group *getgrent(void) { return group_position++==0 ? &fixture_group : NULL; }

int getgrouplist(const char *name, gid_t gid, gid_t *values, int *size)
{
    (void)name;
    if (*size<1) return -1;
    int capacity = *size;
    *size=1; values[0]=gid;
    if (gid != fixture_group.gr_gid && !selected("directory-base-only")) {
        if (capacity < 2) return -1;
        *size=2; values[1]=fixture_group.gr_gid;
    }
    if (selected("directory-group-drift")) values[0]++;
    return selected("directory-group-error") ? -1 : 0;
}

void account_directory(const char *const names[4], uid_t uid, gid_t gid)
{
    account_check(names[0] && uid==60010 && gid==60020 && !selected("od-failure"),
        "the control-only OD adapter reports its selected outcome");
}

struct pam_handle { char user[128]; struct pam_conv conversation; };

int pam_start(const char *service, const char *user, const struct pam_conv *conversation, pam_handle_t **handle)
{
    if (strcmp(service,"darling-sudo-test") || selected("pam-start-error")) { *handle=NULL; return PAM_SYSTEM_ERR; }
    *handle=calloc(1,sizeof(**handle));
    if (!*handle) return PAM_BUF_ERR;
    snprintf((*handle)->user,sizeof((*handle)->user),"%s",user);
    (*handle)->conversation=*conversation;
    return PAM_SUCCESS;
}

int pam_set_item(pam_handle_t *handle, int item, const void *value)
{
    (void)handle;
    if (item!=PAM_RUSER || strcmp(value,"ordinary-caller") || selected("pam-set-error")) return PAM_SYSTEM_ERR;
    return PAM_SUCCESS;
}

int pam_get_item(const pam_handle_t *handle, int item, const void **value)
{
    if (item!=PAM_USER) return PAM_SYSTEM_ERR;
    *value=selected("pam-user-drift") ? "another-user" : handle->user;
    return PAM_SUCCESS;
}

static void ignored_conversation(pam_handle_t *handle, const char *phase)
{
    const char *faults[] = {"zero-count", "large-count", "null-messages", "null-message",
        "null-responses", "unsupported-style"};
    for (unsigned index = 0; index < sizeof(faults) / sizeof(faults[0]); ++index) {
        char mode[128];
        snprintf(mode, sizeof(mode), "pam-ignored-%s-%s", phase, faults[index]);
        if (!selected(mode)) continue;
        struct pam_message message = {PAM_TEXT_INFO, "control information"};
        const struct pam_message *messages[] = {&message};
        struct pam_response *responses = NULL;
        int count = index == 0 ? 0 : index == 1 ? 33 : 1;
        if (index == 3) messages[0] = NULL;
        if (index == 5) message.msg_style = -1;
        (void)handle->conversation.conv(count, index == 2 ? NULL : messages,
            index == 4 ? NULL : &responses, handle->conversation.appdata_ptr);
        free(responses);
    }
}

int pam_acct_mgmt(pam_handle_t *handle, int flags)
{
    printf("CONTROL_ACCOUNT_TARGET %s\n",handle->user);
    if (flags || selected("pam-backend-error")) return PAM_SYSTEM_ERR;
    if (selected("pam-conversation")) {
        struct pam_message message={PAM_PROMPT_ECHO_OFF,"control prompt"};
        const struct pam_message *messages[]={&message};
        struct pam_response *response=NULL;
        return handle->conversation.conv(1,messages,&response,handle->conversation.appdata_ptr);
    }
    ignored_conversation(handle, strstr(handle->user, "-unknown") || strstr(handle->user, "-shell") ?
        "negative" : "positive");
    if (strstr(handle->user,"-unknown")) return selected("wrong-rejection") ? PAM_PERM_DENIED : PAM_USER_UNKNOWN;
    if (strstr(handle->user,"-shell")) return selected("wrong-rejection") ? PAM_USER_UNKNOWN : PAM_PERM_DENIED;
    return selected("positive-rejected") ? PAM_USER_UNKNOWN : PAM_SUCCESS;
}

int pam_end(pam_handle_t *handle, int status)
{
    (void)status;
    ignored_conversation(handle, "end");
    free(handle);
    return selected("pam-end-error") ? PAM_SYSTEM_ERR : PAM_SUCCESS;
}
