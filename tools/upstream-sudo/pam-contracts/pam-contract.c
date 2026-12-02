/*
 * Password PAM acceptance diagnostic using disposable guest fixtures.
 * Public interface sources and prerequisites are in ../AUTHENTICATION.md.
 * Uses an explicitly installed service; no authentication implementation here.
 */
#define _POSIX_C_SOURCE 200809L
#ifndef _DARWIN_C_SOURCE
#define _DARWIN_C_SOURCE 1
#endif
#include <security/pam_appl.h>
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utmpx.h>
#ifdef __APPLE__
#include <util.h>
#else
#include <pty.h>
#endif

static unsigned checks, failures;

struct terminal_fixture {
    int master, slave;
    char name[128];
};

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

static bool active_accounting(const char *terminal, struct utmpx *copy)
{
    struct utmpx query = {0}, *entry;
    bool found;
    if (strlen(terminal) >= sizeof(query.ut_line))
        return false;
    memcpy(query.ut_line, terminal, strlen(terminal) + 1);
    setutxent();
    entry = getutxline(&query);
    found = entry != NULL;
    if (found)
        *copy = *entry;
    endutxent();
    return found;
}

static bool same_accounting(const struct utmpx *left, const struct utmpx *right)
{
    return left->ut_type == right->ut_type && left->ut_pid == right->ut_pid &&
        memcmp(left->ut_id, right->ut_id, sizeof(left->ut_id)) == 0 &&
        memcmp(left->ut_user, right->ut_user, sizeof(left->ut_user)) == 0 &&
        memcmp(left->ut_line, right->ut_line, sizeof(left->ut_line)) == 0;
}

