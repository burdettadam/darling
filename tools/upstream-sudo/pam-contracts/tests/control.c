/* Deterministic driver controls. This is not an authentication backend. */
#define _POSIX_C_SOURCE 200809L
#include <security/pam_appl.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct pam_handle {
    struct pam_conv conversation;
    char *user;
    unsigned phase;
    int transaction_status;
};
static unsigned starts;

static bool selected(const char *value)
{
    const char *control = getenv("PAM_DRIVER_CONTROL");
    return control != NULL && strcmp(control, value) == 0;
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
    if (selected("deny-all"))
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
    if (flags != 0)
        return PAM_SYSTEM_ERR;
    return operation(handle, "open", false);
}

int pam_close_session(pam_handle_t *handle, int flags)
{
    if (flags != 0)
        return PAM_SYSTEM_ERR;
    return operation(handle, "close", true);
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
