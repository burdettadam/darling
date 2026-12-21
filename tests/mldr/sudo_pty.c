/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exercise the openpty and sudo_term_copy calls on two private terminals.
 * Only the optional lookup child takes a controlling terminal. */
#include <config.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
#ifdef __linux__
# include <pty.h>
#else
# include <libutil.h>
#endif
#include <sudo_compat.h>
#include <sudo_util.h>
#ifdef MLDR_TARGET_SUDO_TTY
# include <errno.h>
# include <signal.h>
# include <sys/stat.h>
# include <sys/wait.h>
# include <sudo.h>
#endif

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL line %d, %s\n", __LINE__, #expr); \
    return 1; \
} } while (0)

#ifdef MLDR_TARGET_SUDO_TTY
static int check_names(int source, const char *first, int follower, const char *second)
{
    const int terminals[] = { source, follower };
    const char *names[] = { first, second };
    char name[PATH_MAX];
    struct stat st;

    alarm(5);
    CHECK(setsid() > 0);
    CHECK(signal(SIGHUP, SIG_IGN) != SIG_ERR);
    errno = 0;
    CHECK(get_process_ttyname(name, sizeof(name)) == (dev_t)-1 && errno == ENOENT);
    for (int i = 0; i < 2; i++) {
        CHECK(ioctl(terminals[i], TIOCSCTTY, 0) == 0);
        CHECK(fstat(terminals[i], &st) == 0 && S_ISCHR(st.st_mode));
        name[0] = '\0';
        CHECK(get_process_ttyname(name, sizeof(name)) == st.st_rdev);
        CHECK(strcmp(name, names[i]) == 0);
        CHECK(ioctl(terminals[i], TIOCNOTTY, 0) == 0);
        errno = 0;
        CHECK(get_process_ttyname(name, sizeof(name)) == (dev_t)-1 && errno == ENOENT);
    }
    return 0;
}
#endif

int main(void)
{
    int master, source, leader, follower;
    char first[PATH_MAX] = {0}, second[PATH_MAX] = {0};
    struct termios from, to, observed;
    struct winsize size = { .ws_row = 37, .ws_col = 103 }, window = { .ws_row = 24, .ws_col = 80 };

    CHECK(openpty(&master, &source, first, NULL, NULL) == 0);
    CHECK(openpty(&leader, &follower, second, NULL, NULL) == 0);
    CHECK(first[0] && second[0] && strcmp(first, second) != 0);
    CHECK(tcgetattr(source, &from) == 0 && tcgetattr(follower, &to) == 0);
    from.c_lflag |= ECHO;
    from.c_cc[VERASE] = 8;
    to.c_lflag &= ~ECHO;
    to.c_cc[VERASE] = 127;
    CHECK(cfsetispeed(&from, B19200) == 0 && cfsetospeed(&from, B19200) == 0);
    CHECK(cfsetispeed(&to, B9600) == 0 && cfsetospeed(&to, B9600) == 0);
    CHECK(tcsetattr(source, TCSANOW, &from) == 0 && tcsetattr(follower, TCSANOW, &to) == 0);
    CHECK(ioctl(source, TIOCSWINSZ, &size) == 0);
    CHECK(ioctl(follower, TIOCSWINSZ, &window) == 0);
    CHECK(tcgetattr(source, &observed) == 0);
    CHECK(cfgetospeed(&observed) == B19200 && cfgetispeed(&observed) == B19200);
    CHECK(tcgetattr(follower, &observed) == 0);
    CHECK(cfgetospeed(&observed) == B9600 && cfgetispeed(&observed) == B9600);
    CHECK(!(observed.c_lflag & ECHO) && observed.c_cc[VERASE] == 127);

    CHECK(sudo_term_copy(source, leader));
    CHECK(tcgetattr(follower, &observed) == 0);
    CHECK((observed.c_lflag & ECHO) && observed.c_cc[VERASE] == 8);
    CHECK(ioctl(follower, TIOCGWINSZ, &window) == 0);
    CHECK(window.ws_row == size.ws_row && window.ws_col == size.ws_col);
#if defined(TCSASOFT) && TCSASOFT
    CHECK(cfgetospeed(&observed) == B9600 && cfgetispeed(&observed) == B9600);
#endif
#ifdef MLDR_TARGET_SUDO_TTY
    pid_t child = fork(), result;
    int status;
    CHECK(child >= 0);
    if (child == 0)
        _exit(check_names(source, first, follower, second));
    do {
        result = waitpid(child, &status, 0);
    } while (result == -1 && errno == EINTR);
    CHECK(result == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    puts("PASS sudo controlling terminal lookup across two pairs");
#endif
    CHECK(close(follower) == 0 && close(leader) == 0);
    CHECK(close(source) == 0 && close(master) == 0);
    puts("PASS sudo terminal copy between two openpty pairs");
    return 0;
}
