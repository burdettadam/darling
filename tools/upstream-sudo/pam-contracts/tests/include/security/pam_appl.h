/* Test-only interface: never use this header for a guest or installed binary. */
#ifndef DARLING_PAM_DRIVER_CONTROL
#error This stand-in PAM interface is only for the explicit host driver controls
#endif
#ifndef DARLING_PAM_CONTROL_INTERFACE_H
#define DARLING_PAM_CONTROL_INTERFACE_H

typedef struct pam_handle pam_handle_t;
struct pam_message { int msg_style; const char *msg; };
struct pam_response { char *resp; int resp_retcode; };
struct pam_conv {
    int (*conv)(int, const struct pam_message **, struct pam_response **, void *);
    void *appdata_ptr;
};
/* Local symbolic values exercise the driver, not an implementation's PAM ABI. */
enum { PAM_SUCCESS, PAM_OPEN_ERR, PAM_BUF_ERR, PAM_CONV_ERR, PAM_AUTH_ERR,
    PAM_SYSTEM_ERR, PAM_USER, PAM_RUSER, PAM_DISALLOW_NULL_AUTHTOK,
    PAM_ESTABLISH_CRED, PAM_DELETE_CRED, PAM_PROMPT_ECHO_OFF, PAM_PROMPT_ECHO_ON,
    PAM_ERROR_MSG, PAM_TEXT_INFO, PAM_TTY, PAM_USER_UNKNOWN, PAM_PERM_DENIED };
#define PAM_MAX_RESP_SIZE 512
#define PAM_MAX_NUM_MSG 32

int pam_start(const char *, const char *, const struct pam_conv *, pam_handle_t **);
int pam_set_item(pam_handle_t *, int, const void *);
int pam_get_item(const pam_handle_t *, int, const void **);
int pam_authenticate(pam_handle_t *, int);
int pam_acct_mgmt(pam_handle_t *, int);
int pam_setcred(pam_handle_t *, int);
int pam_open_session(pam_handle_t *, int);
int pam_close_session(pam_handle_t *, int);
int pam_end(pam_handle_t *, int);
const char *pam_strerror(const pam_handle_t *, int);
#endif
