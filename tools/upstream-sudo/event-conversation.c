/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Drive the unmodified sudo conversation and tgetpass objects on a
 * disposable controlling terminal. The optional PAM case requires denial. */
#include <config.h>
#include <sys/wait.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>
#ifdef __APPLE__
#include <util.h>
#else
#include <pty.h>
#include <utmp.h>
#endif
#include <sudo.h>
#include <sudo_plugin.h>
#include <sudo_plugin_int.h>

int sudo_debug_instance = SUDO_DEBUG_INSTANCE_INITIALIZER;
unsigned int tgetpass_flags;
static const char prompt[] = "Input?";
static const char sample[] = "ordinary-pty-test";
static volatile sig_atomic_t interrupted;

static void
on_interrupt(int signo)
{
    interrupted = signo;
}

static int
ask(int slave, int cancel)
{
#ifdef DARLING_TEST_PAM_REFUSAL
    extern int check_pam_refusal(const char *, int);
#else
    struct sudo_conv_message message = { SUDO_CONV_PROMPT_ECHO_OFF, 5, prompt };
    struct sudo_conv_reply reply = { 0 };
#endif
    struct sigaction action = { .sa_handler = on_interrupt }, after;
    sigset_t mask;
    if (login_tty(slave) || tcgetpgrp(STDIN_FILENO) != getpid() ||
        sigemptyset(&mask) || sigprocmask(SIG_SETMASK, &mask, NULL) ||
        sigemptyset(&action.sa_mask) || sigaction(SIGINT, &action, NULL))
        return 10;
#ifdef DARLING_TEST_PAM_REFUSAL
    int rc = check_pam_refusal(prompt, cancel);
#else
    int rc = sudo_conversation(1, &message, &reply, NULL);
#endif
    if (sigaction(SIGINT, NULL, &after) || after.sa_handler != on_interrupt)
        return 11;
#ifdef DARLING_TEST_PAM_REFUSAL
    if (rc)
        return rc;
    return interrupted == (cancel ? SIGINT : 0) ? 0 : 12;
#else
    if (cancel)
        return rc == -1 && !reply.reply && interrupted == SIGINT ? 0 : 12;
    if (rc || !reply.reply || interrupted || strcmp(reply.reply, sample))
        return 13;
    freezero(reply.reply, strlen(reply.reply));
    return 0;
#endif
}

static int
answer(int master, int slave, const struct termios *saved, int cancel)
{
    struct termios term;
    char received[sizeof(prompt) - 1];
    size_t offset = 0;
    while (offset < sizeof(received)) {
        ssize_t n = read(master, received + offset, sizeof(received) - offset);
        if (n <= 0)
            return 21;
        offset += n;
    }
    if (memcmp(received, prompt, sizeof(received)) || tcgetattr(slave, &term) ||
        (term.c_lflag & ECHO))
        return 22;
    if (cancel) {
        /* An interrupted partial line must not reach the next prompt. */
        if (write(master, "discard", 7) != 7 || write(master, &saved->c_cc[VINTR], 1) != 1)
            return 23;
    } else if (write(master, sample, sizeof(sample) - 1) != sizeof(sample) - 1 ||
        write(master, "\n", 1) != 1)
        return 24;
    return 0;
}

static int
attempt(int master, int slave, const struct termios *saved, int cancel)
{
    if (fcntl(master, F_SETFL, 0))
        return 19;
    pid_t child = fork();
    if (child < 0)
        return 20;
    if (!child) {
        close(master);
        _exit(ask(slave, cancel));
    }
    int status;
    struct termios term;
    int rc = answer(master, slave, saved, cancel);
    if (rc)
        kill(child, SIGKILL);
    if (waitpid(child, &status, 0) != child)
        return 25;
    if (rc)
        return rc;
    if (!WIFEXITED(status))
        return 25;
    if (WEXITSTATUS(status))
        return WEXITSTATUS(status);
    if (tcgetattr(slave, &term) || term.c_iflag != saved->c_iflag ||
        term.c_oflag != saved->c_oflag || term.c_cflag != saved->c_cflag ||
        term.c_lflag != saved->c_lflag || memcmp(term.c_cc, saved->c_cc, sizeof(term.c_cc)))
        return 26;
    /* Only the prompt's line ending can remain on the private master. */
    if (fcntl(master, F_SETFL, O_NONBLOCK))
        return 29;
    char buf[128];
    ssize_t n;
    size_t lines = 0;
    while ((n = read(master, buf, sizeof(buf))) > 0) {
        for (ssize_t i = 0; i < n; i++) {
            if (buf[i] == '\n')
                lines++;
            else if (buf[i] != '\r')
                return 27;
        }
    }
    return n < 0 && errno == EAGAIN && lines == 1 ? 0 : 28;
}

int
main(void)
{
    struct termios saved;
    int master, slave;
    if (!getuid() || geteuid() != getuid() || getgid() != getegid() ||
        openpty(&master, &slave, NULL, NULL, NULL) || tcgetattr(slave, &saved) ||
        (saved.c_lflag & (ECHO | ISIG | ICANON)) != (ECHO | ISIG | ICANON))
        return 2;
    alarm(20);
    int rc = attempt(master, slave, &saved, 1);
    if (!rc)
        rc = attempt(master, slave, &saved, 0);
    return rc;
}
