#!/usr/bin/env python3
"""Select the qualified parallel path only for an unmodified selected pair."""
import json
import os
import re
from pathlib import Path

ACTIVE = "refs/heads/work/sudo-managed-exec"
FALSE_OPTIONS = {
    "default_fork", "indexed_copy_up", "archive_cache", "pair_parser",
    "prefetch_crates", "prefetch_archives", "wide_source_batches",
    "parallel_related", "pristine_packages_first", "fast_source_retry",
    "parallel_host_checks", "share_crates", "share_native", "share_initrd",
    "share_helpers", "profile_compiles", "legacy_selected",
}

def selected_route(ref, event_name, event):
    if ref != ACTIVE:
        return "legacy"
    if event_name == "push":
        message = (event.get("head_commit") or {}).get("message", "")
        markers = set(re.findall(r"\[ci [^\]\r\n]+\]", message))
        # Other selectors or benchmarks keep their exact existing semantics.
        return "parallel" if markers == {"[ci selected-group]"} else "legacy"
    if event_name != "workflow_dispatch":
        return "legacy"
    values = event.get("inputs") or {}
    allowed = FALSE_OPTIONS | {"profile", "group_related", "generator", "share_upstream"}
    if set(values) - allowed:
        return "legacy"
    def is_true(name, default=False):
        return values.get(name, default) in (True, "true")
    def is_false(name):
        return values.get(name, False) in (False, "false")
    return ("parallel" if values.get("profile") == "selected" and
            is_true("group_related") and values.get("generator", "auto") == "auto" and
            is_true("share_upstream", True) and all(is_false(k) for k in FALSE_OPTIONS)
            else "legacy")

if __name__ == "__main__":
    result = selected_route(os.environ["GITHUB_REF"], os.environ["GITHUB_EVENT_NAME"],
                            json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
    print("mode=" + result)
