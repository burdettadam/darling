cmake_minimum_required(VERSION 3.14)
project(staged_callback_registration NONE)
enable_testing()
find_package(Python3 COMPONENTS Interpreter REQUIRED)
	add_test(NAME setcap_installation_staging
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/setcap-install.py)
	set_tests_properties(setcap_installation_staging PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
