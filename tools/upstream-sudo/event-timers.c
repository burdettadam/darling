/*
 * Link with the configured, unmodified libsudo_util. This probe needs no
 * installation or privilege. For the Darling CLI build use
 *   "$DARLING_SRC/tools/upstream-sudo/darling-clang" -I"$BUILD_DIR" \
 *     -I"$SUDO_SRC/include" "$DARLING_SRC/tools/upstream-sudo/event-timers.c" \
 *     -L"$BUILD_DIR/lib/util/.libs" -lsudo_util \
 *     -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o event-timers
 * Run with the matching library and an external timeout (e.g. 5 seconds).
 */
#include <config.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#include <sudo_compat.h>
#include <sudo_event.h>
#include <sudo_util.h>

#define CHECK(test) do { if (!(test)) { \
    printf("FAIL line %d: %s\n", __LINE__, #test); \
    exit(1); \
} } while (0)

#ifdef CLOCK_UPTIME_RAW
# define ELAPSED_CLOCK CLOCK_UPTIME_RAW
#else
# define ELAPSED_CLOCK CLOCK_MONOTONIC
#endif

struct timer_check {
    unsigned int order;
    struct timespec delay;
    struct timespec start;
};

static unsigned int fired;

static void
on_timeout(int fd, int what, void *closure)
{
    const struct timer_check *expected = closure;
    const struct timespec tolerance = { 0, 1000000 };
    struct timespec end, elapsed, minimum;

    CHECK(fd == -1 && what == SUDO_EV_TIMEOUT);
    CHECK(++fired == expected->order);
    CHECK(clock_gettime(ELAPSED_CLOCK, &end) == 0);
    sudo_timespecsub(&end, &expected->start, &elapsed);
    /* Allow 1 ms for rounding between the event and elapsed clocks. */
    sudo_timespecsub(&expected->delay, &tolerance, &minimum);
    CHECK(sudo_timespeccmp(&elapsed, &minimum, >=));
}

struct wakeup {
    int pipefd[2];
    bool notified;
    bool received;
};

static volatile sig_atomic_t prior_called;

static void
prior_handler(int signo)
{
    prior_called = signo;
}

static void
check_restored_handler(void)
{
    struct sigaction restored;

    CHECK(sigaction(SIGALRM, NULL, &restored) == 0);
    CHECK(restored.sa_handler == prior_handler);
    CHECK((restored.sa_flags & (SA_SIGINFO | SA_RESTART)) == 0);
    CHECK(sigismember(&restored.sa_mask, SIGUSR2) == 1);
    CHECK(sigismember(&restored.sa_mask, SIGUSR1) == 0);
    CHECK(prior_called == 0);
    CHECK(raise(SIGALRM) == 0 && prior_called == SIGALRM);
    prior_called = 0;
}

static void
on_alarm(int signo, int what, void *closure)
{
    struct sudo_ev_siginfo_container *sc = closure;
    struct wakeup *state = sc->closure;

    CHECK(signo == SIGALRM && what == SUDO_EV_SIGINFO);
    CHECK(sc->siginfo && sc->siginfo->si_signo == SIGALRM);
    CHECK(!state->notified);
    state->notified = true;
    CHECK(write(state->pipefd[1], "R", 1) == 1);
}

static void
on_read(int fd, int what, void *closure)
{
    struct wakeup *state = closure;
    char byte;

    CHECK(fd == state->pipefd[0] && what == SUDO_EV_READ);
    CHECK(state->notified && !state->received);
    CHECK(read(fd, &byte, 1) == 1 && byte == 'R');
    state->received = true;
}

static void
check_command_alarm(struct sudo_event_base *base, struct sudo_event *reader,
    struct wakeup *state)
{
    const struct timespec limit = { 3, 0 };
    const struct timespec minimum = { 0, 999000000 };
    struct timespec start, end, elapsed;
    struct timespec earliest, latest, before, after, left = { -1, 0 };
    const int events = SUDO_EV_READ | SUDO_EV_TIMEOUT;
    struct itimerval pending;
    unsigned int remaining;

