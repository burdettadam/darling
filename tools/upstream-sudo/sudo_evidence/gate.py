"""Acceptance gate evidence. This module does not run guest operations."""

from collections import Counter
import re
import xml.etree.ElementTree as ET
from .phase import digest, output_digest


def junit_cases(root):
    """Read JUnit structure and counters without losing suite-level failures."""
    problems = []
    if root.tag not in ("testsuite", "testsuites"):
        return [], ["unrecognized JUnit root: " + root.tag]

    def walk(element):
        cases = []
        for child in element:
            if child.tag == "testsuite" or (child.tag == "testsuites" and element.tag == "testsuites"):
                cases.extend(walk(child))
            elif child.tag == "testcase" and element.tag == "testsuite":
                cases.append(child)
            elif child.tag in ("properties", "system-out", "system-err"):
                if child.findall(".//testcase") or child.findall(".//testsuite"):
                    problems.append("test cases hidden inside JUnit metadata")
            else:
                problems.append("unexpected JUnit suite element: " + child.tag)
        for attribute in ("tests", "failures", "errors", "skipped", "disabled"):
            value = element.get(attribute)
            if value is None:
                continue
            if not re.fullmatch(r"[0-9]+", value):
                problems.append("invalid JUnit counter: " + attribute)
            elif attribute == "tests":
                if int(value) != len(cases):
                    problems.append(f"JUnit tests counter is {value}, found {len(cases)} cases")
            elif int(value) != 0:
                problems.append("nonzero JUnit suite counter: " + attribute + "=" + value)
        return cases

    return walk(root), problems

def inspect_gate(work, requirement):
    label, milestone, statuses, junit, required, minimum = requirement
    result = {"gate": label, "milestone": milestone, "status": "passed",
              "tests": 0, "problems": [], "evidence": {}}
    missing, failed = [], []
    for name in statuses:
        relative = "results/" + name + ".status"
        path = work / relative
        try:
            value = path.read_text().strip()
            result["evidence"][relative] = digest(path)
            if value in ("not-run", "blocked"):
                missing.append(relative + ": " + value)
            elif value != "0":
                failed.append(relative + ": " + value)
        except FileNotFoundError:
            missing.append(relative + ": absent")
        except OSError as error:
            failed.append(relative + ": " + str(error))
    path = work / junit
    try:
        tree = ET.parse(path)
        cases, xml_problems = junit_cases(tree.getroot())
        failed.extend(xml_problems)
        names = [case.get("name", "") for case in cases]
        result["tests"] = len(cases)
        result["skipped"] = sum(case.find("skipped") is not None or
            case.get("status", "").lower() in ("notrun", "disabled", "skipped") for case in cases)
        result["evidence"][junit] = digest(path)
        if len(cases) < minimum:
            failed.append(f"incomplete suite: {len(cases)} cases, at least {minimum} required")
        duplicates = [name for name, count in Counter(names).items() if count != 1]
        if duplicates or "" in names:
            failed.append("missing or duplicate testcase names")
        absent = sorted(set(required) - set(names))
        if absent:
            failed.append("missing cases: " + ", ".join(absent))
        for case in cases:
            if (case.find("failure") is not None or case.find("error") is not None or
                    case.find("skipped") is not None or
                    case.get("status", "run").lower() not in ("run", "passed")):
                failed.append("not passed: " + case.get("name", "<unnamed>"))
    except FileNotFoundError:
        missing.append(junit + ": absent")
    except (ET.ParseError, OSError) as error:
        failed.append(junit + ": " + str(error))
    if failed:
        result["status"] = "failed"
    elif missing:
        result["status"] = "not_run"
    result["problems"] = failed + missing
    return result
