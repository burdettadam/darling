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
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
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
    puts("PASS event timer order, rescheduling and cancellation");
    return 0;
}
