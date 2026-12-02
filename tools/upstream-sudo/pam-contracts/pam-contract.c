/*
 * Password PAM acceptance diagnostic using disposable guest fixtures.
 * Public interface sources and prerequisites are in ../AUTHENTICATION.md.
 * No service configuration or authentication implementation is supplied here.
 */
#define _POSIX_C_SOURCE 200809L
#include <security/pam_appl.h>
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static unsigned checks, failures;

static void check(bool passed, const char *description)
{
    ++checks;
    if (!passed)
        ++failures;
    printf("%s: %s\n", passed ? "PASS" : "FAIL", description);
}

static void erase(void *memory, size_t length)
{
    volatile unsigned char *bytes = memory;
    while (length--)
        *bytes++ = 0;
}

/* One nonempty fixture password, optionally terminated by one newline. */
static char *read_password(const char *path)
{
    const size_t capacity = PAM_MAX_RESP_SIZE + 1;
    char *password = calloc(capacity, 1);
    size_t used = 0;
    struct stat st;
    int fd;

    if (password == NULL)
        return NULL;
    fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0)
        goto invalid;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) ||
        (st.st_mode & 0077) != 0)
        goto close_invalid;
    while (used < capacity) {
        ssize_t count = read(fd, password + used, capacity - used);
        if (count < 0) {
            if (errno == EINTR)
                continue;
            goto close_invalid;
        }
        if (count == 0)
            break;
        used += (size_t)count;
    }
    if (close(fd) != 0)
        goto invalid;
    if (used == capacity)
        goto invalid;
    if (used && password[used - 1] == '\n')
        password[--used] = 0;
    if (used == 0 || used >= PAM_MAX_RESP_SIZE ||
        memchr(password, 0, used) != NULL ||
        memchr(password, '\n', used) != NULL || memchr(password, '\r', used) != NULL)
        goto invalid;
    return password;

close_invalid:
    close(fd);
invalid:
    erase(password, capacity);
    free(password);
    return NULL;
}

struct conversation {
    const char *user;
    const char *password;
    unsigned password_prompts;
    unsigned errors;
};

static int converse(int count, const struct pam_message **messages,
    struct pam_response **reply, void *context)
{
    struct conversation *data = context;
    struct pam_response *responses = NULL;
    int status = PAM_CONV_ERR;

    if (reply != NULL)
        *reply = NULL;
    /* This fixture conversation supports bounded username/password exchanges. */
    if (data == NULL || reply == NULL || messages == NULL ||
        count <= 0 || count > PAM_MAX_NUM_MSG)
        goto failed;
    responses = calloc((size_t)count, sizeof(*responses));
    if (responses == NULL) {
        status = PAM_BUF_ERR;
        goto failed;
    }
    for (int index = 0; index < count; ++index) {
        const char *answer;
        if (messages[index] == NULL)
            goto failed;
        switch (messages[index]->msg_style) {
        case PAM_PROMPT_ECHO_OFF:
            if (++data->password_prompts > 4)
                goto failed;
            answer = data->password;
            break;
        case PAM_PROMPT_ECHO_ON:
            answer = data->user;
            break;
        case PAM_ERROR_MSG:
        case PAM_TEXT_INFO:
            /* Do not echo module-supplied text that could contain a secret. */
            continue;
        default:
            goto failed;
        }
        responses[index].resp = strdup(answer);
        if (responses[index].resp == NULL) {
            status = PAM_BUF_ERR;
            goto failed;
        }
    }
    *reply = responses; /* PAM owns the allocated array and each response. */
    return PAM_SUCCESS;

failed:
    if (data != NULL)
        ++data->errors;
    if (responses != NULL) {
        for (int index = 0; index < count; ++index) {
            if (responses[index].resp != NULL) {
                erase(responses[index].resp, strlen(responses[index].resp));
                free(responses[index].resp);
            }
        }
        free(responses);
    }
    return status;
}

static void pam_result(pam_handle_t *handle, const char *phase, const char *operation,
    int status, int expected)
{
    printf("PAM phase=%s operation=%s status=%d (%s) expected=%d\n",
        phase, operation, status, pam_strerror(handle, status), expected);
    check(status == expected, operation);
}

