#!/usr/bin/env python3
"""Report exact qualified job critical-path time; never substitute timings for acceptance."""
from datetime import datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import urllib.request

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("producer_join", HERE / "ci-wait-producers.py")
join = importlib.util.module_from_spec(spec)
spec.loader.exec_module(join)
REFERENCE_RUN = 51188662376
REFERENCE_SHA = "fdd1acbb2020f4b6c9d427b036a2d20ec40bf57e"
BEST_RUN = 51215712073
BEST_SHA = "86d6f48dae1cb533c3ae57167b885b024922fcd9"
LEGACY = ("Native lifetime (selected)",)
PARALLEL = ("build-core", "build-server", "host-contracts",
            "qualify (selected, selected-fork)", "qualify (childexec, selected-child-exec)")

def summarize(payload, names, run, sha):
    if payload["total_count"] != len(payload["jobs"]) or len(payload["jobs"]) > 100:
        raise ValueError("incomplete jobs page")
    found = {}
    for job in payload["jobs"]:
        name = job.get("name")
        if name not in names:
            continue
        if (name in found or job.get("run_id") != run or job.get("head_sha") != sha or
            job.get("status") != "completed" or job.get("conclusion") != "success"):
            raise ValueError("qualification not established for " + name)
        start = datetime.fromisoformat(job["started_at"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00"))
        if start.tzinfo is None or end.tzinfo is None or end < start:
            raise ValueError("invalid job timestamps")
        found[name] = start, end
    if set(found) != set(names):
        raise ValueError("missing required qualification jobs")
    wall = (max(end for start, end in found.values()) -
            min(start for start, end in found.values())).total_seconds()
    if wall <= 0:
        raise ValueError("invalid qualification wall time")
    return {"wall_seconds": wall, "jobs": {name: (end-start).total_seconds()
                                          for name,(start,end) in sorted(found.items())}}

def compare(reference, candidate):
    change = 100 * (candidate["wall_seconds"] / reference["wall_seconds"] - 1)
    return {"reference": reference, "candidate": candidate, "change_percent": round(change, 2),
            "assessment": ("regression" if change >= 10 else
                           "improvement" if change <= -5 else "within-noise-band")}

def fetch(run, attempt):
    url = f"https://api.github.com/repos/{join.REPOSITORY}/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100"
    request = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["CI_ACTIONS_READ_TOKEN"],
             "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.build_opener(join.NoRedirect()).open(request, timeout=20) as response:
        raw = response.read(join.MAX_RESPONSE + 1)
    if len(raw) > join.MAX_RESPONSE:
        raise ValueError("job response exceeds bound")
    return json.loads(raw)

def main():
    if (os.environ.get("GITHUB_REPOSITORY") != join.REPOSITORY or
        os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or
        os.environ.get("GITHUB_API_URL") != "https://api.github.com" or
        os.environ.get("GITHUB_WORKFLOW") not in join.WORKFLOWS):
        raise ValueError("not the qualified hosted benchmark")
    run, attempt, sha = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"], os.environ["GITHUB_SHA"]
    if not re.fullmatch("[1-9][0-9]*", run) or not re.fullmatch("[1-9][0-9]*", attempt) or not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("invalid run or source")
    prefix = join.WORKFLOWS[os.environ["GITHUB_WORKFLOW"]]
    result = compare(summarize(fetch(REFERENCE_RUN, 1), LEGACY, REFERENCE_RUN, REFERENCE_SHA),
                     summarize(fetch(int(run), int(attempt)), tuple(prefix + n for n in PARALLEL), int(run), sha))
    fastest = compare(summarize(fetch(BEST_RUN, 1), PARALLEL, BEST_RUN, BEST_SHA), result["candidate"])
    print("CI_PERFORMANCE " + json.dumps(result, sort_keys=True))
    print("CI_FASTEST_REFERENCE " + json.dumps(fastest, sort_keys=True))
    if fastest["assessment"] == "regression":
        print("::warning::Indexed qualification wall time is at least 10% slower than the fastest qualified reference; rebenchmark before changing defaults.")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as out:
        out.write("## Qualification performance\n\n"
                  f"- Historical reference: {result['reference']['wall_seconds']:.1f}s\n"
                  f"- Current qualified job span: {result['candidate']['wall_seconds']:.1f}s\n"
                  f"- Change: {result['change_percent']:+.2f}% ({result['assessment']})\n\n"
                  f"- Fastest qualified reference: {fastest['reference']['wall_seconds']:.1f}s\n"
                  f"- Change vs fastest: {fastest['change_percent']:+.2f}% ({fastest['assessment']})\n\n"
                  "Timing only; runner allocation and source changes can confound comparisons. "
                  "This report does not establish acceptance or automatically switch defaults.\n")

if __name__ == "__main__":
    main()
