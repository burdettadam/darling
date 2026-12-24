#!/usr/bin/env python3
"""Run precisely the selected unittest class in two independently joined workers.

The caller must reserve two CTest PROCESSORS slots. The original test
entrypoint (including its setup, checks and subprocess timeouts) is run
with explicit unittest method selectors. No method can be omitted.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import re
from pathlib import Path
import subprocess
import sys
import unittest


def discover(path, class_name):
    # Use the runtime loader, not a static list of known test names. Keep the
    # import registered for modules that rely on their own module identity.
    spec = importlib.util.spec_from_file_location("_ci_unittest_shard_source", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    test_class = getattr(module, class_name)
    if not issubclass(test_class, unittest.TestCase):
        raise RuntimeError(f"Not a unittest class: {class_name}")
    methods = unittest.defaultTestLoader.getTestCaseNames(test_class)
    if not methods or len(methods) != len(set(methods)):
        raise RuntimeError("Empty or duplicate unittest method membership")
    return methods


def run_shard(path, class_name, methods):
    # Preserve the source script's original __main__ behavior and test
    # runner. Workdirs and fixture sources remain owned by each test method.
    command = [sys.executable, "-I", "-B", str(path)]
    command += [f"{class_name}.{method}" for method in methods]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, check=False)
    # unittest prints this summary even for tests with expected skips.
    counts = re.findall(r"^Ran (\d+) tests? in ", result.stdout, re.MULTILINE)
    good = result.returncode == 0 and counts == [str(len(methods))]
    return good, result.returncode, result.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("class_name")
    args = parser.parse_args()
    path = args.path.resolve(strict=True)
    methods = discover(path, args.class_name)
    shards = [methods[::2], methods[1::2]]
    shards = [shard for shard in shards if shard]
    assigned = [method for shard in shards for method in shard]
    if sorted(assigned) != sorted(methods) or len(assigned) != len(set(assigned)):
        raise RuntimeError("Unittest shard membership differs")
    print(f"CI_METADATA_SHARDS class={args.class_name} methods={len(methods)} workers={len(shards)}", flush=True)
    # Join both child processes even if one fails. Keep all source diagnostics.
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_shard, path, args.class_name, shard) for shard in shards]
        success = True
        for index, (shard, future) in enumerate(zip(shards, futures), 1):
            try:
                good, status, output = future.result()
            except Exception as error:
                good, status, output = False, 1, f"FAIL: {type(error).__name__}: {error}\n"
            print(f"CI_METADATA_SHARD index={index} methods={len(shard)} status={status}")
            print(output, end="" if output.endswith("\n") else "\n", flush=True)
            if not good:
                print("FAIL: unittest shard failed or did not run its full membership", flush=True)
                success = False
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
