/* Public-API controls for the explicitly approved paired saved-ID rule.
 * No saved-ID getter, private credential RPC, external command or installation
 * action is used. Each restoration challenge runs in its own forked child.
 * See README.md for the native observations, approved inference and limits.
 */
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#if defined(CREDENTIAL_SAVED_IDS_SYNTHETIC)
/* These build-only hooks cannot emit the guest success marker. */
extern int saved_ids_synthetic_image_path(char *, uint32_t *);
extern uint32_t saved_ids_synthetic_image_magic(void);
#define IMAGE_PATH saved_ids_synthetic_image_path
#define IMAGE_MAGIC() saved_ids_synthetic_image_magic()
#define RESULT_MARKER "SAVED_IDS_SYNTHETIC_RESULT"
#define SYNTHETIC 1
#elif defined(__APPLE__) && defined(__MACH__)
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#define IMAGE_PATH _NSGetExecutablePath
#define IMAGE_MAGIC() (_dyld_get_image_header(0) ? _dyld_get_image_header(0)->magic : 0)
#define RESULT_MARKER "CREDENTIAL_SAVED_IDS_RESULT"
#define SYNTHETIC 0
#else
#define RESULT_MARKER "CREDENTIAL_SAVED_IDS_RESULT"
#define SYNTHETIC 0
#endif

enum { ALTERNATE = 61001, UNRELATED = 61002, CHILD_SECONDS = 3, PARENT_SECONDS = 5 };
enum domain { USER_IDS, GROUP_IDS };
enum scenario { EFFECTIVE_ONLY, PAIR_TO_REAL, PAIR_UNCHANGED, INVALID_SECOND, SAVED_ONLY_REAL, REAL_ZERO };
static const uint32_t unchanged = UINT32_MAX;
static uid_t real_uid;
static gid_t real_gid;
static unsigned checks, failures;

struct ids { uid_t ruid, euid; gid_t rgid, egid; };
struct case_spec { const char *name; enum domain domain; enum scenario scenario; uint32_t challenge; bool accepts; };
static const struct case_spec cases[] = {
    {"uid-effective-only-restores-zero", USER_IDS, EFFECTIVE_ONLY, 0, true},
    {"gid-effective-only-restores-zero", GROUP_IDS, EFFECTIVE_ONLY, 0, true},
    {"uid-pair-to-real-rejects-zero", USER_IDS, PAIR_TO_REAL, 0, false},
    {"gid-pair-to-real-rejects-zero", GROUP_IDS, PAIR_TO_REAL, 0, false},
    {"uid-unchanged-pair-restores-alternate", USER_IDS, PAIR_UNCHANGED, ALTERNATE, true},
    {"uid-unchanged-pair-rejects-zero", USER_IDS, PAIR_UNCHANGED, 0, false},
    {"gid-unchanged-pair-restores-alternate", GROUP_IDS, PAIR_UNCHANGED, ALTERNATE, true},
    {"gid-unchanged-pair-rejects-zero", GROUP_IDS, PAIR_UNCHANGED, 0, false},
    {"uid-invalid-second-preserves-saved-zero", USER_IDS, INVALID_SECOND, 0, true},
    {"uid-invalid-second-rejects-alternate", USER_IDS, INVALID_SECOND, ALTERNATE, false},
    {"gid-invalid-second-preserves-saved-zero", GROUP_IDS, INVALID_SECOND, 0, true},
    {"gid-invalid-second-rejects-alternate", GROUP_IDS, INVALID_SECOND, ALTERNATE, false},
    {"uid-saved-only-real-denied-preserves-zero", USER_IDS, SAVED_ONLY_REAL, 0, true},
    {"uid-saved-only-real-denied-rejects-alternate", USER_IDS, SAVED_ONLY_REAL, ALTERNATE, false},
    {"gid-saved-only-real-denied-preserves-zero", GROUP_IDS, SAVED_ONLY_REAL, 0, true},
    {"gid-saved-only-real-denied-rejects-alternate", GROUP_IDS, SAVED_ONLY_REAL, ALTERNATE, false},
    {"uid-real-zero-temporary-restore", USER_IDS, REAL_ZERO, 0, true},
    {"gid-real-zero-temporary-restore", GROUP_IDS, REAL_ZERO, 0, true},
};