static bool closed_accounting(const struct utmpx *opened)
{
    bool found = false;
    struct utmpx *entry;
    setutxent();
    while ((entry = getutxent()) != NULL) {
        if (entry->ut_type == DEAD_PROCESS && entry->ut_pid == opened->ut_pid &&
            memcmp(entry->ut_id, opened->ut_id, sizeof(entry->ut_id)) == 0) {
            found = true;
            break;
        }
    }
    endutxent();
    return found;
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
    const char *phase, int expected_authentication, int expected_account,
    const struct terminal_fixture *terminal)
{
    struct conversation data = {user, password, 0, 0};
    struct pam_conv conversation = {converse, &data};
    pam_handle_t *handle = NULL;
    const void *authenticated_user = NULL;
    bool credentials_attempted = false, session_attempted = false;
    struct utmpx before = {0}, opened = {0}, after = {0};
    bool had_before = false, had_opened = false;
    int status, transaction_status;

    if (terminal != NULL)
        had_before = active_accounting(terminal->name, &before);
    if (had_before && before.ut_type != USER_PROCESS) {
        check(false, "the disposable PTY has no preexisting login-process record");
        return;
    }

    status = pam_start(service, user, &conversation, &handle);
    pam_result(status == PAM_SUCCESS ? handle : NULL, phase, "pam_start", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        return;
    status = pam_set_item(handle, PAM_RUSER, user);
    pam_result(handle, phase, "pam_set_item(PAM_RUSER)", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        goto finish;
    if (terminal != NULL) {
        status = pam_set_item(handle, PAM_TTY, terminal->name);
        pam_result(handle, phase, "pam_set_item(PAM_TTY)", status, PAM_SUCCESS);
        if (status != PAM_SUCCESS)
            goto finish;
    }

    status = pam_authenticate(handle, PAM_DISALLOW_NULL_AUTHTOK);
    pam_result(handle, phase, "pam_authenticate", status, expected_authentication);
    check(data.password_prompts > 0, "authentication requests the fixture password");
    /* Module failures and conversation failures never count as valid denial. */
    if (expected_authentication != PAM_SUCCESS || status != PAM_SUCCESS ||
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
    pam_result(handle, phase, "pam_acct_mgmt", status, expected_account);
    if (expected_account != PAM_SUCCESS || status != PAM_SUCCESS)
        goto finish;
    credentials_attempted = true;
    status = pam_setcred(handle, PAM_ESTABLISH_CRED);
    pam_result(handle, phase, "pam_setcred(PAM_ESTABLISH_CRED)", status, PAM_SUCCESS);
    if (status != PAM_SUCCESS)
        goto finish;
    session_attempted = true;
    status = pam_open_session(handle, 0);
    pam_result(handle, phase, "pam_open_session", status, PAM_SUCCESS);
    if (terminal != NULL && status == PAM_SUCCESS) {
        had_opened = active_accounting(terminal->name, &opened);
        check(had_opened && opened.ut_type == USER_PROCESS && opened.ut_pid == getpid() &&
            strlen(user) < sizeof(opened.ut_user) && strncmp(opened.ut_user, user, sizeof(opened.ut_user)) == 0,
            "the real session module records this user and process on the fixture terminal");
    }

finish:
    transaction_status = status;
    /* Clean up partial attempts as well as successful sessions/credentials. */
    if (session_attempted) {
        status = pam_close_session(handle, 0);
        pam_result(handle, phase, "pam_close_session", status, PAM_SUCCESS);
    }
    if (terminal != NULL) {
        bool had_after = active_accounting(terminal->name, &after);
        check(had_before ? had_after && same_accounting(&before, &after) : !had_after,
            "the transaction restores the prior active terminal-accounting state");
        if (session_attempted && had_opened && !had_before)
            check(closed_accounting(&opened), "the new session is recorded as a dead process after close");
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
    bool account_matrix = false, accounting = false;
    struct terminal_fixture terminal = {-1, -1, {0}};

    if (argc < 5 || strncmp(argv[2], prefix, sizeof(prefix) - 1) != 0 ||
        argv[2][sizeof(prefix) - 1] == 0 || strlen(argv[2]) >= PAM_MAX_RESP_SIZE ||
        argv[1][0] == 0 || strchr(argv[1], '/') != NULL) {
        fprintf(stderr, "FAIL: usage: pam-contract SERVICE darling-sudo-test-NAME "
            "CORRECT_PASSWORD_FILE WRONG_PASSWORD_FILE [--fixture-accounts] [--utmpx-session]\n");
        return 2;
    }
    for (int index = 5; index < argc; ++index) {
        if (strcmp(argv[index], "--fixture-accounts") == 0 && !account_matrix)
            account_matrix = true;
        else if (strcmp(argv[index], "--utmpx-session") == 0 && !accounting)
            accounting = true;
        else {
            fprintf(stderr, "FAIL: unsupported or repeated PAM fixture option\n");
            return 2;
        }
    }
    correct = read_password(argv[3]);
    wrong = read_password(argv[4]);
    if (correct == NULL || wrong == NULL || strcmp(correct, wrong) == 0) {
        fprintf(stderr, "FAIL: fixture passwords must be different, nonempty private regular files\n");
        if (correct != NULL) { erase(correct, PAM_MAX_RESP_SIZE + 1); free(correct); }
        if (wrong != NULL) { erase(wrong, PAM_MAX_RESP_SIZE + 1); free(wrong); }
        return 2;
    }
    if (account_matrix || accounting) {
        check(getuid() != 0 && geteuid() == 0,
            "the extended PAM fixture enters through ordinary-to-root guest set-ID execution");
        if (failures)
            goto finish;
    }
    if (accounting) {
        check(openpty(&terminal.master, &terminal.slave, NULL, NULL, NULL) == 0,
            "the PAM session fixture creates an actual pseudo-terminal");
        if (failures)
            goto finish;
        check(ttyname_r(terminal.slave, terminal.name, sizeof(terminal.name)) == 0 &&
            strlen(terminal.name) < sizeof(((struct utmpx *)0)->ut_line),
            "the actual terminal name fits the public accounting field");
        if (failures)
            goto finish;
    }
    transaction(argv[1], argv[2], correct, "correct-password", PAM_SUCCESS, PAM_SUCCESS,
        accounting ? &terminal : NULL);
    transaction(argv[1], argv[2], wrong, "wrong-password", PAM_AUTH_ERR, PAM_SUCCESS,
        accounting ? &terminal : NULL);
    if (account_matrix) {
        char name[PAM_MAX_RESP_SIZE];
        bool names_fit = strlen(argv[2]) + sizeof("-unknown") <= sizeof(name);
        check(names_fit, "fixture account names fit the PAM input bound");
        if (!names_fit)
            goto finish;
        snprintf(name, sizeof(name), "%s-locked", argv[2]);
        transaction(argv[1], name, correct, "locked-password", PAM_AUTH_ERR, PAM_SUCCESS,
            accounting ? &terminal : NULL);
        snprintf(name, sizeof(name), "%s-unknown", argv[2]);
        transaction(argv[1], name, correct, "unknown-user", PAM_USER_UNKNOWN, PAM_SUCCESS,
            accounting ? &terminal : NULL);
        snprintf(name, sizeof(name), "%s-shell", argv[2]);
        transaction(argv[1], name, correct, "denied-shell", PAM_SUCCESS, PAM_PERM_DENIED,
            accounting ? &terminal : NULL);
    }
finish:
    if (terminal.master >= 0)
        check(close(terminal.master) == 0, "the PAM fixture master terminal closes");
    if (terminal.slave >= 0)
        check(close(terminal.slave) == 0, "the PAM fixture slave terminal closes");
    erase(correct, PAM_MAX_RESP_SIZE + 1);
    erase(wrong, PAM_MAX_RESP_SIZE + 1);
    free(correct);
    free(wrong);
    printf("PAM_CONTRACT_RESULT checks=%u failures=%u account_matrix=%s session_accounting=%s\n",
        checks, failures, account_matrix ? "requested" : "unrequested", accounting ? "utmpx" : "unrequested");
    return failures ? 1 : 0;
}
