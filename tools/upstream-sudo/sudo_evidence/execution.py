"""Independent entry-ID checks for the four real guest group probes."""
import hashlib
import re
import xml.etree.ElementTree as ET

from .gate import junit_cases

REPORT = "privilege-contracts/results/groups.xml"
LANES = ("normal", "setuid", "setgid", "setid")
ROW = re.compile(r"^Group lane: expected=([0-9]+:[0-9]+/[0-9]+:[0-9]+) "
                 r"observed=([0-9]+:[0-9]+/[0-9]+:[0-9]+)$", re.MULTILINE)


def entries(work, checksum):
    data = (work / REPORT).read_bytes()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError("execution entry report changed")
    cases, _ = junit_cases(ET.fromstring(data))
    rows = {}
    for case in cases:
        name = case.get("name", "")
        output = case.findall("system-out")
        matches = ROW.findall(output[0].text or "") if len(output) == 1 else []
        if len(matches) != 1 or name in rows:
            raise ValueError("missing or ambiguous execution entry observation")
        rows[name] = matches[0]
    if set(rows) != {"guest-groups." + lane for lane in LANES}:
        raise ValueError("incomplete execution entry matrix")
    uid, gid = (pair.split(":")[0] for pair in rows["guest-groups.normal"][0].split("/"))
    if any(len(field) > 10 or field.startswith("0") or int(field) >= 2**32 - 1 for field in (uid, gid)):
        raise ValueError("invalid ordinary execution baseline")
    results = {}
    for lane in LANES:
        eu = "0" if lane in ("setuid", "setid") else uid
        eg = "0" if lane in ("setgid", "setid") else gid
        expected, actual = rows["guest-groups." + lane]
        if expected != f"{uid}:{eu}/{gid}:{eg}":
            raise ValueError("inconsistent expected execution identity")
        results[lane] = ("matched" if actual == expected else
                         "unchanged" if actual == f"{uid}:{uid}/{gid}:{gid}" else "mismatch")
    return results


def inspect_execution(work, gate):
    # This adds a refusal to the existing sealed gate. It cannot convert
    # a failed group operation, skipped test or missing seal to a pass.
    if not gate.get("phase_seal_sha256") or gate["status"] == "not_run":
        return
    try:
        observed = entries(work, gate["evidence"][REPORT])
        gate["execution_entry"] = observed
        failed = [name for name, result in observed.items() if result != "matched"]
        if failed:
            raise ValueError("execution identity mismatch in " + ", ".join(failed))
    except (OSError, ValueError, KeyError, ET.ParseError) as error:
        gate["status"] = "failed"
        gate["problems"].append(str(error))
