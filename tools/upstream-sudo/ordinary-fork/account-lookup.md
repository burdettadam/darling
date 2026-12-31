Run `account-lookup` only in the disposable account fixture, with UID and GID
1000 and an existing protected `/etc/master.passwd`. Supply the fixture's
public user name. Each invocation exercises one API in a fresh process,
without printing account records or accepting authentication input.

Build with the existing cross compiler wrapper and the SDK and installed
libraries matching the guest image. Use the same `DARLING_SRC`,
`DARLING_PREFIX`, `BUILD_DIR` and signing tool as the cached sudo build.

```sh
tools/upstream-sudo/darling-clang -Wall -Wextra -Werror -O2 \
  -L"$DARLING_PREFIX/libexec/darling/usr/lib" \
  -L"$DARLING_PREFIX/libexec/darling/usr/lib/system" \
  tools/upstream-sudo/ordinary-fork/account-lookup.c -o account-lookup
"$SIGNER" account-lookup
```

Stage the binary as an ordinary executable in the isolated test image.

```sh
account-lookup --ordinary ordinary caller
account-lookup --ordinary ordinary open-public
account-lookup --ordinary ordinary open-private
account-lookup --ordinary ordinary fopen
account-lookup --ordinary ordinary root
account-lookup --ordinary ordinary name
```

Run `caller` first to reproduce an application's first `getpwuid(getuid())`
lookup. The other checks distinguish direct file access, stdio and the
system-user lookup path. Run only the checks needed to isolate the failure.
An exit of zero means the selected check passed and the guest IDs stayed
unchanged. The source assigns distinct nonzero exits to each failed check.
Exit 25 also covers a missing protected file, so verify fixture construction
before interpreting it as an access-control failure.

`--elevated` requires real UID 1000, effective UID 0 and real/effective GID
1000 already established by the supervisor's authorized credential path.
The program never changes credentials. This mode must use a separately
qualified fixture with the same public account. Do not change production
authorization or mark this binary set-ID to make the test run.

Account lookup is one component check. It does not qualify PAM authentication,
unchanged upstream sudo execution, host credential invariance or cleanup.
Compilation and a legacy runtime control do not qualify the managed runtime.
