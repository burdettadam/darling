"""Acceptance diagnostics evidence. This module does not run guest operations."""

import hashlib
import json
import re
import xml.etree.ElementTree as ET

from .gate import junit_cases
from .inventory import AUTHENTICATION_CASES, SERVER_CACHE


def server_build_notes(work, build_phase):
    """The indexed overlay receipt alone cannot identify the executable startup path."""
    if build_phase.get("status") != "passed":
        return []
    try:
        # Only the digest is sealed. Never copy cache values into the report.
        entries = (work / SERVER_CACHE).read_bytes().splitlines()
    except OSError:
        return []

    def cache_value(name, kind):
        prefix = name + b":"
        key = prefix + kind + b"="
        matches = [line for line in entries if line.startswith(prefix)]
        if len(matches) == 1 and matches[0].startswith(key):
            return matches[0][len(key):]
        return None

    notes = []
    composefs = cache_value(b"DARLING_COMPOSEFS_INSTALLATION_ROOT", b"PATH")
    if composefs == b"":
        notes.append("The CLI build left the Composefs installation root unset. "
                     "Indexed overlay ownership checks do not exercise Composefs startup.")
    elif composefs and composefs.startswith(b"/"):
        notes.append("The CLI build configured a Composefs installation root. "
                     "Runtime selection still requires independent evidence.")

    root = cache_value(b"DARLING_LEGACY_GENERATION_ROOT", b"STRING")
    generation = cache_value(b"DARLING_LEGACY_GENERATION_ID", b"STRING")
    manifest = cache_value(b"DARLING_LEGACY_MANIFEST_SHA256", b"STRING")
    managed_stat = cache_value(b"DARLING_MANAGED_PATH_STAT", b"BOOL")
    held_metadata = cache_value(b"DARLING_HELD_PATH_METADATA", b"BOOL")
    # Managed stat also enables descriptor metadata. Only name the narrower
    # route when the full CLI cache explicitly rules out managed stat.
    route = None
    if managed_stat == b"ON":
        route = "managed stat"
    elif managed_stat == b"OFF" and held_metadata == b"ON":
        route = "held descriptor metadata"
    if root == generation == manifest == b"":
        notes.append("The CLI build left the protected legacy generation unset. "
                     "Indexed overlay ownership checks do not exercise protected legacy guest stat.")
    elif (composefs == b"" and route and root and
          re.fullmatch(rb"/[-A-Za-z0-9_./+]+", root) and
          all(part not in (b"", b".", b"..") for part in root[1:].split(b"/")) and
          generation and re.fullmatch(rb"[0-9a-f]{32}", generation) and
          manifest and re.fullmatch(rb"[0-9a-f]{64}", manifest) and manifest != b"0" * 64):
        notes.append(f"The CLI build configured a protected legacy generation with {route}. "
                     "Runtime selection still requires independent evidence.")
    return notes