    /* Exercise libc alarm() as used by exec_pty and exec_nopty. Cancel a
       pending alarm before reusing the same signal event for a new one. */
    CHECK(alarm(30) == 0);
    remaining = alarm(0);
    CHECK(remaining > 0 && remaining <= 30);
    CHECK(getitimer(ITIMER_REAL, &pending) == 0);
    CHECK(pending.it_value.tv_sec == 0 && pending.it_value.tv_usec == 0);

    state->notified = state->received = false;
    CHECK(sudo_gettime_mono(&earliest) == 0);
    CHECK(sudo_ev_add(base, reader, &limit, false) == 0);
    CHECK(sudo_gettime_mono(&latest) == 0);
    CHECK(clock_gettime(ELAPSED_CLOCK, &start) == 0);
    CHECK(alarm(1) == 0);
    CHECK(sudo_ev_loop(base, SUDO_EVLOOP_ONCE) == 0);
    CHECK(state->notified && !state->received);
    CHECK(clock_gettime(ELAPSED_CLOCK, &end) == 0);
    sudo_timespecsub(&end, &start, &elapsed);
    CHECK(sudo_timespeccmp(&elapsed, &minimum, >=));
    CHECK(alarm(0) == 0);

    /* The signal woke the loop. The unread pipe must still have its
       original deadline. Bound both library clock samples so scheduling
       delays do not require a fixed tolerance. */
    CHECK(sudo_gettime_mono(&before) == 0);
    CHECK(sudo_ev_pending(reader, events, &left) == events);
    CHECK(sudo_gettime_mono(&after) == 0);
    CHECK(left.tv_sec >= 0 && left.tv_nsec >= 0 && left.tv_nsec < 1000000000);
    sudo_timespecadd(&earliest, &limit, &earliest);
    sudo_timespecadd(&latest, &limit, &latest);
    sudo_timespecsub(&earliest, &after, &earliest);
    sudo_timespecsub(&latest, &before, &latest);
    /* sudo_ev_pending reports zero for an overdue timer. */
    if (latest.tv_sec < 0)
        sudo_timespecclear(&latest);
    CHECK(sudo_timespeccmp(&left, &earliest, >=));
    CHECK(sudo_timespeccmp(&left, &latest, <=));
}

static void
check_alarm_wakeup(void)
{
    const struct itimerval alarm = { .it_value = { 0, 10000 } };
    const struct timespec limit = { 1, 0 };
    struct wakeup state = { 0 };
    struct sigaction prior = { 0 }, original, active;
    struct sudo_event_base *base = sudo_ev_base_alloc();
    struct sudo_event *signal_event, *reader;

    CHECK(base != NULL);
    /* Give the event library a distinct handler and mask to save. */
    prior.sa_handler = prior_handler;
    CHECK(sigemptyset(&prior.sa_mask) == 0);
    CHECK(sigaddset(&prior.sa_mask, SIGUSR2) == 0);
    CHECK(sigaction(SIGALRM, &prior, &original) == 0);

    /* Like exec_pty, use sudo's signal pipe and SIGINFO callback. */
    CHECK(pipe(state.pipefd) == 0);
    reader = sudo_ev_alloc(state.pipefd[0], SUDO_EV_READ, on_read, &state);
    signal_event = sudo_ev_alloc(SIGALRM, SUDO_EV_SIGINFO, on_alarm, &state);
    CHECK(reader && signal_event);
    CHECK(sudo_ev_add(base, reader, &limit, false) == 0);
    CHECK(sudo_ev_add(base, signal_event, NULL, false) == 0);
    CHECK(setitimer(ITIMER_REAL, &alarm, NULL) == 0);
    CHECK(sudo_ev_loop(base, SUDO_EVLOOP_ONCE) == 0);
    CHECK(state.notified && !state.received);
    CHECK(sudo_ev_loop(base, SUDO_EVLOOP_ONCE) == 0);
    CHECK(state.received && sudo_ev_pending(reader, SUDO_EV_TIMEOUT, NULL) == 0);
    check_command_alarm(base, reader, &state);
    CHECK(sudo_ev_del(base, signal_event) == 0);
    CHECK(sudo_ev_dispatch(base) == 1 && state.received);
    CHECK(sudo_ev_pending(reader, SUDO_EV_TIMEOUT, NULL) == 0);
    check_restored_handler();

    /* free_exec_closure frees the base while its signal event is registered. */
    CHECK(sudo_ev_add(base, signal_event, NULL, false) == 0);
    CHECK(sigaction(SIGALRM, NULL, &active) == 0);
    CHECK((active.sa_flags & (SA_SIGINFO | SA_RESTART)) == (SA_SIGINFO | SA_RESTART));
    sudo_ev_base_free(base);
    sudo_ev_free(reader);
    sudo_ev_free(signal_event);
    check_restored_handler();
    CHECK(sigaction(SIGALRM, &original, NULL) == 0);
    close(state.pipefd[0]);
    close(state.pipefd[1]);
}