static bool check(bool okay, const char *description)
{
    ++checks;
    if (!okay) {
        ++failures;
        fprintf(stderr, "FAIL: %s\n", description);
    }
    return okay;
}

static struct ids snapshot(void)
{
    /* No other thread mutates this process. Separate public getters are not
     * represented as an atomic kernel snapshot. */
    return (struct ids){getuid(), geteuid(), getgid(), getegid()};
}

static bool equal(struct ids a, struct ids b)
{
    return a.ruid == b.ruid && a.euid == b.euid && a.rgid == b.rgid && a.egid == b.egid;
}

static void print_ids(const char *label, struct ids value)
{
    printf("%s ruid=%ju euid=%ju rgid=%ju egid=%ju\n", label,
        (uintmax_t)value.ruid, (uintmax_t)value.euid, (uintmax_t)value.rgid, (uintmax_t)value.egid);
}

static bool parse_identity(const char *text, uint32_t *output)
{
    if (!text || text[0] < '1' || text[0] > '9')
        return false;
    uint64_t value = 0;
    for (const unsigned char *p = (const unsigned char *)text; *p; ++p) {
        if (*p < '0' || *p > '9')
            return false;
        value = value * 10 + (*p - '0');
        if (value >= UINT32_MAX)
            return false;
    }
    if (value == ALTERNATE || value == UNRELATED)
        return false;
    *output = (uint32_t)value;
    return true;
}

static bool mach_magic(uint32_t value, bool file)
{
    return value == UINT32_C(0xfeedface) || value == UINT32_C(0xcefaedfe) ||
        value == UINT32_C(0xfeedfacf) || value == UINT32_C(0xcffaedfe) ||
        (file && (value == UINT32_C(0xcafebabe) || value == UINT32_C(0xbebafeca) ||
                  value == UINT32_C(0xcafebabf) || value == UINT32_C(0xbfbafeca)));
}

