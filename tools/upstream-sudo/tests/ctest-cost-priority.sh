#!/bin/bash
# Verify scheduling hints with a standalone multi-directory CMake project.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/source/child"
cat >"$work/source/CMakeLists.txt" <<'EOF'
cmake_minimum_required(VERSION 3.28)
project(ci_cost_fixture NONE)
enable_testing()
add_test(NAME guest_resource_metadata COMMAND "${CMAKE_COMMAND}" -E true)
add_test(NAME guest_metadata_declarations COMMAND "${CMAKE_COMMAND}" -E true)
set_tests_properties(guest_metadata_declarations PROPERTIES COST 2)
add_test(NAME untouched COMMAND "${CMAKE_COMMAND}" -E true)
add_subdirectory(child)
include("${CI_COST_MODULE}")
darling_ci_apply_ctest_costs("${CMAKE_CURRENT_SOURCE_DIR}")
get_test_property(guest_resource_metadata COST priority)
get_test_property(guest_metadata_declarations COST explicit)
get_test_property(untouched COST unrelated)
get_test_property(xnu_readonly_open_wrappers COST DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/child" nested)
get_test_property(xnu_readonly_open_wrappers TIMEOUT DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/child" timeout)
if (NOT priority STREQUAL "76" OR NOT explicit STREQUAL "2" OR
    NOT unrelated STREQUAL "NOTFOUND" OR NOT nested STREQUAL "18" OR NOT timeout STREQUAL "15")
    message(FATAL_ERROR "Unexpected scheduling hints (priority=${priority}, explicit=${explicit}, unrelated=${unrelated}, nested=${nested}, timeout=${timeout})")
endif()
EOF
cat >"$work/source/child/CMakeLists.txt" <<'EOF'
add_test(NAME xnu_readonly_open_wrappers COMMAND "${CMAKE_COMMAND}" -E true)
set_tests_properties(xnu_readonly_open_wrappers PROPERTIES TIMEOUT 15)
EOF
cmake -S "$work/source" -B "$work/build" -DCI_COST_MODULE="$repo/cmake/ci-ctest-costs.cmake"
ctest --test-dir "$work/build" --parallel 2 --no-tests=error --output-on-failure --output-junit "$work/results.xml"
python3 - "$work/results.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
assert {test.get("name") for test in root.iter("testcase")} == {
    "guest_resource_metadata", "guest_metadata_declarations", "untouched", "xnu_readonly_open_wrappers"
}
assert not list(root.iter("failure"))
PY
