#!/usr/bin/env python3
"""Bounded diagnostic runner calibration and Ninja dependency-weighted timing."""
import argparse
import hashlib
import heapq
import json
from pathlib import Path
import re
import statistics
import subprocess
import tempfile
import time


def calibrate():
    # Use fixed inputs and independently report CPU hashing and compiler work.
    data = bytes(1024 * 1024)
    samples = []
    for _ in range(3):
        start = time.monotonic()
        for _ in range(256):
            hashlib.sha256(data).digest()
        samples.append(time.monotonic() - start)
    code = b'template<int N> struct T { static constexpr int x = T<N-1>::x + 1; }; template<> struct T<0> { static constexpr int x=0; }; int main(){return T<500>::x;}'
    compiler = []
    for _ in range(3):
        start = time.monotonic()
        subprocess.run(['/usr/bin/clang++', '-std=c++17', '-x', 'c++', '-fsyntax-only', '-'],
                       input=code, check=True, timeout=20)
        compiler.append(time.monotonic() - start)
    print(json.dumps({'sha256_256_mib_median_seconds': round(statistics.median(samples), 4),
                      'clang_template_median_seconds': round(statistics.median(compiler), 4),
                      'cpu_count': __import__('os').cpu_count()}, sort_keys=True))


def critical_path(graph, timings):
    nodes, edges, rule_nodes = {}, [], set()
    # Ninja GraphViz prints raw labels, not JSON strings. A multi-output rule
    # emits edges to all outputs, but only outputs reached from the requested
    # target get node declarations. The unnamed siblings are terminal sinks.
    for line in graph.splitlines():
        m = re.fullmatch(r'"(0x[0-9a-fA-F]+)" \[label="(.*)"(, shape=ellipse)?\]', line.strip())
        if m:
            if m[1] in nodes and nodes[m[1]] != m[2]:
                raise ValueError('conflicting Ninja node declaration')
            nodes[m[1]] = m[2]
            if m[3]:
                rule_nodes.add(m[1])
        m = re.match(r'"(0x[0-9a-fA-F]+)" -> "(0x[0-9a-fA-F]+)"', line.strip())
        if m:
            edges.append((m[1], m[2]))
    if not nodes or not edges or any(a not in nodes for a, _ in edges):
        raise ValueError('unrecognized Ninja graph')
    for a, b in edges:
        if b not in nodes:
            if a not in rule_nodes:
                raise ValueError('undeclared Ninja output without multi-output rule')
            nodes[b] = None
    weights = {n: timings.get(label, 0) if n not in rule_nodes and label is not None else 0
               for n, label in nodes.items()}
    sinks = {k: [] for k in nodes}
    indegree = dict.fromkeys(nodes, 0)
    for a, b in edges:
        sinks[a].append(b)
        indegree[b] += 1
    queue = [n for n in nodes if not indegree[n]]
    heapq.heapify(queue)
    score = dict(weights)
    parents = {}
    visited = 0
    while queue:
        n = heapq.heappop(queue)
        visited += 1
        for child in sinks[n]:
            candidate = score[n] + weights[child]
            if candidate > score[child]:
                score[child] = candidate
                parents[child] = n
            indegree[child] -= 1
            if not indegree[child]:
                heapq.heappush(queue, child)
    if visited != len(nodes):
        raise ValueError('Ninja graph contains a cycle')
    n = max(score, key=score.get)
    total = score[n]
    path = []
    while True:
        if weights[n]:
            path.append((nodes[n], weights[n]))
        if n not in parents:
            break
        n = parents[n]
    if not path:
        raise ValueError('Ninja graph has no matching timed outputs')
    return total, path[::-1]


def report(build):
    log = build / '.ninja_log'
    timings = {}
    for row in log.read_text().splitlines()[1:]:
        start, end, _, output, _ = row.split('\t')
        duration = int(end) - int(start)
        if duration < 0:
            raise ValueError('negative Ninja duration')
        timings[output] = duration
    # Bound graph size on disk before reading; no build or installation occurs.
    with tempfile.TemporaryFile() as f:
        subprocess.run(['/usr/bin/ninja', '-t', 'graph', 'all'], cwd=build,
                       stdout=f, check=True, timeout=30)
        if f.tell() > 32 * 1024 * 1024:
            raise ValueError('Ninja graph exceeds diagnostic bound')
        f.seek(0)
        total, path = critical_path(f.read().decode(), timings)
    print(f'Dependency-weighted Ninja path: {total / 1000:.2f}s, {len(path)} timed edges')
    for label, duration in sorted(path, key=lambda row: -row[1])[:12]:
        print(f'{duration / 1000:.2f}s {label[:180]}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--calibrate', action='store_true')
    mode.add_argument('--build', type=Path)
    args = parser.parse_args()
    if args.calibrate:
        calibrate()
    else:
        report(args.build)


if __name__ == '__main__':
    main()
