#!/usr/bin/env python3
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location("perf", Path(__file__).resolve().parent.parent / "ci-performance-report.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
sha = "a"*40
def job(name, start="2026-12-22T12:00:00Z", end="2026-12-22T12:10:00Z", conclusion="success", digest=sha):
    return {"name":name,"run_id":42,"head_sha":digest,"status":"completed","conclusion":conclusion,
            "started_at":start,"completed_at":end}
def shape(*jobs): return {"total_count":len(jobs),"jobs":list(jobs)}
baseline=m.summarize(shape(job(m.LEGACY[0])),m.LEGACY,42,sha)
candidate=m.summarize(shape(*[job(n,end="2026-12-22T12:09:00Z") for n in m.PARALLEL]),m.PARALLEL,42,sha)
assert baseline["wall_seconds"]==600 and candidate["wall_seconds"]==540
assert m.compare(baseline,candidate)["assessment"]=="improvement"
assert m.compare(candidate,baseline)["assessment"]=="regression"
for payload in [shape(),shape(job(m.LEGACY[0],conclusion="failure")),
                shape(job(m.LEGACY[0],digest="b"*40)),
                shape(job(m.LEGACY[0]),job(m.LEGACY[0]))]:
    try: m.summarize(payload,m.LEGACY,42,sha)
    except ValueError: pass
    else: raise AssertionError("unqualified timing accepted")
print("qualification timing controls passed")
