/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exercise the configured sudoers PAM conversation with the ordinary
 * prefix's public, disabled group fixture. This tests refusal only. */
#include <config.h>
#include <pwd.h>
#include "auth/pam.c"

extern int sudo_conversation(int, const struct sudo_conv_message *,
    struct sudo_conv_reply *, struct sudo_conv_callback *);
extern int sudo_conversation_printf(int, const char *, ...);

/* display_lecture returns immediately with no callback. Fail if it ever
 * reaches the policy logging paths, which are outside this probe. */
bool log_warning(const struct sudoers_context *ctx, unsigned int flags, const char *fmt, ...) { abort(); }
bool log_warningx(const struct sudoers_context *ctx, unsigned int flags, const char *fmt, ...) { abort(); }

static unsigned prompts;

static int
observe(int count, const struct sudo_conv_message *msg, struct sudo_conv_reply *reply,
    struct sudo_conv_callback *callback)
{
    if (count != 1 || msg->msg_type != SUDO_CONV_PROMPT_ECHO_OFF ||
        strcmp(msg->msg, def_prompt) || ++prompts != 1)
        abort();
    return sudo_conversation(count, msg, reply, callback);
}

int
check_pam_refusal(const char *prompt, int cancel)
{
    const char *name = "darling-sudo-wide";
    struct passwd *pw = getpwnam(name);
    if (!pw || pw->pw_uid != 60021 || pw->pw_gid != 60021 ||
        !pw->pw_passwd || strcmp(pw->pw_passwd, "*"))
        return 40;

    pam_handle_t *handle = NULL;
    sudo_conv = observe;
    sudo_printf = sudo_conversation_printf;
    def_passwd_timeout.tv_sec = 5;
    def_prompt = prompt;
    int status = pam_start("sudo", name, &pam_conv, &handle);
    if (status != PAM_SUCCESS)
        return 41;
    status = pam_authenticate(handle, PAM_DISALLOW_NULL_AUTHTOK);
    if (pam_end(handle, status) != PAM_SUCCESS)
        return 42;
    if (status != PAM_AUTH_ERR || prompts != 1)
        return 43;
    return getpass_error == cancel ? 0 : 44;
}
