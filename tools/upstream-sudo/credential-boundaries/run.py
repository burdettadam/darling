#!/usr/bin/env python3
"""Run the fork-only guest experiment; never fill the two-case boundary gate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import socket
import stat
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

from controller import Controller, Failure, file_identity

GUEST_IMAGE = "/opt/darling-credential-boundaries/fork-boundary"
TEST_NAME = "guest-credentials.fork-boundary-snapshot"


def canonical(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path or ".." in path.parts:
        raise ValueError(f"Expected an absolute canonical path: {path}")
    return path


def output_file(path, work, uid, gid):
    path = canonical(path)
    if work not in path.parents or not path.parent.is_dir():
        raise ValueError("Output must have an existing parent inside the experiment")
    directory = os.open(work, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.relative_to(work).parts[:-1]:
            next_directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = next_directory
        descriptor = os.open(path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=directory)
        try:
            os.fchown(descriptor, uid, gid)
            os.fchmod(descriptor, 0o600)
            return os.fdopen(descriptor, "wb", buffering=0)
        except BaseException:
            os.close(descriptor)
            raise
    finally:
        os.close(directory)


def authorize(args):
    if sys.platform != "linux" or os.uname().machine != "x86_64" or os.geteuid() != 0:
        raise ValueError("This bounded controller requires native Linux x86_64 root; the guest caller remains ordinary")
    if args.uid <= 0 or args.gid <= 0 or os.environ.get("SUDO_UID") != str(args.uid) or os.environ.get("SUDO_GID") != str(args.gid):
        raise ValueError("Expected the exact ordinary invoking sudo UID/GID")
    work = canonical(args.work)
    metadata = work.stat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != args.uid or metadata.st_mode & 0o022:
        raise ValueError("Experiment directory must belong to the original ordinary user and reject other writers")
    if len({canonical(p) for p in (args.report, args.junit, args.log)}) != 3:
        raise ValueError("Report, JUnit and log must have distinct new paths")
    return work


def write_results(report_stream, junit_stream, report):
    data = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    report_stream.write(data)
    os.fsync(report_stream.fileno())
    failed = report["status"] != "passed"
    suite = ET.Element("testsuite", name="credential-fork-boundary", tests="1",
                       failures=str(int(failed)), errors="0", skipped="0")
    case = ET.SubElement(suite, "testcase", name=TEST_NAME,
                         classname="guest-credentials", time=str(report["elapsed_seconds"]))
    if failed:
        ET.SubElement(case, "failure", message=report.get("error", report["status"])).text = (
            f"Fork-only result: {report['status']}; no full transition qualification. "
            f"Stage: {report.get('stage', 'setup')}.")
    ET.SubElement(case, "system-out").text = json.dumps({
        "source_sha": report["source_sha"],
        "input_manifest_sha256": report.get("input_manifest_sha256"),
        "fixture_sha256": report.get("fixture", {}).get("sha256"),
        "status": report["status"], "full_transition_qualified": False}, sort_keys=True)
    junit_stream.write(ET.tostring(suite, encoding="utf-8", xml_declaration=True) + b"\n")
    os.fsync(junit_stream.fileno())


def prepare(args):
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_sha):
        raise ValueError("Expected an exact source commit")
    if args.guest_image != GUEST_IMAGE or not 5 <= args.timeout <= 45 or not 0.05 <= args.change_timeout <= 10:
        raise ValueError("Unexpected fixture path or event bounds")
    groups = [] if args.groups == "none" else [int(x) for x in args.groups.split(",")]
    if any(x < 0 or x > 0xffffffff for x in groups):
        raise ValueError("Expected the exact native supplementary-group list")
    work = canonical(args.work)
    prefix = canonical(args.prefix)
    runtime_prefix = canonical(args.runtime_prefix)
    image = canonical(args.image)
    manifest = canonical(args.input_manifest)
    if work not in prefix.parents or manifest != work / "runtime-inputs.json":
        raise ValueError("Guest prefix and runtime receipt must belong to this experiment")
    if image != runtime_prefix / "libexec/darling" / GUEST_IMAGE.lstrip("/"):
        raise ValueError("Fixture must be the independently staged isolated runtime image")
    value = json.loads(manifest.read_text())
    if value["darling"]["commit"] != args.source_sha:
        raise ValueError("Runtime receipt belongs to a different source candidate")
    loader = runtime_prefix / "libexec/darling/usr/libexec/darling/mldr"
    launcher = runtime_prefix / "bin/darling"
    identities = {}
    for path in (loader, launcher):
        relative = str(path.relative_to(runtime_prefix))
        identities[path] = file_identity(path)
        if identities[path]["sha256"] != value["runtime"]["files"][relative]:
            raise ValueError("Installed native image differs from the runtime receipt")
    if identities[loader]["mode"] & 0o6000:
        raise ValueError("The guest must not depend on a native set-ID loader")
    fixture = file_identity(image)
    native = image.stat()
    if (native.st_uid, native.st_gid, stat.S_IMODE(native.st_mode)) != (0, 0, 0o6755):
        raise ValueError("Native staging must have root-owned mode6755; guest entry is checked separately")
    if bytes.fromhex(fixture["header"])[:8] != b"\xcf\xfa\xed\xfe\x07\x00\x00\x01":
        raise ValueError("Expected the signed source-SDK thin x86_64 Mach-O fixture")
    user = pwd.getpwuid(args.uid)
    return {"work": work, "prefix": prefix, "image_path": image, "fixture": fixture,
            "loader_path": loader, "loader": identities[loader], "launcher": launcher,
            "native": {"uid": args.uid, "gid": args.gid, "groups": sorted(groups)},
            "user": user, "input_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest()}


def run(args):
    started = time.monotonic()
    report = {"format": 1, "kind": "credential-fork-boundary", "test": TEST_NAME,
              "source_sha": args.source_sha, "status": "not_reached", "stage": "setup",
              "fork_qualified": False, "full_transition_qualified": False,
              "exec_boundary_qualified": False}
    streams = []
    launcher = None
    endpoint_directory = None
    listener = None
    controller = None
    config = None
    directory_fd = None
    directory_identity = None
    socket_identity = None
    try:
        # Open only new outputs. Exact ownership is set through their open FDs,
        # so the ordinary phase collector can read them even after a failure.
        work = authorize(args)
        for path in (args.report, args.junit, args.log):
            streams.append(output_file(path, work, args.uid, args.gid))
        config = prepare(args)
        report.update({"input_manifest_sha256": config["input_manifest_sha256"],
                       "fixture": config["fixture"], "loader": config["loader"],
                       "native_expected": config["native"], "guest_image": args.guest_image})
        report["producer_sources"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.iterdir()) if p.is_file() and p.suffix in (".py", ".c", ".h")}
        endpoint_directory = Path(tempfile.mkdtemp(prefix="f.", dir=config["work"]))
        directory_fd = os.open(endpoint_directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        directory_identity = os.fstat(directory_fd)
        # Root owns the directory; the ordinary caller can traverse it but
        # cannot replace the endpoint. Socket access is restricted to that UID.
        os.chmod(endpoint_directory, 0o711)
        endpoint = endpoint_directory / "s"
        guest_endpoint = "/Volumes/SystemRoot" + str(endpoint)
        if len(os.fsencode(guest_endpoint)) >= 104:
            raise ValueError("Experiment path is too long for the guest Unix socket")
        nonce = secrets.token_hex(32)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(f"/proc/self/fd/{directory_fd}/s")
        socket_identity = os.stat("s", dir_fd=directory_fd, follow_symlinks=False)
        os.chown("s", args.uid, args.gid, dir_fd=directory_fd, follow_symlinks=False)
        os.chmod("s", 0o600, dir_fd=directory_fd)
        socket_identity = os.stat("s", dir_fd=directory_fd, follow_symlinks=False)
        listener.listen(3)
        guest_args = [args.guest_image, guest_endpoint, nonce, str(args.uid), str(args.gid)]
        controller = Controller(listener, nonce, config["native"], config["fixture"],
            config["loader"], guest_args, args.timeout, args.change_timeout)
        runner = Path(__file__).resolve().parent.parent / "contracts/run-contract.sh"
        environment = {"PATH": "/usr/bin:/bin", "HOME": config["user"].pw_dir,
            "USER": config["user"].pw_name, "LOGNAME": config["user"].pw_name,
            "LANG": "C", "DPREFIX": str(config["prefix"]),
            "GUEST_TEST_TIMEOUT": str(max(1, args.timeout - 2))}
        launcher = subprocess.Popen([str(runner), str(config["launcher"]), *guest_args],
            stdin=subprocess.DEVNULL, stdout=streams[2], stderr=subprocess.STDOUT,
            env=environment, cwd=config["work"], user=args.uid, group=args.gid,
            extra_groups=config["native"]["groups"], close_fds=True)
        report.update(controller.execute(launcher))
        # Existing run-contract.sh provides the external timeout and records the
        # guest exit. A stuck wrapper cannot become a passing controller result.
        try:
            launcher.wait(timeout=max(1, started + args.timeout + 3 - time.monotonic()))
        except subprocess.TimeoutExpired:
            launcher.kill()
            launcher.wait(timeout=2)
            raise Failure("Guest wrapper exceeded its independent cleanup deadline")
        report["launcher_status"] = launcher.returncode
        if launcher.returncode != 0 and report["status"] == "passed":
            raise Failure("Guest wrapper failed after the final fixture record")
        for path, expected in ((config["image_path"], config["fixture"]), (config["loader_path"], config["loader"])):
            if file_identity(path) != expected:
                raise Failure("Installed experiment image changed during the run")
        current = endpoint.lstat()
        if (current.st_dev, current.st_ino, current.st_mode) != (socket_identity.st_dev, socket_identity.st_ino, socket_identity.st_mode):
            raise Failure("Private controller endpoint changed during the run")
    except (Failure, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report["status"] = error.status if isinstance(error, Failure) else (
            "failed" if controller is not None else "not_reached")
        report["error"] = str(error)
    finally:
        if launcher is not None and launcher.poll() is None:
            try:
                launcher.wait(timeout=max(0.1, started + args.timeout + 3 - time.monotonic()))
            except subprocess.TimeoutExpired:
                launcher.kill()
                launcher.wait(timeout=2)
                report["status"] = "failed"
                report["cleanup_error"] = "Guest wrapper did not exit after its independent timeout"
        if listener is not None:
            listener.close()
        if endpoint_directory is not None and directory_fd is not None:
            try:
                try:
                    item = os.stat("s", dir_fd=directory_fd, follow_symlinks=False)
                except FileNotFoundError:
                    item = None
                if item is not None:
                    if (socket_identity is None or not stat.S_ISSOCK(item.st_mode) or
                            (item.st_dev, item.st_ino) != (socket_identity.st_dev, socket_identity.st_ino)):
                        raise Failure("Refusing to unlink a replaced controller endpoint")
                    os.unlink("s", dir_fd=directory_fd)
                current = endpoint_directory.lstat()
                if (current.st_dev, current.st_ino) != (directory_identity.st_dev, directory_identity.st_ino):
                    raise Failure("Refusing to remove a replaced controller directory")
                endpoint_directory.rmdir()
            except (OSError, Failure) as error:
                report["status"] = "failed"
                report["cleanup_error"] = str(error)
            finally:
                os.close(directory_fd)
        report["elapsed_seconds"] = round(time.monotonic() - started, 6)
        report["fork_qualified"] = report["status"] == "passed"
        if len(streams) >= 2:
            write_results(streams[0], streams[1], report)
        for stream in streams:
            stream.close()
    print(f"Fork-only boundary result: {report['status']}; full transition gate remains unqualified")
    return 0 if report["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("work", "prefix", "runtime-prefix", "image", "guest-image", "source-sha",
                   "input-manifest", "groups", "report", "junit", "log"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--uid", type=int, required=True)
    parser.add_argument("--gid", type=int, required=True)
    parser.add_argument("--timeout", type=int, default=40)
    parser.add_argument("--change-timeout", type=float, default=5)
    return run(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
