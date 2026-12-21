cmake_minimum_required(VERSION 3.14)
project(metadata_registration NONE)
enable_testing()
find_package(Python3 REQUIRED COMPONENTS Interpreter)
set(DARLING_SOURCE "/workspace/scratch/8c7f57c41726/darling")
	add_test(NAME framework_resource_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${DARLING_SOURCE}/tests/framework-resource-metadata.py)
	set_tests_properties(framework_resource_metadata PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