static void transaction(const char *service, const char *user, const char *password,
    bool correct_password)
{
    const char *phase = correct_password ? "correct-password" : "wrong-password";
    struct conversation data = {user, password, 0, 0};
    struct pam_conv conversation = {converse, &data};
    pam_handle_t *handle = NULL;
    const void *authenticated_user = NULL;
    bool credentials_attempted = false, session_attempted = false;
    int status, transaction_status;

    status = pam_start(service, user, &conversation, &handle);
    pam_result(status == PAM_SUCCESS ? handle : NULL, phase, "pam_start", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        return;
    status = pam_set_item(handle, PAM_RUSER, user);
    pam_result(handle, phase, "pam_set_item(PAM_RUSER)", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        goto finish;

    status = pam_authenticate(handle, PAM_DISALLOW_NULL_AUTHTOK);
    pam_result(handle, phase, "pam_authenticate", status,
        correct_password ? PAM_SUCCESS : PAM_AUTH_ERR);
    check(data.password_prompts > 0, "authentication requests the fixture password");
    /* Module failures and conversation failures never count as valid denial. */
    if (!correct_password || status != PAM_SUCCESS ||
        data.password_prompts == 0 || data.errors != 0)
        goto finish;

    status = pam_get_item(handle, PAM_USER, &authenticated_user);
    pam_result(handle, phase, "pam_get_item(PAM_USER)", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        goto finish;
    check(authenticated_user != NULL && strcmp(authenticated_user, user) == 0,
        "PAM authenticated the requested disposable account");
    if (authenticated_user == NULL || strcmp(authenticated_user, user) != 0)
        goto finish;
    status = pam_acct_mgmt(handle, PAM_DISALLOW_NULL_AUTHTOK);
    pam_result(handle, phase, "pam_acct_mgmt", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        goto finish;
    credentials_attempted = true;
    status = pam_setcred(handle, PAM_ESTABLISH_CRED);
    pam_result(handle, phase, "pam_setcred(PAM_ESTABLISH_CRED)", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        goto finish;
    session_attempted = true;
    status = pam_open_session(handle, 0);
    pam_result(handle, phase, "pam_open_session", status, PAM_SUCCESS);

finish:
    transaction_status = status;
    /* Clean up partial attempts as well as successful sessions/credentials. */
    if (session_attempted) {
        status = pam_close_session(handle, 0);
        pam_result(handle, phase, "pam_close_session", status, PAM_SUCCESS);
    }
    if (credentials_attempted) {
        status = pam_setcred(handle, PAM_DELETE_CRED);
        pam_result(handle, phase, "pam_setcred(PAM_DELETE_CRED)", status, PAM_SUCCESS);
    }
    check(data.errors == 0, "the PAM conversation completes without error");
    /* pam_end's status describes the transaction, not a later cleanup call. */
    status = pam_end(handle, transaction_status);
    pam_result(NULL, phase, "pam_end", status, PAM_SUCCESS);
}

int main(int argc, char **argv)
{
    const char prefix[] = "darling-sudo-test-";
    char *correct, *wrong;

    if (argc != 5 || strncmp(argv[2], prefix, sizeof(prefix) - 1) != 0 ||
        argv[2][sizeof(prefix) - 1] == 0 || strlen(argv[2]) >= PAM_MAX_RESP_SIZE ||
        argv[1][0] == 0 || strchr(argv[1], '/') != NULL) {
        fprintf(stderr, "FAIL: usage: pam-contract SERVICE darling-sudo-test-NAME "
            "CORRECT_PASSWORD_FILE WRONG_PASSWORD_FILE\n");
        return 2;
    }
    correct = read_password(argv[3]);
    wrong = read_password(argv[4]);
    if (correct == NULL || wrong == NULL || strcmp(correct, wrong) == 0) {
        fprintf(stderr, "FAIL: fixture passwords must be different, nonempty private regular files\n");
        if (correct != NULL) { erase(correct, PAM_MAX_RESP_SIZE + 1); free(correct); }
        if (wrong != NULL) { erase(wrong, PAM_MAX_RESP_SIZE + 1); free(wrong); }
        return 2;
    }
    transaction(argv[1], argv[2], correct, true);
    transaction(argv[1], argv[2], wrong, false);
    erase(correct, PAM_MAX_RESP_SIZE + 1);
    erase(wrong, PAM_MAX_RESP_SIZE + 1);
    free(correct);
    free(wrong);
    printf("PAM_CONTRACT_RESULT checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
