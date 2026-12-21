# Direct uninstall: selection, cleanup and failure controls

Run the complete shell-script fixture from the repository root:

```sh
python3 tests/direct-uninstall.py
```

The root CMake registration is `direct_uninstall`. The test requires Python3
and the ordinary Linux `readlink`, `awk`, `wc`, `rm` and `rmdir` utilities. It
does not require a Darling build, an installed Darling, root, running containers
or kernel modules. Typical execution is about 25 seconds.

## Selection and ordering

`tools/uninstall [INSTALL_PREFIX]` accepts one explicit absolute installation
prefix. The CMake uninstall target supplies its configured prefix. With no
argument, the script resolves the `darling` found in `PATH` to its actual
`bin/darling` installation. It checks the selected launcher before proceeding.
Missing launchers, empty or relative explicit prefixes, a filesystem-root
prefix and unsupported launcher layouts are errors; they never become a
guessed current-directory installation.

The selected canonical prefix is passed as a quoted argument to the existing
`shutdown-user.sh` helper. If privilege escalation is needed, `sudo sh` receives
the script and the same explicit prefix as separate arguments. A changed
privileged `PATH` therefore cannot select a second installation. The existing
rootless setting rules and shutdown-helper policy remain unchanged; a prefix
still has to satisfy the helper's existing restrictions.

Symlinked shared deletion ancestors are refused before shutdown. The final
installed payload tree may be a symbolic link: removing that owned pathname
unlinks the link, without following its contents. This is conservative ordinary
installation cleanup, not a descriptor-based transaction against concurrent
changes to the installation tree.

Shutdown failure prevents every deletion. After shutdown, each attempted
`rm`, `rmdir` or root-only module cleanup has its exit status checked. A failed
command terminates uninstall with its error status and without a completion
message. The launcher is removed last so it remains available for selection
after an earlier partial-removal failure. A failed uninstall is not rolled
back; its error reports partial cleanup honestly.

## Guest metadata cleanup

The full-install declaration manifest supplies the catalog filename inventory.
Before removal, the script requires an ordinary `generation.manifest`, bounds
its size to 32 KiB, and checks its exact header, lowercase 64-digit digests,
single-space records, final newlines, sorted unique names, component spelling
and 128-component limit. Component names follow the producer, including CMake's
case-insensitive false constants and case-sensitive `-NOTFOUND` suffix. A
listed catalog that has become a directory is refused before payload removal.
Only listed safe basenames are removed; catalog contents do not supply paths.

The reserved `payloads.manifest` is removed only when an optional isolated
Python3 parser recognizes an ordinary file with the expected version/kind and
a declaration digest matching the exact selected generation bytes. Reads are
bounded to 64 MiB; duplicate keys, non-JSON constants, bad encoding, excessive
nesting and malformed data do not qualify for removal. The manifest's `files`
list is never used as a deletion inventory.

Python3 is **optional for uninstall**. Without it, or when payload validation
fails, the reserved payload manifest is retained with a message. Without a
valid full generation manifest, component-only catalogs and payload metadata
are retained. Unknown files, unlisted catalogs and unrelated files under shared
parents are preserved. Directories are pruned only when empty. If metadata
remains, the result says that the installation was removed with metadata
retained; it does not claim complete removal.

Generation and payload manifests remain installation records, not guest
ownership authority, signatures, freshness guarantees or a payload transaction.
This cleanup does not implement component retirement or installation update
atomicity. User container directories are outside the installed-file removal
list.

## Fixture guarantees and coverage

The driver copies the entire current `tools/uninstall` beside a stub shutdown
helper. Every external shutdown, sudo, su, process-control and module operation
is stubbed. `rm` and `rmdir` are wrapped with an independent guard that refuses
paths outside the private temporary fixture, then invoke the real utility only
inside that fixture. The sudo stub changes `PATH` and re-executes the complete
script without changing privileges. No real uninstall, shutdown, root action
or module cleanup is performed.

Controls examine actual fixture files and the ordered operation log. They
cover selection through `PATH`, explicit prefixes and launcher aliases;
different installations before/after escalation; missing or invalid selection;
shutdown and deletion failures; symlink boundaries; known catalog cleanup;
unlisted data retention; malformed and oversized manifests; optional Python;
isolated Python imports; unchanged rootless selection; and quoted tool paths.

The adjacent `tests/shutdown-user-bounded.py` fixture supplies a private
discoverable installation plus fake parent/executable attribution for its
existing containers. Its original fourteen scenarios retain their timeout,
attempt-count, user, prefix and no-removal assertions; the changing-PID scenario
updates its fake parent mapping along with that PID. The production shutdown
helper is unchanged. Before this fixture repair, nine shutdown scenarios failed
because their synthetic inputs did not describe an attributable installation;
both uninstall scenarios already passed. The repaired fourteen scenarios pass.

To reproduce the original behavior with the same guarded fixtures:

```sh
python3 tests/direct-uninstall.py \
    --baseline c13414070aa8af61c5fabbfd737981760544fd98 \
    DirectUninstall.test_path_selection_is_used_for_shutdown_and_every_removal \
    DirectUninstall.test_no_launcher_does_not_guess_current_directory \
    DirectUninstall.test_each_attempted_removal_failure_stops_without_success \
    DirectUninstall.test_payload_file_paths_never_drive_removal
```

This historical-source invocation is expected to fail. It demonstrates
selection disagreement between shutdown and deletion, the missing-launcher
current-directory fallback, ignored deletion errors, and retained installed
metadata. No source extraction replaces the production shell control flow.

The behavior is based on the existing installation layout and manifest
producer, the public [CMake condition contract](https://cmake.org/cmake/help/latest/command/if.html),
and the installed GNU Coreutils utility contracts (`readlink --help`,
`rm --help`, `rmdir --help`, `wc --help`). No external implementation was copied.
