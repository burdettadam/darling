#!/usr/bin/env python3
"""Add CI-only evidence at launchctl's unchanged ownership rejection."""
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import sys

source = Path(sys.argv[1])
log = Path(sys.argv[2])
if not log.is_absolute() or not re.fullmatch(r"[A-Za-z0-9._/+-]+", str(log)):
    raise SystemExit("Diagnostic log must have a plain absolute host path")
if log.parent.stat().st_uid != os.geteuid():
    raise SystemExit("Diagnostic directory must belong to the invoking runner")
before = source.read_text()
guard = "\tif (sb.st_uid != 0 && sb.st_uid != getuid()) {\n"
original_body = (
    '\t\tlaunchctl_log(LOG_ERR, "%s: Dubious ownership on file (skipping): %s", getprogname(), path);\n'
    '\t\treturn false;\n\t}\n'
)
if before.count(guard + original_body) != 1:
    raise SystemExit("Pinned launchctl ownership guard differs; refusing instrumentation")
guest_log = json.dumps("/Volumes/SystemRoot" + str(log))
addition = f'''\t\t/* CI diagnostic only: keep the ownership rejection unchanged. */
\t\t{{
\t\t\tint diagnostic_errno = errno;
\t\t\tFILE *diagnostic = fopen({guest_log}, "a");
\t\t\tif (diagnostic != NULL) {{
\t\t\t\tfprintf(diagnostic,
\t\t\t\t\t"ownership rejection: path=%s owner=%lu:%lu mode=%#o caller_uid=%lu caller_euid=%lu\\n",
\t\t\t\t\tpath, (unsigned long)sb.st_uid, (unsigned long)sb.st_gid,
\t\t\t\t\t(unsigned int)sb.st_mode, (unsigned long)getuid(), (unsigned long)geteuid());
\t\t\t\tfclose(diagnostic);
\t\t\t}}
\t\t\terrno = diagnostic_errno;
\t\t}}
'''
after = before.replace(guard + original_body, guard + addition + original_body, 1)
if after.replace(addition, "", 1) != before:
    raise SystemExit("Instrumentation unexpectedly changed existing source")
# Exclusive creation prevents following a pre-existing file or symlink. Guest
# code retains the invoking runner's native IDs, so mode0600 is sufficient.
fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
os.close(fd)
source.write_text(after)
patch = "".join(difflib.unified_diff(
    before.splitlines(True), after.splitlines(True),
    fromfile="a/src/launchd/support/launchctl.c",
    tofile="b/src/launchd/support/launchctl.c"))
(log.parent / "launchctl-diagnostic.patch").write_text(patch)
print(patch, end="")
print("Launchctl diagnostic source SHA256:", hashlib.sha256(after.encode()).hexdigest())
