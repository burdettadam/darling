#!/usr/bin/env python3
import importlib.util
import io
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("join", Path(__file__).resolve().parent.parent / "ci-wait-producers.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
sha = "a" * 40
def row(name, state="completed", conclusion="success", run=42, digest=sha):
    return {"name": name, "status": state, "conclusion": conclusion, "run_id": run, "head_sha": digest}
def state(*jobs, prefix="", count=None):
    return m.producer_state({"jobs": list(jobs), "total_count": len(jobs) if count is None else count}, 42, sha, prefix)
def refuse(*jobs, **options):
    try:
        state(*jobs, **options)
    except ValueError:
        return
    raise AssertionError("unqualified join accepted")
assert state(row("build-core"), row("build-server"))
assert not state(row("build-core"))
assert not state(row("build-core"), row("build-server", "in_progress", None))
assert state(row("selected-parallel / build-core"), row("selected-parallel / build-server"), prefix="selected-parallel / ")
assert not state(row("build-core"), row("build-server"), prefix="selected-parallel / ")
refuse(row("build-core"), row("build-server", conclusion="failure"))
refuse(row("build-core"), row("build-server", conclusion="cancelled"))
refuse(row("build-core"), row("build-server", run=41))
refuse(row("build-core"), row("build-server", digest="b"*40))
refuse(row("build-core"), row("build-core"), row("build-server"))
refuse(row("build-core"), row("build-server"), count=101)
env = {"GITHUB_REPOSITORY": m.REPOSITORY, "RUNNER_ENVIRONMENT": "github-hosted",
       "GITHUB_API_URL": "https://api.github.com", "GITHUB_WORKFLOW": next(iter(m.WORKFLOWS)),
       "MANAGED_EXEC_PROFILE": "selected", "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "2",
       "GITHUB_SHA": sha, "CI_ACTIONS_READ_TOKEN": "test-token"}
class Opener:
    def __init__(self, cases): self.cases = iter(cases)
    def open(self, request, timeout):
        assert request.full_url.endswith("/runs/42/attempts/2/jobs?per_page=100")
        assert timeout == 15
        return io.BytesIO(json.dumps(next(self.cases)).encode())
tick = [0]
def sleep(seconds): tick[0] += seconds
m.wait(env, clock=lambda: tick[0], sleep=sleep,
       opener=Opener([{"total_count": 1, "jobs": [row("build-core")]},
                      {"total_count": 2, "jobs": [row("build-core"), row("build-server")]}]))
assert tick[0] == 10
try:
    m.wait(env, clock=lambda: tick[0], sleep=sleep, deadline_seconds=10,
           opener=Opener([{"total_count": 1, "jobs": [row("build-core")]}]))
except TimeoutError:
    pass
else:
    raise AssertionError("producer wait unbounded")
print("same-attempt producer join controls passed")
