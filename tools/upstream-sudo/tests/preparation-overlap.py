#!/usr/bin/env python3
"""Exercise the actual full-integration preparation worker with a mock assembler.

No real package, source, compiler, installer or guest operation is invoked.
"""
from pathlib import Path
import shlex
import subprocess
import tempfile

script = (Path(__file__).resolve().parent.parent / "build-integration.sh").read_text()
join = script[script.index("core_pid=\nassembler_pid="):script.index("for installed in")]
prep = script[script.index('ppc_tools="$work/ppc-tools"'):script.index("# Keep the exact optimized")]
cases = [
    # tuning, CPU count, assembler status, configure status, absent tool,
    # expected exit status, overlap and assembler worker count
    ("standard", 4, 0, 0, 0, 0, "false", 4),
    ("prep-overlap", 4, 0, 0, 0, 0, "true", 3),
    ("prep-overlap", 2, 0, 0, 0, 0, "false", 2),
    ("prep-overlap", 4, 11, 0, 0, 11, "true", 3),
    ("prep-overlap", 4, 0, 17, 0, 17, "true", 3),
    ("prep-overlap", 4, 11, 17, 0, 17, "true", 3),
    ("prep-overlap", 4, 0, 0, 1, 1, "true", 3),
]
cases = [(tuning, jobs, assembler_rc, configure_rc, missing, expected, overlap, workers, "false")
         for tuning, jobs, assembler_rc, configure_rc, missing, expected, overlap, workers in cases]
cases += [
    ("standard", 4, 0, 0, 0, 0, "true", 3, "true"),
    ("standard", 2, 0, 0, 0, 0, "false", 2, "true"),
    ("standard", 4, 11, 0, 0, 11, "true", 3, "true"),
]
for tuning, jobs, assembler_rc, configure_rc, missing, expected, overlap, workers, default in cases:
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work / "logs").mkdir()
        (work / "results").mkdir()
        setup = f"work={shlex.quote(directory)}; tuning={tuning}; JOBS={jobs}; DARLING_SRC=/tmp; CI_FULL_PREP_DEFAULT={default}; GITHUB_REF=refs/heads/work/sudo-managed-exec;\n"
        mock = f'''
run_logged() {{
    printf "%s\\n" "$*" >"$work/assembler-command"
    sleep 0.05
    echo "mock assembler status {assembler_rc}"
    if (( {assembler_rc} != 0 )); then return {assembler_rc}; fi
    if (( {missing} == 0 )); then
        mkdir -p "$ppc_tools/bin"
        touch "$ppc_tools/bin/powerpc-apple-darwin8-as"
        chmod +x "$ppc_tools/bin/powerpc-apple-darwin8-as"
    fi
}}
'''
        end = f'''
if (( {configure_rc} != 0 )); then exit {configure_rc}; fi
join_assembler
echo "CLI_BUILD_STARTED overlap=$prep_overlap"
'''
        result = subprocess.run(
            ["bash", "-c", "set -euo pipefail\n" + setup + join + mock + prep + end],
            text=True, capture_output=True, timeout=10, check=False,
        )
        assert result.returncode == expected, (tuning, result)
        assert (work / "results/build-integration.status").read_text().strip() == str(expected)
        assert f"PPC_TC_JOBS={workers}" in (work / "assembler-command").read_text()
        assert ("CLI_BUILD_STARTED" in result.stdout) == (expected == 0)
        if expected == 0:
            assert f"overlap={overlap}" in result.stdout
        if overlap == "true":
            assert "mock assembler status" in result.stdout
print(f"Passed all {len(cases)} preparation worker cases")
