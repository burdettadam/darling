#!/usr/bin/env python3
"""Execute a fresh and restarted ordinary guest in the existing Root launcher.

This producer runs inside the primitives phase. The optional Python executor is
for host controls only; the command-line entry always executes real commands.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET

CASES = ("fresh", "existing", "shutdown", "no-survivors")
STAGES = ("initial-stopped", "fresh", "fresh-mode", "fresh-shutdown", "fresh-stopped",
          "existing", "existing-mode", "existing-shutdown", "existing-stopped")
LOG_STAGES = STAGES + ("cleanup-shutdown", "cleanup-stopped")
GUEST_IMAGE = "/opt/darling-lifecycle-contracts/probe"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mode_observation(output, uid, gid):
    value = json.loads(output)
    if (value.get("format") != 1 or value.get("launcher_mode") != "Root" or
            value.get("native_uid") != uid or value.get("native_gid") != gid or
            type(value.get("server_pid")) is not int or value["server_pid"] <= 1):
        raise ValueError("Mode observer did not identify Root with the intended ordinary native IDs")
    for name in ("installed_server_matches", "prefix_matches", "mount_owner_matches_userns"):
        if value.get(name) is not True:
            raise ValueError("Mode observer omitted " + name)
    for name in ("observer_userns", "server_userns", "observer_mountns", "server_mountns"):
        pair = value.get(name)
        if not isinstance(pair, list) or len(pair) != 2 or any(type(x) is not int or x < 0 for x in pair):
            raise ValueError("Invalid observed namespace identity")
    if value["server_userns"] != value["observer_userns"] or value["server_mountns"] == value["observer_mountns"]:
        raise ValueError("Observed namespaces do not distinguish Root from Rootless or NonRoot")
    if type(value.get("filesystem_magic")) is not int or value["filesystem_magic"] <= 0:
        raise ValueError("Mounted filesystem observation is absent")
    return value


def case_results(report):
    if report.get("error"):
        return dict.fromkeys(CASES, False)
    events = report["events"]
    by_name = {event["stage"]: event for event in events}
    unique = len(by_name) == len(events)
    def passed(stage):
        return unique and by_name.get(stage, {}).get("status") == 0
    fresh = (report.get("prefix_absent_before_start") is True and passed("initial-stopped") and
             passed("fresh") and passed("fresh-mode"))
    existing = (fresh and passed("fresh-shutdown") and passed("fresh-stopped") and
                passed("existing") and passed("existing-mode"))
    complete_order = [event["stage"] for event in events] == list(STAGES)
    shutdown = complete_order and passed("fresh-shutdown") and passed("existing-shutdown")
    survivors = complete_order and all(passed(stage) for stage in
                                      ("initial-stopped", "fresh-stopped", "existing-stopped"))
    return dict(zip(CASES, (fresh, existing, shutdown, survivors)))


class Lifecycle:
    def __init__(self, config, report, executor=None):
        self.config = config
        self.report = report
        self.executor = executor or self.execute
        self.active = False

    def execute(self, command, log, env):
        with log.open("xb") as stream, open(os.devnull, "rb") as null:
            return subprocess.run(command, stdin=null, stdout=stream, stderr=subprocess.STDOUT,
                                  env=env, check=False).returncode

    def event(self, stage, command):
        log = self.config["base"] / "logs" / (stage + ".log")
        event = {"stage": stage, "command": [str(x) for x in command], "status": None,
                 "log": "lifecycle/logs/" + log.name}
        self.report["events"].append(event)
        try:
            status = self.executor(event["command"], log, self.config["env"])
            event["status"] = status
            if status == 0:
                output = log.read_text()
                if stage in ("fresh", "existing"):
                    expected = (f"PASS: guest-lifecycle.{stage} uid={self.config['uid']} "
                                f"gid={self.config['gid']} marker={self.report['nonce']}")
                    if output.splitlines().count(expected) != 1:
                        raise ValueError("Guest fixture omitted its exact successful assertion")
                elif stage.endswith("-mode"):
                    event["observation"] = mode_observation(output, self.config["uid"], self.config["gid"])
                elif stage.endswith("-stopped"):
                    if output.splitlines().count("Verified Darling shutdown") != 1:
                        raise ValueError("Missing independent no-survivor observation")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            event["status"] = 1
            event["error"] = str(error)
        if log.is_file():
            event["sha256"] = digest(log)
        return event["status"] == 0

    def stopped(self, stage):
        return self.event(stage, ["timeout", "-s", "KILL", "30", "sudo", "-n", "python3",
                                 self.config["recipe"] / "runtime-stopped.py",
                                 self.config["root"], self.config["launcher"]])

    def stop(self, label):
        shutdown = self.event(label + "-shutdown", ["timeout", "-s", "KILL", "30",
                                                    self.config["launcher"], "shutdown"])
        stopped = self.stopped(label + "-stopped")
        if shutdown and stopped:
            self.active = False
        return shutdown and stopped

    def start(self, label):
        self.active = True
        command = [self.config["recipe"] / "contracts/run-contract.sh", self.config["launcher"],
                   GUEST_IMAGE, label, self.report["marker"], self.report["nonce"],
                   str(self.config["uid"]), str(self.config["gid"])]
        if not self.event(label, command):
            return False
        return self.event(label + "-mode", ["timeout", "-s", "KILL", "30", "sudo", "-n",
                                          self.config["observer"], self.config["prefix"],
                                          self.config["launcher"].with_name("darlingserver"),
                                          str(self.config["uid"]), str(self.config["gid"])])

    def perform(self):
        try:
            if not self.stopped("initial-stopped"):
                return
            if not self.start("fresh") or not self.stop("fresh"):
                return
            if not self.start("existing"):
                return
            self.stop("existing")
        finally:
            if self.active:
                # A retry can clean up the runner, but never replaces the first
                # failure or permits a later startup after an unverified stop.
                self.stop("cleanup")


def prepare(args):
    if (sys.platform != "linux" or os.uname().machine != "x86_64" or os.geteuid() == 0 or
            os.environ.get("GITHUB_ACTIONS") != "true" or
            os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or
            os.environ.get("GITHUB_REPOSITORY") != "burdettadam/darling"):
        raise ValueError("Lifecycle execution requires the ordinary user on the authorized public runner")
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_sha) or not re.fullmatch(r"[0-9]+:[0-9]+", args.run_id):
        raise ValueError("Expected an exact source candidate and workflow run/attempt")
    work = args.work.resolve()
    recipe = Path(__file__).resolve().parent.parent
    root = args.root.resolve()
    launcher = args.launcher.resolve()
    observer = args.observer.resolve()
    if (work != args.work or root != args.root or launcher != args.launcher or observer != args.observer or
            work not in observer.parents or root != Path("/usr/libexec/darling") or launcher != Path("/usr/bin/darling")):
        raise ValueError("Unexpected or aliased runtime/experiment paths")
    uid, gid = os.getuid(), os.getgid()
    if uid <= 0 or gid <= 0:
        raise ValueError("An ordinary native caller is required")
    receipt = work / "runtime-inputs.json"
    manifest = json.loads(receipt.read_text())
    receipt_hash = digest(receipt)
    if manifest["darling"]["commit"] != args.source_sha:
        raise ValueError("Runtime receipt identifies another source candidate")
    for path in (launcher, launcher.with_name("darlingserver")):
        if digest(path) != manifest["runtime"]["files"][str(path.relative_to("/usr"))]:
            raise ValueError("Installed launcher/server differs from the runtime receipt")
    started = json.loads((work / "results/phases/primitives.started.json").read_text())
    if (started.get("phase") != "primitives" or started.get("source") != args.source_sha or
            started.get("run_id") != args.run_id or started.get("verified_runtime_before") != receipt_hash or
            (work / "results/phases/primitives.json").exists()):
        raise ValueError("Lifecycle producer must run inside the matching unsealed primitives phase")
    image = root / GUEST_IMAGE.lstrip("/")
    metadata = image.lstat()
    if (not stat.S_ISREG(metadata.st_mode) or (metadata.st_uid, metadata.st_gid, stat.S_IMODE(metadata.st_mode)) != (0, 0, 0o755) or
            image.read_bytes()[:8] != b"\xcf\xfa\xed\xfe\x07\x00\x00\x01"):
        raise ValueError("Expected an ordinary signed x86_64 guest fixture in the runtime image")
    native = observer.lstat()
    if (not stat.S_ISREG(native.st_mode) or native.st_uid != uid or stat.S_IMODE(native.st_mode) != 0o755 or
            observer.read_bytes()[:4] != b"\x7fELF"):
        raise ValueError("Expected the ordinary compiled native mode observer")
    base = work / "lifecycle"
    base.mkdir(mode=0o700)
    (base / "logs").mkdir()
    (base / "results").mkdir()
    prefix = base / "prefix"
    env = os.environ.copy()
    for name in ("DARLING_NONROOT", "DARLING_ROOTLESS", "DARLING_NOOVERLAYFS", "DARLING_MACH_SERVER",
                 "LD_PRELOAD", "LD_LIBRARY_PATH"):
        env.pop(name, None)
    env["DPREFIX"] = str(prefix)
    # Both launches start a stopped prefix. Leave room for the launcher's
    # own 60-second shellspawn wait, as in ordinary-fork/indexed-warm.sh.
    env["GUEST_TEST_TIMEOUT"] = "95"
    nonce = secrets.token_hex(32)
    report = {"format": 1, "source_sha": args.source_sha, "run_id": args.run_id,
              "input_manifest_sha256": receipt_hash, "prefix": str(prefix),
              "prefix_absent_before_start": not os.path.lexists(prefix),
              "native_expected": {"uid": uid, "gid": gid}, "nonce": nonce,
              "marker": "/private/var/tmp/darling-lifecycle-" + nonce,
              "fixture_sha256": digest(image), "observer_sha256": digest(observer), "events": []}
    return {"work": work, "base": base, "prefix": prefix, "root": root, "recipe": recipe,
            "launcher": launcher, "observer": observer, "uid": uid, "gid": gid, "env": env}, report


def write_results(config, report):
    results = case_results(report)
    report["cases"] = results
    report["status"] = "passed" if all(results.values()) else "failed"
    path = config["base"] / "results/observations.json"
    with path.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    suite = ET.Element("testsuite", name="guest-lifecycle", tests="4",
                       failures=str(sum(not value for value in results.values())), errors="0", skipped="0")
    for name, passed in results.items():
        case = ET.SubElement(suite, "testcase", name="guest-lifecycle." + name, classname="guest-lifecycle")
        if not passed:
            ET.SubElement(case, "failure", message="Required lifecycle observations did not all pass").text = (
                "See lifecycle/results/observations.json; prior failures remain failures after cleanup.")
        ET.SubElement(case, "system-out").text = json.dumps({
            "source_sha": report["source_sha"], "run_id": report["run_id"],
            "input_manifest_sha256": report["input_manifest_sha256"], "case_passed": passed}, sort_keys=True)
    with (config["base"] / "results/ctest.xml").open("xb") as stream:
        stream.write(ET.tostring(suite, encoding="utf-8", xml_declaration=True) + b"\n")
    return 0 if report["status"] == "passed" else 1


def verify_evidence(work, source_sha, run_id, receipt_hash):
    report_path = work / "lifecycle/results/observations.json"
    report = json.loads(report_path.read_text())
    if (report.get("format") != 1 or report.get("source_sha") != source_sha or
            report.get("run_id") != run_id or report.get("input_manifest_sha256") != receipt_hash or
            report.get("prefix") != str(work / "lifecycle/prefix") or report.get("status") != "passed"):
        raise ValueError("Lifecycle observations do not identify this successful source/runtime invocation")
    for name in ("nonce", "fixture_sha256", "observer_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", report.get(name, "")):
            raise ValueError("Lifecycle observations omit exact fixture/observer/marker identity")
    if report.get("marker") != "/private/var/tmp/darling-lifecycle-" + report["nonce"]:
        raise ValueError("Unexpected lifecycle marker")
    native = report["native_expected"]
    uid, gid = native["uid"], native["gid"]
    if any(type(x) is not int or not 0 < x < 0xffffffff for x in (uid, gid)):
        raise ValueError("Lifecycle ordinary identity is missing")
    results = case_results(report)
    if not all(results.values()) or report.get("cases") != results:
        raise ValueError("Lifecycle results omit a boundary, change order, or hide a failed attempt")
    # Reconstruct commands from the approved installed paths and bound inputs.
    # A zero status and copied output from another command are not evidence that
    # the ordinary guest, native mode observer, or bounded shutdown ran.
    recipe = Path(__file__).resolve().parent.parent
    launcher = "/usr/bin/darling"
    stopped_command = ["timeout", "-s", "KILL", "30", "sudo", "-n", "python3",
                       str(recipe / "runtime-stopped.py"), "/usr/libexec/darling", launcher]
    expected_commands = {"initial-stopped": stopped_command}
    for label in ("fresh", "existing"):
        expected_commands[label] = [str(recipe / "contracts/run-contract.sh"), launcher,
                                    GUEST_IMAGE, label, report["marker"], report["nonce"],
                                    str(uid), str(gid)]
        expected_commands[label + "-mode"] = ["timeout", "-s", "KILL", "30", "sudo", "-n",
                                               str(work / "privilege-contracts/bin/lifecycle-mode"),
                                               str(work / "lifecycle/prefix"), "/usr/bin/darlingserver",
                                               str(uid), str(gid)]
        expected_commands[label + "-shutdown"] = ["timeout", "-s", "KILL", "30", launcher, "shutdown"]
        expected_commands[label + "-stopped"] = stopped_command
    evidence = {"lifecycle/results/observations.json": digest(report_path)}
    probes = work / "privilege-contracts/results/probes.sha256"
    recorded_probes = {}
    for line in probes.read_text().splitlines():
        checksum, separator, filename = line.partition("  ")
        if not separator or not re.fullmatch(r"[0-9a-f]{64}", checksum) or filename in recorded_probes:
            raise ValueError("Invalid independent fixture hash inventory")
        recorded_probes[filename] = checksum
    for name, key in (("lifecycle-probe", "fixture_sha256"), ("lifecycle-mode", "observer_sha256")):
        if recorded_probes.get(str(work / "privilege-contracts/bin" / name)) != report[key]:
            raise ValueError("Lifecycle fixture or observer differs from its compiled hash inventory")
    evidence["privilege-contracts/results/probes.sha256"] = digest(probes)
    for event in report["events"]:
        stage = event["stage"]
        if event.get("command") != expected_commands[stage] or type(event.get("status")) is not int:
            raise ValueError("Lifecycle stage did not execute its exact approved command")
        relative = "lifecycle/logs/" + stage + ".log"
        if event.get("log") != relative or event.get("sha256") != digest(work / relative):
            raise ValueError("Lifecycle command log does not match the observed stage")
        output = (work / relative).read_text()
        if stage in ("fresh", "existing"):
            expected = f"PASS: guest-lifecycle.{stage} uid={uid} gid={gid} marker={report['nonce']}"
            if output.splitlines().count(expected) != 1:
                raise ValueError("Lifecycle guest identity/persistence assertion is absent")
        elif stage.endswith("-mode"):
            if mode_observation(output, uid, gid) != event.get("observation"):
                raise ValueError("Lifecycle mode observation differs from its live log")
        elif stage.endswith("-stopped") and output.splitlines().count("Verified Darling shutdown") != 1:
            raise ValueError("Lifecycle no-survivor assertion is absent")
        evidence[relative] = event["sha256"]
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--launcher", required=True, type=Path)
    parser.add_argument("--observer", required=True, type=Path)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    config, report = prepare(args)
    try:
        Lifecycle(config, report).perform()
    except (OSError, ValueError, KeyError, TypeError) as error:
        report["error"] = str(error)
    status = write_results(config, report)
    print(json.dumps(report, indent=2, sort_keys=True))
    return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
