#!/usr/bin/env python3
"""Bounded same-attempt producer join after independent hosted VM setup."""
import json
import os
import re
import time
import urllib.error
import urllib.request

REPOSITORY = "burdettadam/darling"
WORKFLOWS = {"Combined selected core and Server VM artifact qualification": "",
             "Managed exec validation on Linux 7.3": "selected-parallel / "}
PRODUCERS = ("build-core", "build-server")
MAX_RESPONSE = 2 * 1024 * 1024

def producer_state(payload, run_id, sha, prefix):
    jobs = payload["jobs"]
    if payload["total_count"] != len(jobs) or len(jobs) > 100:
        raise ValueError("incomplete same-attempt jobs page")
    names = {prefix + name for name in PRODUCERS}
    matched = {}
    for job in jobs:
        name = job.get("name")
        if name not in names:
            continue
        if name in matched or job.get("run_id") != run_id or job.get("head_sha") != sha:
            raise ValueError("producer name, run or source binding differs")
        matched[name] = job
        if job.get("status") == "completed" and job.get("conclusion") != "success":
            raise ValueError("same-attempt producer did not pass: " + name)
    return set(matched) == names and all(job.get("status") == "completed" and
                    job.get("conclusion") == "success" for job in matched.values())

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def wait(env=os.environ, *, clock=time.monotonic, sleep=time.sleep, deadline_seconds=2700, opener=None):
    if (env.get("GITHUB_REPOSITORY") != REPOSITORY or
        env.get("RUNNER_ENVIRONMENT") != "github-hosted" or
        env.get("GITHUB_API_URL") != "https://api.github.com" or
        env.get("GITHUB_WORKFLOW") not in WORKFLOWS or
        env.get("MANAGED_EXEC_PROFILE") not in ("selected", "childexec")):
        raise ValueError("not an approved independent hosted consumer")
    run, attempt, sha = env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"], env["GITHUB_SHA"]
    if not re.fullmatch("[1-9][0-9]*", run) or not re.fullmatch("[1-9][0-9]*", attempt) or not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("invalid run/source binding")
    url = f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100"
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + env["CI_ACTIONS_READ_TOKEN"],
                      "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    opener = opener or urllib.request.build_opener(NoRedirect())
    start = clock()
    while clock() - start < deadline_seconds:
        try:
            with opener.open(req, timeout=15) as response:
                raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ValueError("producer status response exceeds bound")
            if producer_state(json.loads(raw), int(run), sha, WORKFLOWS[env["GITHUB_WORKFLOW"]]):
                print(f"CI_PRODUCER_JOIN elapsed_seconds={clock()-start:.3f}", flush=True)
                return
        except urllib.error.HTTPError as error:
            if error.code not in (404, 429, 500, 502, 503, 504):
                raise ValueError(f"producer query failed: HTTP {error.code}") from None
        except (urllib.error.URLError, TimeoutError):
            pass
        sleep(10)
    raise TimeoutError("same-attempt producer join timed out without both passing")

if __name__ == "__main__":
    wait()
