#!/usr/bin/env python3
import hashlib
import json
import pathlib
import subprocess
import sys
root = pathlib.Path(__file__).resolve().parent
source = root / 'lsan-control.cpp'
binary = root / 'lsan-control'
commands = [[ '/usr/bin/c++', '-std=c++17', '-g', '-O1', '-pthread', '-fsanitize=address', '-fno-omit-frame-pointer', str(source), '-o', str(binary)], [str(binary)]]
receipt = {'kind':'minimal-independent-leak-sanitizer-runtime-control', 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'commands': commands, 'results': []}
path = root / 'lsan-control-commands.json'
path.write_text(json.dumps(receipt, indent=2) + '\n')
for argv in commands:
	result = subprocess.run(argv)
	receipt['results'].append({'argv':argv, 'returncode':result.returncode})
	path.write_text(json.dumps(receipt, indent=2) + '\n')
	if result.returncode:
		sys.exit(result.returncode)
