/* Deterministic driver controls. This is not an authentication backend. */
#define _POSIX_C_SOURCE 200809L
#include <security/pam_appl.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <utmpx.h>

struct pam_handle {
    struct pam_conv conversation;
    char *user;
    unsigned phase;
    int transaction_status;
    char tty[128];
    bool saved_accounting;
    struct utmpx prior_accounting;
};
static unsigned starts;
static struct utmpx accounting_record;
static bool accounting_present, accounting_read;

static bool selected(const char *value)
{
    const char *control = getenv("PAM_DRIVER_CONTROL");
    return control != NULL && strcmp(control, value) == 0;
}

uid_t getuid(void)
{
    /* Only this explicit host control executable sees the simulated guest ID. */
    return selected("native-root") ? 0 : 60100;
}

uid_t geteuid(void)
{
    return selected("no-privilege") ? getuid() : 0;
}

void setutxent(void) { accounting_read = false; }
void endutxent(void) { accounting_read = false; }
struct utmpx *getutxent(void)
{
    if (!accounting_present || accounting_read)
        return NULL;
    accounting_read = true;
    return &accounting_record;
}
struct utmpx *getutxline(const struct utmpx *query)
{
    if (!accounting_present && (selected("restore-existing") || selected("lose-existing"))) {
        accounting_record = *query;
        memcpy(accounting_record.ut_user, "prior-session", sizeof("prior-session"));
        memcpy(accounting_record.ut_id, "base", sizeof(accounting_record.ut_id));
        accounting_record.ut_pid = getpid() + 1;
        accounting_record.ut_type = USER_PROCESS;
        accounting_present = true;
    }
    if (!accounting_present ||
        (accounting_record.ut_type != LOGIN_PROCESS && accounting_record.ut_type != USER_PROCESS) ||
        memcmp(query->ut_line, accounting_record.ut_line, sizeof(query->ut_line)) != 0)
        return NULL;
    return &accounting_record;
}

static int operation(pam_handle_t *handle, const char *name, bool cleanup)
{
    int status = selected(name) ? PAM_SYSTEM_ERR : PAM_SUCCESS;
    printf("CONTROL_OPERATION phase=%u name=%s status=%d\n", handle->phase, name, status);
    if (!cleanup)
        handle->transaction_status = status;
    return status;
}

int pam_start(const char *service, const char *user, const struct pam_conv *conversation,
    pam_handle_t **result)
{
    pam_handle_t *handle;
    ++starts;
    *result = NULL;
    if (selected("start") || strcmp(service, "sudo-fixture") != 0)
        return PAM_OPEN_ERR;
    handle = calloc(1, sizeof(*handle));
    if (handle == NULL)
        return PAM_BUF_ERR;
    handle->user = strdup(user);
    if (handle->user == NULL) {
        free(handle);
        return PAM_BUF_ERR;
    }
    handle->conversation = *conversation;
    handle->phase = starts;
    *result = handle;
    return PAM_SUCCESS;
}

int pam_set_item(pam_handle_t *handle, int item, const void *value)
{
    if (item == PAM_TTY) {
        if (strlen(value) >= sizeof(handle->tty))
            return PAM_SYSTEM_ERR;
        strcpy(handle->tty, value);
        return operation(handle, "tty", false);
    }
    if (item != PAM_RUSER || strcmp(value, handle->user) != 0)
        return PAM_SYSTEM_ERR;
    return operation(handle, "requester", false);
}

int pam_get_item(const pam_handle_t *handle, int item, const void **result)
{
    if (item != PAM_USER)
        return PAM_SYSTEM_ERR;
    *result = selected("changed-user") ? "different-user" : handle->user;
    return PAM_SUCCESS;
}

