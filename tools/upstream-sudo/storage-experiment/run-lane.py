#!/usr/bin/env python3
"""Bounded, disposable storage experiment; never starts the Darling runtime."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time


def run(command, *, seconds=90):
    print("RUN", " ".join(map(str, command)), flush=True)
    try:
        return subprocess.run(list(map(str, command)), timeout=seconds, check=False).returncode
    except subprocess.TimeoutExpired:
        print("FAIL: phase timed out", flush=True)
        return 124


def mounts_below(root):
    # The generated absolute path is restricted to unescaped mountinfo characters.
    result = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        target = line.split()[4]
        if target == str(root) or target.startswith(str(root) + "/"):
            result.append(target)
    return result


class Mount:
    def __init__(self, work, daemon, options, sequence):
        self.work = work
        self.target = work / "merged"
        self.log_path = work / ("daemon-%d.log" % sequence)
        self.log = self.log_path.open("wb")
        self.child = None
        self.closed = False
        self.command = [daemon, "-f", "-o", options, str(self.target)]

    def start(self):
        print("MOUNT", " ".join(self.command), flush=True)
        # Popen tracks and reaps this child. No PID search or unrelated daemon
        # is signalled. It stays in the outer timeout's process group.
        self.child = subprocess.Popen(self.command, stdout=self.log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 10
        while self.child.poll() is None and time.monotonic() < deadline:
            if str(self.target) in mounts_below(self.work):
                for line in Path("/proc/self/mountinfo").read_text().splitlines():
                    if line.split()[4] == str(self.target):
                        print("MOUNTINFO", line, flush=True)
                return
            time.sleep(0.1)
        raise RuntimeError("fuse-overlayfs did not mount within ten seconds")

    def stop(self):
        if self.closed:
            return True
        ok = True
        mounted = str(self.target) in mounts_below(self.work)
        if mounted and run(["umount", "--", self.target], seconds=10) != 0:
            ok = False
        if self.child is not None:
            try:
                code = self.child.wait(timeout=5)
                if code != 0:
                    print("FAIL: daemon exited with", code, flush=True)
                    ok = False
            except subprocess.TimeoutExpired:
                ok = False
                print("FAIL: daemon needed termination", flush=True)
                self.child.terminate()
                try:
                    self.child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.child.kill()
                    self.child.wait(timeout=5)
        if str(self.target) in mounts_below(self.work):
            if run(["umount", "--", self.target], seconds=10) != 0:
                ok = False
        if mounts_below(self.work):
            print("FAIL: mounts remain under disposable tree", flush=True)
            ok = False
        self.log.close()
        print("DAEMON LOG", self.log_path.name, flush=True)
        with self.log_path.open("rb") as log:
            log.seek(max(0, self.log_path.stat().st_size - 65536))
            print(log.read(65536).decode(errors="replace"), flush=True)
        self.closed = True
        return ok


def fixture_command(binary, phase, root, lane, uid, gid):
    return [binary, phase, root, lane, str(uid), str(gid)]


def native(binary):
    result = 0
    with tempfile.TemporaryDirectory(prefix="sudo-storage-native.") as work:
        for phase in ("seed", "exercise", "restart"):
            code = run(fixture_command(binary, phase, work, "native", os.getuid(), os.getgid()))
            result |= bool(code)
            if phase == "seed" and code:
                break
    print("LANE_RESULT lane=native failures=%d" % result, flush=True)
    return int(result)


def namespace(binary, lane, work, uid, gid, parent_namespace, daemon):
    if os.geteuid() != 0 or os.readlink("/proc/self/ns/mnt") == parent_namespace:
        raise RuntimeError("mounted lane requires a new root-owned private mount namespace")
    propagation = subprocess.check_output(
        ["findmnt", "--noheadings", "--output", "PROPAGATION", "--target", "/"], text=True).strip()
    if propagation != "private":
        raise RuntimeError("root mount propagation is not private")
    if work.is_symlink() or work.stat().st_uid != uid or mounts_below(work):
        raise RuntimeError("disposable directory is not an unmounted caller-owned tree")
    result = 0
    mounted = None
    try:
        # Make the parent traversable so denial probes test the file, not a parent.
        work.chmod(0o755)
        for name in ("lower", "upper", "work", "merged"):
            (work / name).mkdir(mode=0o700)
            os.chown(work / name, uid, gid)
        outside = work / "host-root-protected"
        outside.write_text("outside managed storage\n")
        outside.chmod(0o400)
        if run(fixture_command(binary, "seed", work / "lower", lane, uid, gid)):
            return 1
        if run(fixture_command(binary, "init", work / "upper", lane, uid, gid)):
            return 1
        options = "lowerdir=%s,upperdir=%s,workdir=%s,allow_other" % (
            work / "lower", work / "upper", work / "work")
        if lane == "override-stat":
            options += ",xattr_permissions=2"
        unprivileged = ["setpriv", "--reuid", str(uid), "--regid", str(gid), "--clear-groups", "--"]
        for sequence in (1, 2):
            mounted = Mount(work, daemon, options, sequence)
            mounted.start()
            phase = "exercise" if sequence == 1 else "restart"
            result |= bool(run(fixture_command(binary, phase, work / "merged", lane, 501, 20)))
            # Generic xattr calls are tested as the original native runner user.
            # Separate files keep a successful forge from hiding a remove failure.
            if sequence == 1:
                result |= bool(run(unprivileged + fixture_command(
                    binary, "probe", work / "merged", lane, uid, gid)))
            result |= not mounted.stop()
            mounted = None
            if mounts_below(work):
                raise RuntimeError("refusing to inspect backing storage while still mounted")
            result |= bool(run(fixture_command(binary, "backing", work / "upper", lane, uid, gid)))
            result |= bool(run(unprivileged + fixture_command(
                binary, "backing-access", work / "lower", lane, uid, gid)))
            result |= bool(run(unprivileged + fixture_command(
                binary, "outside", work, lane, uid, gid)))
    finally:
        if mounted is not None:
            result |= not mounted.stop()
        if mounts_below(work):
            raise RuntimeError("cleanup refused: a mount still exists under the private tree")
        shutil.rmtree(work)
        print("CLEANUP: unmounted; owned daemon reaped; private tree removed", flush=True)
    print("LANE_RESULT lane=%s failures=%d" % (lane, result), flush=True)
    return int(result)


def main():
    if len(sys.argv) == 9 and sys.argv[1] == "--namespace":
        return namespace(Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]),
            int(sys.argv[5]), int(sys.argv[6]), sys.argv[7], sys.argv[8])
    if len(sys.argv) != 3 or sys.argv[2] not in ("native", "default", "override-stat"):
        raise RuntimeError("usage: run-lane.py FIXTURE native|default|override-stat")
    binary = Path(sys.argv[1]).resolve(strict=True)
    lane = sys.argv[2]
    if lane == "native":
        return native(binary)
    if os.getuid() == 0:
        raise RuntimeError("start mounted lanes as an ordinary user with existing sudo access")
    if not Path("/dev/fuse").is_char_device():
        raise RuntimeError("/dev/fuse is unavailable; mounted lane is not skipped")
    daemon = shutil.which("fuse-overlayfs")
    if not daemon:
        raise RuntimeError("distro fuse-overlayfs executable is unavailable")
    daemon = str(Path(daemon).resolve(strict=True))
    work = Path(tempfile.mkdtemp(prefix="sudo-storage.", dir=os.environ.get("RUNNER_TEMP")))
    if not re.fullmatch(r"/[A-Za-z0-9/_.-]+", str(work)):
        work.rmdir()
        raise RuntimeError("temporary path contains mount-option or mountinfo delimiters")
    code = run(["sudo", "-n", "timeout", "-k", "5s", "250s", "unshare", "--mount",
        "--propagation", "private", "--", sys.executable, Path(__file__).resolve(),
        "--namespace", binary, lane, work, os.getuid(), os.getgid(),
        os.readlink("/proc/self/ns/mnt"), daemon], seconds=265)
    if work.exists():
        print("FAIL: namespace did not verify cleanup; retained", work, flush=True)
        return 1
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print("FAIL:", error, flush=True)
        sys.exit(1)
