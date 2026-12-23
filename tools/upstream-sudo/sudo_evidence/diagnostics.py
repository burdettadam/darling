"""Acceptance diagnostics evidence. This module does not run guest operations."""

import json
import re
import xml.etree.ElementTree as ET
from .inventory import SERVER_CACHE
from .gate import junit_cases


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
    if root == generation == manifest == b"":
        notes.append("The CLI build left the protected legacy generation unset. "
                     "Indexed overlay ownership checks do not exercise protected legacy guest stat.")
    elif (composefs == b"" and managed_stat == b"ON" and root and
          re.fullmatch(rb"/[-A-Za-z0-9_./+]+", root) and
          all(part not in (b"", b".", b"..") for part in root[1:].split(b"/")) and
          generation and re.fullmatch(rb"[0-9a-f]{32}", generation) and
          manifest and re.fullmatch(rb"[0-9a-f]{64}", manifest) and manifest != b"0" * 64):
        notes.append("The CLI build configured a protected legacy generation with managed stat. "
                     "Runtime selection still requires independent evidence.")
    return notes

def entry_diagnostics(work, gates):
    """Summarize sealed observations without changing any gate or printing guest text."""
    notes = []
    groups = gates["Supplementary groups"]
    if groups["status"] == "failed" and groups.get("phase_seal_sha256"):
        results = work / "privilege-contracts/results"
        try:
            metadata = json.loads((results / "credential-entry-metadata.json").read_text())
            cases, _ = junit_cases(ET.parse(results / "groups.xml").getroot())
            rows = {}
            for case in cases:
                matches = re.findall(r"^Group lane: expected=(\d+:\d+/\d+:\d+) observed=(\d+:\d+/\d+:\d+)$",
                                     case.findtext("system-out") or "", re.MULTILINE)
                if len(matches) == 1:
                    rows[case.get("name")] = matches[0]
            baseline, actual = rows["guest-groups.normal"]
            uid, gid = baseline.split("/")
            real_uid, real_gid = uid.split(":")[0], gid.split(":")[0]
            targets = (f"{real_uid}:0/{gid}", f"{uid}/{real_gid}:0", f"{real_uid}:0/{real_gid}:0")
            if (metadata["complete_match"] is True and metadata["qualifies_credential_entry"] is False
                    and len(cases) == 4 and actual == baseline == f"{real_uid}:{real_uid}/{real_gid}:{real_gid}"
                    and int(real_uid) and int(real_gid)
                    and all(rows["guest-groups." + lane] == (target, baseline)
                            for lane, target in zip(("setuid", "setgid", "setid"), targets))):
                notes.append("Guest stat matched the credential fixtures. All three set-ID group tests "
                             "observed the ordinary caller's IDs at entry.")
        except (OSError, ValueError, TypeError, KeyError, ET.ParseError):
            pass
    boundary = gates["Credential fork and exec transition boundaries"]
    if boundary["status"] == "not_run" and boundary.get("phase_seal_sha256"):
        try:
            status = (work / "results/credential-fork-boundary.status").read_text().strip()
            built = (work / "results/credential-fork-boundary-build.status").read_text().strip()
            if built == "0" and re.fullmatch("[1-9][0-9]{0,2}", status):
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
