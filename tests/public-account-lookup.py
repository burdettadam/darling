"""Run Libinfo's file user parser and lookup against disposable host streams."""
import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--cc', default='cc')
parser.add_argument('--source', type=Path, required=True)
args = parser.parse_args()
source = args.source.read_text()
validate = source[source.index('static int\n_fsi_validate('):source.index('/* netgroup support */')]
start = source.index('/* USERS */')
end = source.index('/* GROUPS */', start)
fixture = r"""
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <time.h>

typedef int si_item_t, si_mod_t, si_list_t;
#define TARGET_OS_IPHONE 1
#define TARGET_OS_SIMULATOR 0
#define SEL_NAME 1
#define SEL_NUMBER 2
#define SEL_ALL 3
#define CATEGORY_USER 1
#define VALIDATION_MASTER_PASSWD 1
#define VALIDATION_PASSWD 2
#define _PATH_MASTERPASSWD "private"
#define _PATH_PASSWD "public"
#define forever for (;;)
#define string_equal(a,b) (strcmp((a),(b)) == 0)
#define si_list_add(a,b) ((void)(a),(b))
#define si_item_release(a) ((void)(a))
static int root, failure, public_reads, private_reads, value;
static const char *public_row;
static char field[32];
static uint64_t stamp;
static FILE *open_account(const char *path, const char *mode) {
    assert(!strcmp(mode, "r"));
    int master = !strcmp(path, "private");
    if (master) {
        ++private_reads;
        if (failure) { errno = failure; return NULL; }
    } else {
        assert(!strcmp(path, "public"));
        ++public_reads;
    }
    FILE *f = tmpfile();
    assert(f);
    fputs(master ? "test:private-marker:501:20::0:0:Test:/home:/bin/sh" : public_row, f);
    rewind(f);
    return f;
}
#define fopen open_account
#define geteuid() (root ? 0 : 501)
static void _fsi_get_validation(si_mod_t *si, int type, const char *path, FILE *f, uint64_t *a, uint64_t *b) {
    (void)si; (void)path; (void)f; *a = 1; *b = type;
}
static char *_fsi_get_line(FILE *f) {
    char *s = NULL; size_t length = 0;
    if (getline(&s, &length, f) >= 0) return s;
    free(s);
    return NULL;
}
static char **_fsi_tokenize(char *s, const char *sep, int keep, int *count) {
    (void)keep;
    char **out = calloc(16, sizeof(char *));
    assert(out);
    while (s && *count < 16) out[(*count)++] = strsep(&s, sep);
    return out;
}
#define LI_ils_create(fmt,si,cat,v,a,b,n,p,u,g,c,cl,ge,d,sh,ex) \
    ((void)(si),(void)(a),(void)(c),(void)(ex),assert((u)==501 && (g)==20), \
     assert(!strcmp(d,"/home") && !strcmp(sh,"/bin/sh")), \
     strcpy(field,(p)),stamp=(b),&value)
"""
main = r"""
int main(void) {
    si_mod_t si = 0;
    public_row = "test:public-marker:501:20:Test:/home:/bin/sh";
    assert(_fsi_get_user(&si, "test", 0, SEL_NAME) == &value);
    assert(!private_reads && public_reads == 1 && stamp == VALIDATION_PASSWD);
    assert(!strcmp(field, "public-marker"));
    root = 1;
    assert(_fsi_get_user(&si, NULL, 501, SEL_NUMBER) == &value);
    assert(!strcmp(field, "private-marker") && stamp == VALIDATION_MASTER_PASSWD);
    failure = EACCES;
    assert(_fsi_get_user(&si, "test", 0, SEL_NAME) == &value);
    assert(!strcmp(field, "*") && stamp == UINT64_MAX);
    assert(!_fsi_validate(&si, CATEGORY_USER, 0, stamp));
    failure = 0;
    assert(_fsi_get_user(&si, NULL, 501, SEL_NUMBER) == &value);
    assert(!strcmp(field, "private-marker"));
    failure = EACCES;
    assert(!_fsi_get_user(&si, "other", 0, SEL_NAME));
    public_row = "test:bad:501:20::0:0:Test:/home:/bin/sh";
    assert(!_fsi_get_user(&si, "test", 0, SEL_NAME));
    int reads = public_reads;
    failure = EIO;
    assert(!_fsi_get_user(&si, "test", 0, SEL_NAME) && public_reads == reads);
    failure = ENOENT;
    assert(!_fsi_get_user(&si, "test", 0, SEL_NAME) && public_reads == reads);
    puts("PASS: public identity on private read denial, no password or reusable validation");
}
"""
with tempfile.TemporaryDirectory() as directory:
    exe = Path(directory) / 'lookup'
    subprocess.run((shlex.split(args.cc) or ['cc']) + ['-std=gnu11', '-Wall', '-Wextra', '-Werror',
                   '-x', 'c', '-', '-o', str(exe)], text=True, input=fixture + validate.replace('uint64_t va,', 'uint64_t va __attribute__((unused)),') + source[start:end] + main,
                   check=True, timeout=20)
    subprocess.run([str(exe)], check=True, timeout=5)
