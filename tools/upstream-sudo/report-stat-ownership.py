#!/usr/bin/env python3
"""Reject invalid guest runs, then compare the complete before/after results."""
import os
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

work = Path(sys.argv[1])
phase = sys.argv[2]
assert phase in {"baseline", "fixed"}
expected = {
    f"{mode}-{abi}-{fixture}"
    for mode in ("ordinary", "root", "selected")
    for abi in ("inode64", "legacy")
    for fixture in ("root", "other")
}
rows = {}
for line in (work / "results" / f"{phase}-status.tsv").read_text().splitlines():
    name, launcher, guest = line.split("\t")
    assert name not in rows, f"Duplicate case: {name}"
    log = (work / "logs" / f"{phase}-{name}.log").read_text()
    matches = re.findall(r"^File ownership: (\d+) checks, (\d+) failures$", log, re.M)
    assert len(matches) == 1, f"Missing/ambiguous guest completion: {name}"
    checks, failures = map(int, matches[0])
    assert checks == 13, f"An API call did not complete successfully: {name}"
    assert "FAIL: getattrlist" not in log, f"Existing getattrlist contract failed: {name}"
    assert int(guest) == bool(failures), f"Exit and assertion count disagree: {name}"
    assert int(launcher) in {0, int(guest)}, f"Launcher failed: {name}"
    rows[name] = (int(launcher), int(guest), failures)
assert rows.keys() == expected, "Incomplete guest comparison matrix"

table = [
    f"## Stat ownership: {phase}",
    "",
    "Full core CMake all-target build and normal installation; x86_64 guest.",
    "Two native file owners, three guest identities, both stat ABIs.",
    "",
    "| Case | Launcher exit | Guest exit | Failed ownership checks |",
    "|---|---:|---:|---:|",
]
table += [f"| {name} | {launcher} | {guest} | {failures} |"
          for name, (launcher, guest, failures) in sorted(rows.items())]
if phase == "baseline":
    for name, (_, _, failures) in rows.items():
        mode, _, fixture = name.split("-")
        caller = {"ordinary": (os.getuid(), os.getgid()), "root": (0, 0), "selected": (123, 456)}[mode]
        owner = (0, 0) if fixture == "root" else (12345, 23456)
        expected_failures = 3 * sum(actual != expected for actual, expected in zip(caller, owner))
        assert failures == expected_failures, f"Unexpected baseline ownership result: {name}"
    table += ["", "Baseline metadata mismatch reproduced; getattrlist succeeded in every case."]
else:
    assert all(row == (0, 0, 0) for row in rows.values()), "Fixed guest ownership regression failed"

    def ctests(label):
        root = ET.parse(work / "results" / f"{label}-ctest.xml").getroot()
        result = {}
        for test in root.iter("testcase"):
            state = "failed" if test.find("failure") is not None or test.find("error") is not None else (
                "skipped" if test.find("skipped") is not None else "passed")
            assert test.attrib["name"] not in result
            result[test.attrib["name"]] = state
        assert result, "No CTest results recorded"
        status = int((work / "results" / f"{label}-ctest.status").read_text())
        expected_status = 8 if "failed" in result.values() else 0
        assert status == expected_status, f"Invalid CTest execution: {label}, exit {status}"
        return result

    before, after = ctests("baseline"), ctests("fixed")
    assert before.keys() == after.keys(), "Registered CTest set changed"
    regressions = {name: (before[name], after[name]) for name in before
                   if after[name] != before[name] and after[name] != "passed"}
    assert not regressions, f"New CTest failures/skips: {regressions}"
    existing = {name: status for name, status in after.items() if status != "passed"}
    table += ["", "All 156 ownership checks passed. No additional CTest failures or skips.",
              f"Compared {len(after)} registered CTests; remaining baseline nonpasses: {existing}.",
              "This changes reported file metadata only. It does not establish privileged file access or setuid execution."]

output = "\n".join(table) + "\n"
print(output)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        summary.write(output + "\n")