int pam_authenticate(pam_handle_t *handle, int flags)
{
    struct pam_message prompt = {PAM_PROMPT_ECHO_OFF, "test prompt"};
    const struct pam_message *messages[] = {&prompt};
    struct pam_response *responses = NULL;
    int status;
    bool correct;
    if (flags != PAM_DISALLOW_NULL_AUTHTOK)
        return PAM_SYSTEM_ERR;
    if (selected("missing-module"))
        return handle->transaction_status = PAM_OPEN_ERR;
    if (selected("no-prompt"))
        return handle->transaction_status = PAM_SUCCESS;
    if (selected("conversation-error"))
        prompt.msg_style = -1;
    status = handle->conversation.conv(1, messages, &responses, handle->conversation.appdata_ptr);
    if (status != PAM_SUCCESS)
        return handle->transaction_status = PAM_AUTH_ERR;
    correct = responses != NULL && responses[0].resp != NULL &&
        strcmp(responses[0].resp, "correct") == 0;
    if (responses != NULL) {
        if (responses[0].resp != NULL) {
            memset(responses[0].resp, 0, strlen(responses[0].resp));
            free(responses[0].resp);
        }
        free(responses);
    }
    if (strstr(handle->user, "-unknown") != NULL)
        status = selected("accept-unknown") ? PAM_SUCCESS : PAM_USER_UNKNOWN;
    else if (strstr(handle->user, "-locked") != NULL)
        status = selected("accept-locked") ? PAM_SUCCESS : PAM_AUTH_ERR;
    else if (selected("deny-all"))
        status = PAM_AUTH_ERR;
    else if (selected("accept-wrong"))
        status = PAM_SUCCESS;
    else
        status = correct ? PAM_SUCCESS : PAM_AUTH_ERR;
    handle->transaction_status = status;
    return status;
}

int pam_acct_mgmt(pam_handle_t *handle, int flags)
{
    if (flags != PAM_DISALLOW_NULL_AUTHTOK)
        return PAM_SYSTEM_ERR;
    if (strstr(handle->user, "-shell") != NULL && !selected("allow-denied-shell"))
        return handle->transaction_status = PAM_PERM_DENIED;
    return operation(handle, "account", false);
}

int pam_setcred(pam_handle_t *handle, int flags)
{
    if (flags == PAM_ESTABLISH_CRED)
        return operation(handle, "establish", false);
    if (flags == PAM_DELETE_CRED)
        return operation(handle, "delete", true);
    return PAM_SYSTEM_ERR;
}

int pam_open_session(pam_handle_t *handle, int flags)
{
    int status;
    if (flags != 0)
        return PAM_SYSTEM_ERR;
    status = operation(handle, "open", false);
    if (status == PAM_SUCCESS && handle->tty[0] && !selected("missing-accounting")) {
        if (strlen(handle->user) >= sizeof(accounting_record.ut_user) ||
            strlen(handle->tty) >= sizeof(accounting_record.ut_line))
            return handle->transaction_status = PAM_SYSTEM_ERR;
        handle->saved_accounting = accounting_present && accounting_record.ut_type == USER_PROCESS;
        handle->prior_accounting = accounting_record;
        memset(&accounting_record, 0, sizeof(accounting_record));
        memcpy(accounting_record.ut_user, handle->user, strlen(handle->user) + 1);
        memcpy(accounting_record.ut_line, handle->tty, strlen(handle->tty) + 1);
        memcpy(accounting_record.ut_id, "test", sizeof(accounting_record.ut_id));
        accounting_record.ut_type = USER_PROCESS;
        accounting_record.ut_pid = getpid();
        accounting_present = true;
    }
    return status;
}

int pam_close_session(pam_handle_t *handle, int flags)
{
    int status;
    if (flags != 0)
        return PAM_SYSTEM_ERR;
    status = operation(handle, "close", true);
    if (status == PAM_SUCCESS && handle->tty[0] && accounting_present && !selected("active-after-close")) {
        if (handle->saved_accounting && !selected("lose-existing"))
            accounting_record = handle->prior_accounting;
        else {
            accounting_record.ut_type = DEAD_PROCESS;
            /* Only ID, PID and timestamp are meaningful for a dead record. */
            memset(accounting_record.ut_user, 0, sizeof(accounting_record.ut_user));
            memset(accounting_record.ut_line, 0, sizeof(accounting_record.ut_line));
        }
    }
    return status;
}

int pam_end(pam_handle_t *handle, int status)
{
    printf("CONTROL_END phase=%u supplied=%d expected=%d\n", handle->phase, status,
        handle->transaction_status);
    free(handle->user);
    free(handle);
    return selected("end") ? PAM_SYSTEM_ERR : PAM_SUCCESS;
}

const char *pam_strerror(const pam_handle_t *handle, int status)
{
    (void)handle;
    (void)status;
    return "host control status";
}
