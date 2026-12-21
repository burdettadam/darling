/* Shared ordinary PAM account checks. Never request or provide a password. */
#define _DARWIN_C_SOURCE 1
#define _DEFAULT_SOURCE 1
#include "account-check.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <security/pam_appl.h>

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

bool account_transaction(const unsigned *failures, const char *service, const char *user, const char *caller, int expected)
{
    pam_handle_t *handle = NULL;
    struct conversation conversation = {0};
    struct pam_conv callback = {no_secret_conversation, &conversation};
    unsigned before = *failures;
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
    return *failures == before;
}