static bool installation_preconditions(void)
{
    struct utsname runtime;
    if (!check(uname(&runtime) == 0, "read public runtime identity"))
        return false;
    printf("CREDENTIAL_SAVED_IDS_RUNTIME sysname=%s release=%s machine=%s version=%s synthetic=%d\n",
        runtime.sysname, runtime.release, runtime.machine, runtime.version, SYNTHETIC);
    check(strcmp(runtime.sysname, "Darwin") == 0, "saved-ID execution requires the Darwin runtime");
#if defined(CREDENTIAL_SAVED_IDS_SYNTHETIC) || (defined(__APPLE__) && defined(__MACH__))
    check(mach_magic(IMAGE_MAGIC(), false), "loaded main image is Mach-O");
    char path[4096], resolved[4096];
    uint32_t capacity = sizeof(path);
    if (!check(IMAGE_PATH(path, &capacity) == 0 && path[0] == '/' &&
               memchr(path, '\0', sizeof(path)) != NULL,
               "read a bounded absolute executable path from the image API"))
        return false;
    if (!check(realpath(path, resolved) != NULL, "resolve the image API's executable path"))
        return false;
    int fd = open(resolved, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (!check(fd >= 0, "open the identified executable without following its final name"))
        return false;
    struct stat held, named;
    uint32_t magic = 0;
    bool metadata = fstat(fd, &held) == 0 && lstat(resolved, &named) == 0;
    check(metadata, "read held and named executable metadata");
    if (metadata) {
        printf("CREDENTIAL_SAVED_IDS_IMAGE path=%s dev=%ju ino=%ju size=%jd uid=%ju gid=%ju mode=%04o\n",
            resolved, (uintmax_t)held.st_dev, (uintmax_t)held.st_ino, (intmax_t)held.st_size,
            (uintmax_t)held.st_uid, (uintmax_t)held.st_gid, (unsigned)(held.st_mode & 07777));
        check(S_ISREG(held.st_mode) && S_ISREG(named.st_mode) && held.st_dev == named.st_dev &&
            held.st_ino == named.st_ino && held.st_uid == named.st_uid && held.st_gid == named.st_gid &&
            held.st_mode == named.st_mode, "the held executable matches its regular installed name");
        check(held.st_uid == 0 && held.st_gid == 0 && (held.st_mode & 07777) == 06755,
            "the installed executable is root:root with exact mode 6755");
    }
    check(pread(fd, &magic, sizeof(magic), 0) == sizeof(magic) && mach_magic(magic, true),
        "the held executable has a Mach-O image signature");
    check(close(fd) == 0, "release the installed-image descriptor before fork");
    check(issetugid() == 1, "the verified set-ID image entered with credential taint");
#else
    (void)mach_magic;
    check(false, "the production fixture must be built for a Darwin Mach-O target");
#endif
    struct ids initial = snapshot();
    print_ids("CREDENTIAL_SAVED_IDS_INITIAL", initial);
    check(real_uid != 0 && real_gid != 0 && initial.ruid == real_uid && initial.rgid == real_gid &&
        initial.euid == 0 && initial.egid == 0,
        "ordinary nonzero real IDs and set-ID effective zero are required before every case");
    return failures == 0;
}

static bool effective(enum domain domain, uint32_t identity, bool accepts, const char *label)
{
    struct ids before = snapshot(), expected = before;
    errno = 0;
    int result = domain == USER_IDS ? seteuid((uid_t)identity) : setegid((gid_t)identity);
    int error = errno;
    struct ids after = snapshot();
    printf("CREDENTIAL_SAVED_IDS_CALL step=%s api=%s value=%ju returned=%d errno=%d\n",
        label, domain == USER_IDS ? "seteuid" : "setegid", (uintmax_t)identity, result, error);
    print_ids("CREDENTIAL_SAVED_IDS_AFTER", after);
    if (accepts) {
        if (domain == USER_IDS) expected.euid = (uid_t)identity;
        else expected.egid = (gid_t)identity;
    }
    bool returned = check(accepts ? result == 0 : result == -1 && error == EPERM,
                          "effective setter returned the expected success or EPERM");
    bool unchanged_fields = check(equal(after, expected), "all four public IDs match the effective transition");
    return returned && unchanged_fields;
}

static bool pair(enum domain domain, uint32_t first, uint32_t second, bool accepts, const char *label)
{
    struct ids before = snapshot(), expected = before;
    errno = 0;
    int result = domain == USER_IDS ? setreuid((uid_t)first, (uid_t)second) :
                                     setregid((gid_t)first, (gid_t)second);
    int error = errno;
    struct ids after = snapshot();
    printf("CREDENTIAL_SAVED_IDS_CALL step=%s api=%s first=%jd second=%jd returned=%d errno=%d\n",
        label, domain == USER_IDS ? "setreuid" : "setregid",
        first == unchanged ? INTMAX_C(-1) : (intmax_t)first,
        second == unchanged ? INTMAX_C(-1) : (intmax_t)second, result, error);
    print_ids("CREDENTIAL_SAVED_IDS_AFTER", after);
    if (accepts && domain == USER_IDS) {
        if (first != unchanged) expected.ruid = (uid_t)first;
        if (second != unchanged) expected.euid = (uid_t)second;
    } else if (accepts) {
        if (first != unchanged) expected.rgid = (gid_t)first;
        if (second != unchanged) expected.egid = (gid_t)second;
    }
    bool returned = check(accepts ? result == 0 : result == -1 && error == EPERM,
                          "paired setter returned the expected success or EPERM");
    bool tuple = check(equal(after, expected), accepts ? "all four public IDs match the paired transition" :
        "a denied pair leaves all four public IDs unchanged");
    return returned && tuple;
}

static bool drop_group_authority(enum domain domain)
{
    if (domain == USER_IDS)
        return true;
    return effective(USER_IDS, (uint32_t)real_uid, true, "drop-uid-before-group-probe") &&
        check(geteuid() == real_uid && geteuid() != 0, "group restoration runs without effective UID zero");
}

static void execute_case(const struct case_spec *spec)
{
    uint32_t real = spec->domain == USER_IDS ? (uint32_t)real_uid : (uint32_t)real_gid;
    if (!check(equal(snapshot(), (struct ids){real_uid, 0, real_gid, 0}),
               "each child inherits the independent verified set-ID starting state"))
        return;
    if (spec->scenario == EFFECTIVE_ONLY) {
        if (!effective(spec->domain, real, true, "effective-only-temporary-drop") ||
            !drop_group_authority(spec->domain)) return;
    } else if (spec->scenario == PAIR_TO_REAL) {
        if (!pair(spec->domain, unchanged, real, true, "pair-effective-to-real") ||
            !drop_group_authority(spec->domain)) return;
    } else if (spec->scenario == REAL_ZERO) {
        if (!pair(spec->domain, 0, real, true, "privileged-real-zero-effective-ordinary") ||
            !drop_group_authority(spec->domain) ||
            !effective(spec->domain, 0, true, "restore-zero-through-real-id") ||
            !effective(spec->domain, real, true, "real-zero-temporary-drop") ||
            !effective(spec->domain, 0, true, "real-zero-temporary-restore")) return;
        if (spec->domain == GROUP_IDS)
            pair(USER_IDS, ALTERNATE, UNRELATED, false, "effective-gid-zero-is-not-uid-authority");
        return;
    } else {
        if (!effective(spec->domain, ALTERNATE, true, "prepare-alternate-effective-saved-zero") ||
            !drop_group_authority(spec->domain)) return;
        if (spec->scenario == PAIR_UNCHANGED) {
            if (!pair(spec->domain, unchanged, unchanged, true, "successful-all-unchanged-pair")) return;
        } else if (spec->scenario == INVALID_SECOND) {
            /* The first operand equals the previous effective ID and is allowed;
             * only the unrelated second operand makes this request fail. */
            if (!pair(spec->domain, ALTERNATE, UNRELATED, false, "invalid-second-no-partial-real-update")) return;
        } else {
            /* Zero is saved-only after the effective-only setup. The approved
             * development rule conservatively rejects it as a real operand. */
            if (!pair(spec->domain, 0, unchanged, false, "saved-only-real-conservative-refusal")) return;
        }
        if (!effective(spec->domain, real, true, "normalize-effective-to-real-before-challenge")) return;
    }
    effective(spec->domain, spec->challenge, spec->accepts, "independent-saved-authority-challenge");
}

struct receipt { uint32_t magic, index, checks, failures; };
static const uint32_t receipt_magic = UINT32_C(0x53494453);

static bool transfer(int fd, void *data, size_t size, bool writing)
{
    unsigned char *cursor = data;
    while (size) {
        ssize_t count = writing ? write(fd, cursor, size) : read(fd, cursor, size);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) return false;
        cursor += count;
        size -= (size_t)count;
    }
    return true;
}

