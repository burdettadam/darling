project(wrapgen)

cmake_minimum_required(VERSION 3.13)

if(COMMAND cmake_policy)
	cmake_policy(SET CMP0003 NEW)
	cmake_policy(SET CMP0005 NEW)
endif(COMMAND cmake_policy)

add_executable(wrapgen wrapgen.cpp)
target_compile_features(wrapgen PRIVATE cxx_std_11)
find_package(PkgConfig REQUIRED)
pkg_check_modules(WRAPGEN_ELF REQUIRED libelf)
# Keep the host compiler's implicit system directories in their original order.
# An explicit -isystem /usr/include breaks libstdc++'s #include_next <stdlib.h>.
list(REMOVE_ITEM WRAPGEN_ELF_INCLUDE_DIRS "/usr/include" ${CMAKE_CXX_IMPLICIT_INCLUDE_DIRECTORIES})
target_include_directories(wrapgen SYSTEM PRIVATE ${WRAPGEN_ELF_INCLUDE_DIRS})
target_compile_options(wrapgen PRIVATE ${WRAPGEN_ELF_CFLAGS_OTHER})
target_link_libraries(wrapgen PRIVATE dl ${WRAPGEN_ELF_LINK_LIBRARIES})
target_link_options(wrapgen PRIVATE ${WRAPGEN_ELF_LDFLAGS_OTHER})

# This tool is useful for packaging to detect ELF dependencies inside Mach-O libraries,
# which standard distro tools cannot do.
if (DEFINED WITH_PRINT_WRAPPED_ELF)
	add_executable(print_wrapped_elf print_wrapped_elf.cpp)
endif (DEFINED WITH_PRINT_WRAPPED_ELF)

# Checks the arm64 trampolines and GL stack-argument adapters wrapgen emits;
# runs them on arm64 hosts
find_package(Python3 QUIET COMPONENTS Interpreter)
if (Python3_Interpreter_FOUND)
	# The native host tools can also be built from a separate CMake source tree.
	get_filename_component(WRAPGEN_DARLING_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../.." ABSOLUTE)
	add_test(NAME wrapgen_elf_symbols
		COMMAND ${CMAKE_COMMAND} -E env CC=${CMAKE_C_COMPILER}
			${Python3_EXECUTABLE} ${WRAPGEN_DARLING_SOURCE_DIR}/tests/wrapgen/elf-symbols.py
			$<TARGET_FILE:wrapgen>)
	add_test(NAME wrapgen_arm64_wrappers
		COMMAND ${CMAKE_COMMAND} -E env CC=${CMAKE_C_COMPILER}
			${Python3_EXECUTABLE} ${WRAPGEN_DARLING_SOURCE_DIR}/tests/wrapgen/arm64-wrappers.py
			--wrapgen $<TARGET_FILE:wrapgen> --source-dir ${WRAPGEN_DARLING_SOURCE_DIR})
	add_test(NAME wrapgen_variadic_warning
		COMMAND ${CMAKE_COMMAND} -E env CC=${CMAKE_C_COMPILER}
			${Python3_EXECUTABLE} ${WRAPGEN_DARLING_SOURCE_DIR}/tests/wrapgen/variadic-warning.py
			--wrapgen $<TARGET_FILE:wrapgen>)
endif()
