cmake_minimum_required(VERSION 3.13)
project(darling_storage_experiment C)
include(CTest)
find_package(Python3 REQUIRED COMPONENTS Interpreter)

add_executable(storage_fixture storage.c)
set_target_properties(storage_fixture PROPERTIES C_STANDARD 11 C_STANDARD_REQUIRED YES)
target_compile_options(storage_fixture PRIVATE -Wall -Wextra -Werror)

if(BUILD_TESTING)
    foreach(lane native default override-stat)
        add_test(NAME sudo-storage.${lane}
            COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/run-lane.py"
                "$<TARGET_FILE:storage_fixture>" "${lane}")
        set_tests_properties(sudo-storage.${lane} PROPERTIES
            LABELS "storage;diagnostic"
            RUN_SERIAL TRUE
            TIMEOUT 300)
    endforeach()
endif()