static bool wait_bounded(pid_t child, int *status)
{
    struct timespec start, now, pause = {0, 10000000};
    if (clock_gettime(CLOCK_MONOTONIC, &start) != 0) {
        kill(child, SIGKILL);
    } else for (;;) {
        pid_t result = waitpid(child, status, WNOHANG);
        if (result == child) return true;
        if (result < 0) {
            if (errno == EINTR) continue;
            return false;
        }
        if (clock_gettime(CLOCK_MONOTONIC, &now) != 0 ||
            now.tv_sec - start.tv_sec >= PARENT_SECONDS) {
            fprintf(stderr, "FAIL: parent deadline expired for credential child\n");
            kill(child, SIGKILL);
            break;
        }
        nanosleep(&pause, NULL);
    }
    pid_t result;
    do { result = waitpid(child, status, 0); } while (result < 0 && errno == EINTR);
    return result == child;
}

static void run_case(unsigned index)
{
    int channel[2];
    if (!check(pipe(channel) == 0, "create the bounded child receipt pipe")) return;
    if (fcntl(channel[0], F_SETFD, FD_CLOEXEC) != 0 || fcntl(channel[1], F_SETFD, FD_CLOEXEC) != 0 ||
        fcntl(channel[0], F_SETFL, O_NONBLOCK) != 0) {
        close(channel[0]); close(channel[1]);
        check(false, "protect both child receipt descriptors"); return;
    }
    fflush(NULL);
    pid_t child = fork();
    if (child == 0) {
        close(channel[0]);
        checks = failures = 0;
        if (signal(SIGALRM, SIG_DFL) == SIG_ERR) _exit(2);
        alarm(CHILD_SECONDS);
        printf("CREDENTIAL_SAVED_IDS_CASE_BEGIN case=%s\n", cases[index].name);
        execute_case(&cases[index]);
        struct receipt record = {receipt_magic, index, checks, failures};
        printf("CREDENTIAL_SAVED_IDS_CASE_RESULT case=%s checks=%u failures=%u synthetic=%d\n",
            cases[index].name, checks, failures, SYNTHETIC);
        bool sent = transfer(channel[1], &record, sizeof(record), true);
        close(channel[1]);
        fflush(NULL);
        _exit(!sent ? 2 : failures ? 1 : 0);
    }
    close(channel[1]);
    if (!check(child > 0, "fork the independent credential case")) {
        close(channel[0]); return;
    }
    int status = 0;
    bool waited = wait_bounded(child, &status);
    struct receipt record = {0};
    bool received = transfer(channel[0], &record, sizeof(record), false);
    close(channel[0]);
    printf("CREDENTIAL_SAVED_IDS_CHILD case=%s waited=%d exited=%d exit=%d signal=%d receipt=%d\n",
        cases[index].name, waited, waited && WIFEXITED(status),
        waited && WIFEXITED(status) ? WEXITSTATUS(status) : -1,
        waited && WIFSIGNALED(status) ? WTERMSIG(status) : 0, received);
    bool complete = received && record.magic == receipt_magic && record.index == index && record.checks > 0;
    check(waited && WIFEXITED(status) && WEXITSTATUS(status) == 0 && complete && record.failures == 0,
        "exact child status and complete receipt both confirm the case");
    if (complete) { checks += record.checks; failures += record.failures; }
    check(equal(snapshot(), (struct ids){real_uid, 0, real_gid, 0}),
        "the parent retains its verified starting IDs after the isolated child");
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (SYNTHETIC)
        puts("SAVED_IDS_SYNTHETIC_HOST_CONTROL: never guest or native credential qualification");
    uint32_t uid, gid;
    if (argc != 3 || !parse_identity(argv[1], &uid) || !parse_identity(argv[2], &gid)) {
        fprintf(stderr, "FAIL: expected nonzero decimal real UID/GID, excluding 61001, 61002 and UINT32_MAX\n");
        return 2;
    }
    real_uid = (uid_t)uid;
    real_gid = (gid_t)gid;
    if (!check((uintmax_t)real_uid == uid && (uintmax_t)real_gid == gid, "identity operands fit public types") ||
        !installation_preconditions()) {
        printf("%s cases=0 checks=%u failures=%u preconditions=failed\n", RESULT_MARKER, checks, failures);
        return 2;
    }
    sigset_t unblocked;
    sigemptyset(&unblocked);
    sigaddset(&unblocked, SIGALRM);
    if (!check(sigprocmask(SIG_UNBLOCK, &unblocked, NULL) == 0 && signal(SIGALRM, SIG_DFL) != SIG_ERR,
               "enable the fixed process and child alarms")) return 2;
    alarm(90);
    unsigned count = (unsigned)(sizeof(cases) / sizeof(cases[0]));
    for (unsigned i = 0; i < count; ++i)
        run_case(i);
    alarm(0);
    printf("%s cases=%u checks=%u failures=%u preconditions=verified\n", RESULT_MARKER, count, checks, failures);
    return failures ? 1 : 0;
}