static void
report_clock(void)
{
    struct timespec before, sample, after;
    long supported = sysconf(_SC_MONOTONIC_CLOCK);

    CHECK(clock_gettime(CLOCK_REALTIME, &before) == 0);
    CHECK(sudo_gettime_mono(&sample) == 0);
    CHECK(clock_gettime(CLOCK_REALTIME, &after) == 0);
    /* A bracketed sample is diagnostic only. Wall time can jump. */
    printf("_SC_MONOTONIC_CLOCK=%ld sudo_gettime_mono within realtime samples=%s\n",
        supported, sudo_timespeccmp(&before, &sample, <=) &&
        sudo_timespeccmp(&sample, &after, <=) ? "yes" : "no");
}

int
main(void)
{
    const struct timespec now = { 0, 0 };
    struct timer_check first = { .order = 1, .delay = { 0, 5000000 } };
    struct timer_check second = { .order = 2, .delay = { 0, 20000000 } };
    struct timer_check never = { 0 };
    struct sudo_event_base *base;
    struct sudo_event *a, *b, *c;

    report_clock();
    base = sudo_ev_base_alloc();
    CHECK(base != NULL);
    a = sudo_ev_alloc(-1, 0, on_timeout, &second);
    b = sudo_ev_alloc(-1, 0, on_timeout, &first);
    c = sudo_ev_alloc(-1, 0, on_timeout, &never);
    CHECK(a && b && c);

    /* Move the first deadline behind b and cancel a separate due timer. */
    CHECK(sudo_ev_add(base, a, &now, false) == 0);
    CHECK(clock_gettime(ELAPSED_CLOCK, &first.start) == 0);
    CHECK(sudo_ev_add(base, b, &first.delay, false) == 0);
    CHECK(clock_gettime(ELAPSED_CLOCK, &second.start) == 0);
    CHECK(sudo_ev_add(base, a, &second.delay, false) == 0);
    CHECK(sudo_ev_add(base, c, &now, false) == 0);
    CHECK(sudo_ev_del(base, c) == 0);
    CHECK(sudo_ev_pending(c, SUDO_EV_TIMEOUT, NULL) == 0);
    CHECK(sudo_ev_pending(a, SUDO_EV_TIMEOUT, NULL) == SUDO_EV_TIMEOUT);
    CHECK(sudo_ev_dispatch(base) == 1 && fired == 2);
    CHECK(sudo_ev_pending(a, SUDO_EV_TIMEOUT, NULL) == 0);
    CHECK(sudo_ev_pending(b, SUDO_EV_TIMEOUT, NULL) == 0);

    sudo_ev_free(a);
    sudo_ev_free(b);
    sudo_ev_free(c);
    sudo_ev_base_free(base);
    check_alarm_wakeup();
    puts("PASS event timers, alarm notification, read readiness and handler restoration");
    return 0;
}
