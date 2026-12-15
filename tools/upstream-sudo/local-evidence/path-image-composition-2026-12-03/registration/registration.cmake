	add_test(NAME complete_image_envelope
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/complete-image-envelope.py)
	set_tests_properties(complete_image_envelope PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME native_image_publication_control
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tools/upstream-sudo/image-generation-native/tests.py)
	set_tests_properties(native_image_publication_control PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
