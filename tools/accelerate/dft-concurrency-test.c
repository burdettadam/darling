// SPDX-License-Identifier: GPL-3.0-or-later
// Shared immutable setups exercised concurrently, and reused after fork.
#include <vDSP/vDSP.h>
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); return 1; } } while (0)
enum { N = 960, H = N/2, THREADS = 4 };
struct setups { vDSP_DFT_Setup cf, ci, rf, ri; };
struct worker { struct setups *s; int id, failed; };

static int exercise(const struct setups *s, int id) {
    float r[N], i[N], a[N], b[N];
    for (int repeat = 0; repeat < 5; ++repeat) {
        for (int j = 0; j < N; ++j) {
            r[j] = sinf(.13f*j + .11f*id + repeat);
            i[j] = cosf(.09f*j + .07f*repeat);
            a[j] = b[j] = -1234;
        }
        vDSP_DFT_Execute(s->cf, r, i, a, b);
        // Check an independent forward reference, not only a round trip.
        const double pi = acos(-1.0);
        for (int k = 0; k < N; k += 97) {
            double re = 0, im = 0;
            for (int j = 0; j < N; ++j) {
                double t = -2*pi*k*j/N;
                re += r[j]*cos(t)-i[j]*sin(t);
                im += r[j]*sin(t)+i[j]*cos(t);
            }
            CHECK(fabs(a[k]-re) < 1e-3 && fabs(b[k]-im) < 1e-3);
        }
        vDSP_DFT_Execute(s->ci, a, b, a, b);
        for (int j = 0; j < N; ++j)
            CHECK(fabs(a[j]/N-r[j]) < 1e-5 && fabs(b[j]/N-i[j]) < 1e-5);
        for (int j = H; j < N; ++j) a[j] = b[j] = -1234;
        vDSP_DFT_Execute(s->rf, r, i, a, b);
        for (int k = 0; k <= H; k += 60) {
            double re = 0, im = 0;
            for (int j = 0; j < H; ++j) {
                double t = -2*pi*k*(2*j)/N, u = t-2*pi*k/N;
                re += 2*(r[j]*cos(t)+i[j]*cos(u));
                im += 2*(r[j]*sin(t)+i[j]*sin(u));
            }
            CHECK(fabs((k==H ? b[0] : a[k])-re) < 1e-3);
            if (k > 0 && k < H) CHECK(fabs(b[k]-im) < 1e-3);
        }
        vDSP_DFT_Execute(s->ri, a, b, a, b);
        for (int j = 0; j < H; ++j)
            CHECK(fabs(a[j]/(2*N)-r[j]) < 1e-5 && fabs(b[j]/(2*N)-i[j]) < 1e-5);
        for (int j = H; j < N; ++j) CHECK(a[j] == -1234 && b[j] == -1234);
    }
    return 0;
}
static void *run(void *arg) {
    struct worker *w = arg;
    w->failed = exercise(w->s, w->id);
    return NULL;
}
int main(void) {
    struct setups s = {
        vDSP_DFT_zop_CreateSetup(NULL,N,vDSP_DFT_FORWARD),
        vDSP_DFT_zop_CreateSetup(NULL,N,vDSP_DFT_INVERSE),
        vDSP_DFT_zrop_CreateSetup(NULL,N,vDSP_DFT_FORWARD),
        vDSP_DFT_zrop_CreateSetup(NULL,N,vDSP_DFT_INVERSE)
    };
    CHECK(s.cf && s.ci && s.rf && s.ri);
    pthread_t threads[THREADS];
    struct worker workers[THREADS];
    for (int j = 0; j < THREADS; ++j) {
        workers[j] = (struct worker){&s, j, 0};
        CHECK(pthread_create(&threads[j], NULL, run, &workers[j]) == 0);
    }
    for (int j = 0; j < THREADS; ++j) {
        CHECK(pthread_join(threads[j], NULL) == 0);
        CHECK(!workers[j].failed);
    }
    // No application threads are active when forking; do not claim
    // async-signal-safe execution after a multithreaded fork.
    pid_t child = fork();
    CHECK(child >= 0);
    if (child == 0) _exit(exercise(&s, THREADS));
    int status = 0;
    CHECK(waitpid(child, &status, 0) == child);
    CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    CHECK(!exercise(&s, THREADS+1));
    vDSP_DFT_DestroySetup(s.cf); vDSP_DFT_DestroySetup(s.ci);
    vDSP_DFT_DestroySetup(s.rf); vDSP_DFT_DestroySetup(s.ri);
    puts("PASS shared DFT setups: forward reference, in-place inverse, padding, threads and fork");
    return 0;
}
