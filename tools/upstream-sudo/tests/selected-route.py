#!/usr/bin/env python3
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("route", Path(__file__).resolve().parent.parent / "ci-selected-route.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
def push(message, ref=m.ACTIVE):
    return m.selected_route(ref, "push", {"head_commit": {"message": message}})
def dispatch(**overrides):
    values = {"profile": "selected", "group_related": "true", **overrides}
    return m.selected_route(m.ACTIVE, "workflow_dispatch", {"inputs": values})
assert push("Feature [ci selected-group]") == "parallel"
for message in ("Feature", "[ci ordinary-group] [ci selected-group]",
                "[ci selected-group] [ci optimization-round]", "[ci selected-group] [ci legacy-selected]",
                "[ci selected-group] [ci future-experiment]"):
    assert push(message) == "legacy"
assert push("[ci selected-group]", "refs/heads/other") == "legacy"
assert dispatch() == "parallel"
assert dispatch(generator="ninja") == "legacy"
assert dispatch(profile="childexec") == "legacy"
assert dispatch(group_related="false") == "legacy"
assert dispatch(share_upstream="false") == "legacy"
assert dispatch(unknown="false") == "legacy"
for option in m.FALSE_OPTIONS:
    assert dispatch(**{option: "true"}) == "legacy"
print("selected production route controls passed")