def fork_entry_rejected(work):
    """Only classify the isolated pre-fork case from the sealed primitives phase."""
    try:
        report = json.loads((work / "privilege-contracts/results/credential-fork-boundary.json").read_bytes())
        expected = report["native_expected"]
        observed = report["observations"]["fixture_error"]
        uid, gid = expected["uid"], expected["gid"]
        return (report["kind"] == "credential-fork-boundary" and report["format"] == 1
                and report["status"] == "not_reached" and report["stage"] == "fixture-entry-rejected"
                and report["fork_qualified"] is False and report["cleanup"]["completed"] is True
                and [item["event"] for item in report["events"]] == ["fixture-entry-rejected"]
                and type(uid) is type(gid) is int and 0 < uid < 2**32 - 1 and 0 < gid < 2**32 - 1
                and observed["detail"] == 1 and observed["ruid"] == observed["euid"] == uid
                and observed["rgid"] == observed["egid"] == gid)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def authentication_entry_rejected(work, gate):
    """Recognize only the complete, sealed set of pre-PAM fixture failures."""
    if gate.get("status") != "failed" or not gate.get("phase_seal_sha256"):
        return False
    report = "pam-contracts/results/sudo-authentication.xml"
    failure = "FAIL: the fixture enters through the separately validated ordinary-to-root guest set-ID path"
    try:
        data = (work / report).read_bytes()
        if hashlib.sha256(data).hexdigest() != gate["evidence"][report]:
            return False
        cases, problems = junit_cases(ET.fromstring(data))
        if any(problem != f"nonzero JUnit suite counter: failures={len(AUTHENTICATION_CASES)}"
               for problem in problems):
            return False
        if sorted(case.get("name", "") for case in cases) != sorted(AUTHENTICATION_CASES):
            return False
        for case in cases:
            if [child.tag for child in case if child.tag != "properties"] != ["failure", "system-out"]:
                return False
            lines = (case.findtext("system-out") or "").splitlines()
            name = case.get("name").split(".", 1)[1]
            result = f"SUDO_AUTH_CONTRACT_RESULT case={name} checks=2 failures=1"
            if [line for line in lines if line == failure or line.startswith("SUDO_AUTH_CONTRACT_RESULT")] != [failure, result]:
                return False
        return True
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError):
        return False


def entry_diagnostics(work, gates):
    """Summarize sealed observations without changing any gate or printing guest text."""
    notes = []
    groups = gates["Supplementary groups"]
    if groups["status"] == "failed" and groups.get("phase_seal_sha256"):
        results = work / "privilege-contracts/results"
        try:
            metadata = json.loads((results / "credential-entry-metadata.json").read_text())
            if (metadata["complete_match"] is True and metadata["qualifies_credential_entry"] is False
                    and groups.get("execution_entry") == {"normal": "matched", "setuid": "unchanged",
                                                        "setgid": "unchanged", "setid": "unchanged"}):
                notes.append("Guest stat matched the credential fixtures. All three set-ID group tests "
                             "observed the ordinary caller's IDs at entry.")
        except (OSError, ValueError, TypeError, KeyError):
            pass
    if authentication_entry_rejected(work, gates.get("Sudo authentication and account rejection", {})):
        notes.append("All five sudo authentication fixtures stopped at set-ID entry before PAM ran.")
    boundary = gates["Credential fork and exec transition boundaries"]
    if boundary["status"] == "not_run" and boundary.get("phase_seal_sha256"):
        try:
            status = (work / "results/credential-fork-boundary.status").read_text().strip()
            built = (work / "results/credential-fork-boundary-build.status").read_text().strip()
            if built == "0" and re.fullmatch("[1-9][0-9]{0,2}", status):
                if fork_entry_rejected(work):
                    notes.append("The fork probe stopped before fork(). The guest retained the caller's "
                                 "effective UID and GID at entry. Fork inheritance remains untested by this probe.")
                else:
                    notes.append("The separate fork probe failed. The combined fork and exec suite has no result.")
        except (OSError, ValueError):
            pass
    return notes


def ownership_diagnostics(work, direct_phase):
    """Explain independently observed disagreement only from one sealed invocation."""
    if direct_phase.get('status') != 'passed':
        return []
    from ownership_observations import compare
    root = work / 'direct-contracts'
    notes = []
    for label, suffix in (('initial', ''), ('restart', '-restart')):
        try:
            expected = (root / 'results/pam-metadata-expected.txt').read_bytes()
            observed = (root / f'logs/pam-installed-descriptor-metadata{suffix}.log').read_bytes()
            recorded = json.loads((root / f'results/pam-installed-descriptor-comparison{suffix}.json').read_text())
            report = compare(expected, observed)
            if recorded != report:
                continue
            wrong = len(report['agree_but_wrong_rows'])
            if wrong:
                notes.append(f"At {label}, pathname and descriptor metadata agreed on {wrong}/{report['rows']} "
                             "fixture rows whose independently declared metadata differed.")
        except (OSError, ValueError, TypeError):
            continue
    return notes
