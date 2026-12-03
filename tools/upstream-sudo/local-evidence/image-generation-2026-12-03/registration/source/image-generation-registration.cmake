	add_test(NAME image_generation_publisher
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/image-generation.py)
	set_tests_properties(image_generation_publisher PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
