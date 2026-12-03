cmake_minimum_required(VERSION 3.14)
project(third_batch_registration NONE)
enable_testing()
find_package(Python3 REQUIRED COMPONENTS Interpreter)
	add_test(NAME installed_library_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/installed-library-metadata.py)
	set_tests_properties(installed_library_metadata PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME framework_install_ownership
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/framework-install-ownership.py)
	set_tests_properties(framework_install_ownership PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
