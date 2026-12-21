#!/usr/bin/env python3
"""Explicit host transport stand-in; never authenticate or invoke sudo/PAM."""
import os
from pathlib import Path
import subprocess
import sys
import termios

control = os.environ["SUDO_AUTH_CONTROL"]
state = Path(os.environ["AUTH_CONTROL_STATE"])
if sys.argv[1:9] != ["-k", "-p", "DARLING_SUDO_AUTH_PASSWORD:", "-u", "#0", "-g", "#0", "--"]:
    raise SystemExit(125)
command = sys.argv[9:]
uid, gid, terminal, process = command[1:]
if uid == "60013":
    print("sudo: backend unavailable" if control == "unknown-generic" else
        "sudo: you do not exist in the passwd database", file=sys.stderr, flush=True)
    raise SystemExit(1)
if control == "missing-module":
    print("sudo: unable to initialize PAM", file=sys.stderr, flush=True)
    raise SystemExit(1)

password = ""
if control != "bypass-password":
    original = termios.tcgetattr(0)
    hidden = original.copy()
    if control != "visible-echo":
        hidden[3] &= ~(termios.ECHO | termios.ECHONL)
    termios.tcsetattr(0, termios.TCSANOW, hidden)
    try:
        print("DARLING_SUDO_AUTH_PASSWORD:", end="", file=sys.stderr, flush=True)
        password = sys.stdin.readline().rstrip("\n")
    finally:
        termios.tcsetattr(0, termios.TCSANOW, original)
    if control == "leak-password":
        print(password, flush=True)  # Synthetic secret: the driver must never copy this to logs.

if control == "conversation-error" and password != "correct-fixture-secret":
    print("sudo: password conversation failed", file=sys.stderr, flush=True)
    raise SystemExit(1)
accepted = password == "correct-fixture-secret" and uid == "60010"
accepted |= control in ("bypass-password", "accept-wrong")
accepted |= control == "accept-locked" and uid == "60011"
if not accepted:
    print("sudo: 1 incorrect password attempt", file=sys.stderr, flush=True)
    raise SystemExit(1)

if control != "missing-accounting":
    user = "nobody" if control == "wrong-session-owner" else "root"
    state.write_text(f"7 {process} {terminal} {user}\n")
environment = dict(os.environ, SUDO_UID=uid, SUDO_GID=gid)
result = subprocess.run(command, env=environment)
if control != "skip-close":
    state.write_text(f"8 {process} {terminal} -\n")
raise SystemExit(37 if control == "wrong-exit" else result.returncode)
