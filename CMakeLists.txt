cmake_minimum_required(VERSION 3.14)

SET(CMAKE_SYSTEM_NAME Linux)

# Detect host architecture before project() since CMAKE_HOST_SYSTEM_PROCESSOR
# may not be available yet
execute_process(COMMAND uname -m OUTPUT_VARIABLE _HOST_ARCH OUTPUT_STRIP_TRAILING_WHITESPACE)

# The target defaults to the host. A toolchain file or -DCMAKE_SYSTEM_PROCESSOR
# may choose another one, which makes this a cross build.
if (NOT DEFINED CMAKE_SYSTEM_PROCESSOR)
	if (_HOST_ARCH MATCHES "aarch64|arm64")
		SET(CMAKE_SYSTEM_PROCESSOR "aarch64")
	else()
		SET(CMAKE_SYSTEM_PROCESSOR "x86-64")
	endif()
endif()

if (CMAKE_SYSTEM_PROCESSOR MATCHES "aarch64|arm64")
	set(_TARGET_ARCH_ARM64 TRUE)
else()
	set(_TARGET_ARCH_ARM64 FALSE)
endif()
if (_HOST_ARCH MATCHES "aarch64|arm64")
	set(_HOST_ARCH_ARM64 TRUE)
else()
	set(_HOST_ARCH_ARM64 FALSE)
endif()

# CMAKE_CROSSCOMPILING is always true here (CMAKE_SYSTEM_NAME is set above and
# forced again after project()), so it cannot tell a cross build apart.
# DARLING_CROSS_BUILD is set when the Linux side of Darling (mldr,
# darlingserver, the launcher) is built for another architecture than the
# build machine's, so tools that run during the build must be built separately.
if (NOT _TARGET_ARCH_ARM64 STREQUAL _HOST_ARCH_ARM64)
	set(_DARLING_CROSS_DEFAULT ON)
else()
	set(_DARLING_CROSS_DEFAULT OFF)
endif()
option(DARLING_CROSS_BUILD "Build the build-time tools for the build machine separately" ${_DARLING_CROSS_DEFAULT})
option(DARLING_LLVM_HOST_COMMANDS "Use LLVM for build-machine lipo and otool" ON)
set(DARLING_HOST_LLVM_DIR "" CACHE PATH "LLVM CMake package for build-machine tools")
# A directory holding the build-time tools of an earlier build (the host-tools-build directory of a
# DARLING_CROSS_BUILD, for the same DARLING_ARCHS), to use instead of building them again.
set(DARLING_PREBUILT_TOOLS_DIR "" CACHE PATH "Use the build-time tools already built in this directory")
if (DARLING_PREBUILT_TOOLS_DIR AND NOT DARLING_CROSS_BUILD)
	message(FATAL_ERROR "DARLING_PREBUILT_TOOLS_DIR needs DARLING_CROSS_BUILD=ON: only that build takes its tools from a separate directory")
endif()

# This allows setting the compiler with -DCMAKE_C_COMPILER when configuring.
if (NOT DEFINED CMAKE_C_COMPILER)
	find_program(CMAKE_C_COMPILER NAMES
		"clang"
		"clang-4.0"
		"clang-6.0"
		"clang-7"
		"clang-9"
		"clang-10"
		"clang-11"
		"clang-12"
		"clang-13"
		"clang-14"
		"clang-15"
		"clang-16"
		"clang-17"
		"clang-18"
		"clang-19"
		"clang-20"
		"clang-21"
		"clang-22"
		"clang-23"
)
endif(NOT DEFINED CMAKE_C_COMPILER)

if (NOT DEFINED CMAKE_CXX_COMPILER)
	find_program(CMAKE_CXX_COMPILER NAMES
		"clang++"
		"clang++-4.0"
		"clang++-6.0"
		"clang++-7"
		"clang++-9"
		"clang++-10"
		"clang++-11"
		"clang++-12"
		"clang++-13"
		"clang++-14"
		"clang++-15"
		"clang++-16"
		"clang++-17"
		"clang++-18"
		"clang++-19"
		"clang++-20"
		"clang++-21"
		"clang++-22"
		"clang++-23"
)
endif(NOT DEFINED CMAKE_CXX_COMPILER)

option(DARLING_NO_CCACHE "Disable ccache usage" OFF)

find_program(CCACHE_PROGRAM ccache)
if(CCACHE_PROGRAM AND NOT DARLING_NO_CCACHE)
    set_property(GLOBAL PROPERTY RULE_LAUNCH_COMPILE "${CCACHE_PROGRAM}")
endif()

SET(CMAKE_SKIP_RPATH TRUE)

# technically ignored by CMake when building on non-Apple platforms, but it's already a standard variable for the
# SDK deployment target, so we'll just use it and then add it to the compiler flags manually
set(CMAKE_OSX_DEPLOYMENT_TARGET 11.0 CACHE STRING "The version of macOS we're simulating")

project(darling)

# Most of Darling is built for Darwin. Without this, a toolchain file that sets it to FALSE (as
# distributions' build tools do) makes custom commands such as `true` resolve to the Darwin
# executable targets of the same name, which cannot run on the host.
set(CMAKE_CROSSCOMPILING TRUE)

enable_language(ASM)

# CMake's default ASM rule appends to an existing archive (unlike C/C++), which fails once ranlib has made it fat.
# Use the same steps as the C/C++ rules instead: delete the archive, then create it anew with `ar qc`
set(CMAKE_ASM_CREATE_STATIC_LIBRARY
  "${CMAKE_COMMAND} -E rm -f <TARGET>"
  # q - Append the object (faster alternative to '-r'. Doesn't check if object already exist).
  # c - Don't print warning message if archive does not already exist
  "<CMAKE_AR> qc <TARGET> <LINK_FLAGS> <OBJECTS>"
  "<CMAKE_RANLIB> <TARGET>")

set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "core")

set(CMAKE_MODULE_PATH "${CMAKE_SOURCE_DIR}/cmake")
# CMAKE_INSTALL_BINDIR and CMAKE_INSTALL_FULL_BINDIR, where the host programs go
include(GNUInstallDirs)
include(clang_version_check)
include(InstallSymlink)
include(darling_guest_metadata)
include(darling_install_library)
include(darling_android)
include(MacroEnsureOutOfSourceBuild)
include(dsym)
include(xcproj)
include(architecture)
include(create_symlink)
include(write_if_different)
include(darling_open_source_sdk)

set(CLANG_RECOMMENDED_MINIMUM_VERSION 11)
clang_version_check(${CMAKE_C_COMPILER} c ${CLANG_RECOMMENDED_MINIMUM_VERSION})
clang_version_check(${CMAKE_CXX_COMPILER} cpp ${CLANG_RECOMMENDED_MINIMUM_VERSION})

MACRO_ENSURE_OUT_OF_SOURCE_BUILD()

set(DARLING_TOP_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}")
set(DARLING_NO_EXECUTABLES OFF)
set(CMAKE_C_IMPLICIT_LINK_LIBRARIES "")
set(CMAKE_CXX_IMPLICIT_LINK_LIBRARIES "")

if (${CMAKE_HOST_SYSTEM_PROCESSOR} MATCHES "i686|i386")
	message(FATAL_ERROR "This software can only be built on x86-64 or aarch64 systems")
endif (${CMAKE_HOST_SYSTEM_PROCESSOR} MATCHES "i686|i386")

SET(IGNORED_WARNINGS "-Wno-nullability-completeness -Wno-deprecated-declarations -Wno-availability")

if (${CMAKE_C_COMPILER_ID} STREQUAL "Clang" AND NOT ${CMAKE_C_COMPILER_VERSION} VERSION_LESS "3.9")
	SET(IGNORED_WARNINGS "${IGNORED_WARNINGS} -Wno-expansion-to-defined")
endif (${CMAKE_C_COMPILER_ID} STREQUAL "Clang" AND NOT ${CMAKE_C_COMPILER_VERSION} VERSION_LESS "3.9")

if(${CMAKE_C_COMPILER_ID} STREQUAL "Clang" AND ${CMAKE_C_COMPILER_VERSION} VERSION_GREATER_EQUAL "11")
	# newer Clang chokes on the idiomatic way to use CF_ENUM; e.g. like this:
	#     typedef CF_ENUM(int, MyEnum) {
	#       MY_ENUM_THING,
	#       MY_ENUM_OTHER_THING,
	#       # etc...
	#     }
	set(IGNORED_WARNINGS "${IGNORED_WARNINGS} -Wno-elaborated-enum-base -Wno-undef-prefix")
	set(ASM_IGNORED_WARNINGS "${ASM_IGNORED_WARNINGS} -Wno-undef-prefix")
endif()

# DARLING: clang 16+ promoted several long-standing warnings to errors by default
# (implicit-function-declaration, implicit-int, etc.). Lots of Darling's vendored
# C code predates C99 strictness; reverting these to warnings keeps the build
# moving without auditing every legacy source file.
if(${CMAKE_C_COMPILER_ID} STREQUAL "Clang" AND ${CMAKE_C_COMPILER_VERSION} VERSION_GREATER_EQUAL "16")
	set(IGNORED_WARNINGS "${IGNORED_WARNINGS} -Wno-error=implicit-function-declaration -Wno-error=implicit-int -Wno-error=int-conversion -Wno-error=incompatible-function-pointer-types")
endif()

# DARLING: clang 22 also makes incompatible-pointer-types an error by default.
if(${CMAKE_C_COMPILER_ID} STREQUAL "Clang" AND ${CMAKE_C_COMPILER_VERSION} VERSION_GREATER_EQUAL "22")
	set(IGNORED_WARNINGS "${IGNORED_WARNINGS} -Wno-error=incompatible-pointer-types")
endif()

SET(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} ${IGNORED_WARNINGS}")
SET(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} ${IGNORED_WARNINGS}")

# newer Clang emits ObjC literals as constant objects (NSConstantArray, etc.) that our Foundation does not provide
include(CheckCCompilerFlag)
check_c_compiler_flag(-fno-objc-constant-literals HAS_NO_OBJC_CONSTANT_LITERALS)
if(HAS_NO_OBJC_CONSTANT_LITERALS)
	set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -fno-objc-constant-literals")
	set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fno-objc-constant-literals")
endif()

set(CMAKE_ASM_FLAGS "${CMAKE_ASM_FLAGS} ${ASM_IGNORED_WARNINGS}")
SET(CMAKE_C_FLAGS_DEBUG "-O0 -ggdb")
SET(CMAKE_CXX_FLAGS_DEBUG "-O0 -ggdb")

# Without a build type, CMake adds no optimisation or debug info flags at all.
# Build optimised with debug info unless a build type is chosen explicitly.
if (NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
	set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING
		"Choose the type of build: Debug, Release, RelWithDebInfo or MinSizeRel." FORCE)
endif()

# Darling has always been built with assertions enabled, and the pre-generated
# JavaScriptCore LLInt headers (LLIntOffsets/*/debug) only match a build where
# ASSERT_ENABLED is set. Keep the optimisation and debug info flags, but drop
# the -DNDEBUG that CMake adds to the non-debug build types.
foreach (lang C CXX ASM)
	foreach (config RELEASE RELWITHDEBINFO MINSIZEREL)
		string(REPLACE "-DNDEBUG" "" CMAKE_${lang}_FLAGS_${config} "${CMAKE_${lang}_FLAGS_${config}}")
	endforeach()
endforeach()

# prevent object filename conflicts for two source files that differ only in extension (e.g. `object.c` and `object.m`)
set(CMAKE_C_OUTPUT_EXTENSION ".c.o")
set(CMAKE_CXX_OUTPUT_EXTENSION ".cpp.o")
set(CMAKE_OBJC_OUTPUT_EXTENSION ".m.o")

if(CMAKE_POSITION_INDEPENDENT_CODE)
	SET(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -fPIC")
	SET(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fPIC")
	set(_pie_flag "-pie")
	# ELF needs -pie. For Mach-O clang ignores it and warns; ld64 makes those programs PIE by default
	if(CMAKE_C_COMPILER_ID STREQUAL "Clang" AND CMAKE_C_COMPILER_VERSION VERSION_GREATER_EQUAL "14")
		set(_pie_flag "--start-no-unused-arguments -pie --end-no-unused-arguments")
	endif()
	SET(CMAKE_EXE_LINKER_FLAGS "${CMAKE_EXE_LINKER_FLAGS} ${_pie_flag}")
endif(CMAKE_POSITION_INDEPENDENT_CODE)

enable_language(ASM-ATT)

# The slices of every Mach-O binary Darling builds, any combination of i386, x86_64 and arm64
# (see cmake/architecture.cmake). The default is the slices a host of the target's architecture
# runs: arm64 alone on arm64, i386 and x86_64 on x86-64.
if (_TARGET_ARCH_ARM64)
	set(_DARLING_ARCHS_DEFAULT "arm64")
else()
	set(_DARLING_ARCHS_DEFAULT "i386;x86_64")
endif()
set(DARLING_ARCHS "${_DARLING_ARCHS_DEFAULT}" CACHE STRING
	"Architectures of the Mach-O slices to build, a list of i386, x86_64 and arm64")

# TARGET_i386, TARGET_x86_64 and TARGET_ARM64 used to be the options that chose the slices. When
# one is given (-DTARGET_ARM64=ON, or a build tree configured before DARLING_ARCHS), it adds that
# slice to DARLING_ARCHS or removes it, and is then dropped from the cache: generate_architecture()
# sets the TARGET_* variables from DARLING_ARCHS.
set(_darling_archs_updated "${DARLING_ARCHS}")
foreach (_darling_legacy IN ITEMS i386 x86_64 ARM64)
	get_property(_darling_legacy_set CACHE TARGET_${_darling_legacy} PROPERTY VALUE SET)
	if (_darling_legacy_set)
		string(TOLOWER "${_darling_legacy}" _darling_legacy_arch)
		if (TARGET_${_darling_legacy})
			list(APPEND _darling_archs_updated ${_darling_legacy_arch})
		else()
			list(REMOVE_ITEM _darling_archs_updated ${_darling_legacy_arch})
		endif()
		message(DEPRECATION "TARGET_${_darling_legacy} is replaced by DARLING_ARCHS; "
			"it was applied to DARLING_ARCHS and removed from the cache")
		unset(TARGET_${_darling_legacy} CACHE)
	endif()
endforeach()
if (_darling_archs_updated)
	list(REMOVE_DUPLICATES _darling_archs_updated)
endif()
if (NOT "${_darling_archs_updated}" STREQUAL "${DARLING_ARCHS}")
	set(DARLING_ARCHS "${_darling_archs_updated}" CACHE STRING
		"Architectures of the Mach-O slices to build, a list of i386, x86_64 and arm64" FORCE)
endif()
option(DARLING_BUILD_MACHO
	"Build the Mach-O part of Darling; OFF builds only the parts that run on Linux (install component core_native)" ON)
option(DARLING_SKIP_EMPTY_SLICES
	"Skip, instead of failing on, the libraries none of whose slices is in DARLING_ARCHS (for a build of some slices only)" OFF)
option(DEBIAN_PACKAGING "Packaging for Debian" OFF)
option(ENABLE_TESTS "Install in-prefix unit tests" OFF)
option(DARLING_BUILD_UIDEBUG "Build and install darling-uidebug, an inspector for AppKit applications" OFF)
option(REGENERATE_SDK "Regenerate Header Files For Open Source SDK" OFF)
option(ADHOC_CODESIGN "Ad-hoc sign every Mach-O image Darling builds" ON)
option(DARLING_ACCELERATE_BACKENDS "Use native OpenBLAS and libyuv adapters (x86_64 only)" ON)
option(DARLING_PPC "Build a 32-bit PowerPC slice of a whitelist of libraries (needs the GCC toolchain in DARLING_PPC_TOOLCHAIN)" OFF)
# Declared here for CLI builds, which do not add cocotron; cocotron declares it too for cocotron-only configures, and a
# second option() is a no-op.
option(DARLING_REEXPORT_SWIFT_OVERLAYS "Re-export the CoreGraphics, AppKit and Network Swift overlays even without a Swift toolchain in this build" OFF)

# Host-side unit tests, run with ctest from the build directory
enable_testing()

add_test(NAME finder_info_resource_decoder
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/finder-info-resource-decoder-host.sh"
		"${CMAKE_SOURCE_DIR}" "${HOST_CC}")

# Compile sudo regression tests for the host, including during cross builds.
add_test(NAME sudo_parser
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/sudo-host.sh"
		"${CMAKE_SOURCE_DIR}" parser "${HOST_CC}")
add_test(NAME sudo_cli
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/sudo-host.sh"
		"${CMAKE_SOURCE_DIR}" cli "${HOST_CC}")
add_test(NAME sudo_identity
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/sudo-host.sh"
		"${CMAKE_SOURCE_DIR}" identity "${HOST_CC}")

# What launchctl deletes at boot, run on a scratch directory
add_test(NAME launchctl_empty_dir
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/launchd/empty-dir-host.sh"
		"${CMAKE_SOURCE_DIR}" fake "${HOST_CC}")
add_test(NAME launchctl_empty_dir_mounts
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/launchd/empty-dir-host.sh"
		"${CMAKE_SOURCE_DIR}" mounts "${HOST_CC}")
# empty_dir.c exits with 77 without user namespaces or unprivileged overlayfs
set_tests_properties(launchctl_empty_dir_mounts PROPERTIES SKIP_RETURN_CODE 77)

# launchctl leaves the host's loopback interface alone
add_test(NAME launchctl_loopback
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/launchd/loopback-setup-host.sh"
		"${CMAKE_SOURCE_DIR}" "${HOST_CC}")

# the wire format between WebKit.framework's proxy slices and the WebKit runner
add_test(NAME webkit_runner_wire
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/webkit-runner/wire-host.sh"
		"${CMAKE_SOURCE_DIR}" "${HOST_CC}")
add_test(NAME webkit_runner_modern
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/webkit-runner/modern-host.sh"
		"${CMAKE_SOURCE_DIR}" "${HOST_CC}")

add_test(NAME webkit_runner_legacy_wire
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/webkit-runner/legacy-host.sh"
		"${CMAKE_SOURCE_DIR}" "${HOST_CC}")
add_test(NAME webkit_runner_input_wire
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/webkit-runner/input-wire-host.sh"
		"${CMAKE_SOURCE_DIR}" "${HOST_CC}")

# the script value encoding of the same protocol
add_test(NAME webkit_runner_value
	COMMAND sh "${CMAKE_SOURCE_DIR}/tests/webkit-runner/value-host.sh"
		"${CMAKE_SOURCE_DIR}" "${HOST_CC}")

# Tests of the install and packaging scripts; they need no Darling build
find_package(Python3 QUIET COMPONENTS Interpreter)
option(DARLING_CI_METADATA_TEST_SHARDS "Run independent metadata unittest methods in two bounded workers" OFF)
if (Python3_Interpreter_FOUND)
	# Only the requested benchmark selects method sharding. Each CTest keeps
	# its name, full method membership, timeout, output checks and result.
	function(darling_add_metadata_test name script class)
		set(shard_env ${ARGN})
		if(DARLING_CI_METADATA_TEST_SHARDS)
			add_test(NAME "${name}"
				COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}" ${shard_env}
					${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tools/upstream-sudo/ci-unittest-shards.py
					${CMAKE_SOURCE_DIR}/tests/${script} "${class}")
			# CTest reserves these two slots against its existing CPU budget.
			set_tests_properties("${name}" PROPERTIES PROCESSORS 2)
		else()
			if(shard_env)
				add_test(NAME "${name}"
					COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}" ${shard_env}
						${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/${script})
			else()
				add_test(NAME "${name}"
					COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
						${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/${script})
			endif()
		endif()
	endfunction()
	add_test(NAME submodule_remotes
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/submodule-remotes.py)
	add_subdirectory(tests/quicktime)
	add_test(NAME swift_toolchain
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/swift-toolchain.py)
	add_test(NAME ppc_sanitize_objc_symlinks
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/ppc-sanitize-objc-symlinks.py ${CMAKE_SOURCE_DIR}/cmake/ppc/sanitize-objc.py)
	add_test(NAME check_imports
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/check-imports.py ${CMAKE_SOURCE_DIR}/tools/check-imports.py)
	add_test(NAME darling_stub_gen
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/darling-stub-gen.py)
	add_test(NAME xip_extract_cpio
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/xip-extract-cpio.py "${HOST_CC}")
	add_test(NAME coreaudio_ffmpeg_functions
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/ffmpeg-functions.py)
	add_test(NAME videotoolbox_hevc_references
		COMMAND sh -c "\"$0\" -Wall -o videotoolbox-hevc-references \"$1\" && ./videotoolbox-hevc-references"
			"${CMAKE_C_COMPILER}" "${CMAKE_SOURCE_DIR}/tests/videotoolbox-hevc-references.c"
		WORKING_DIRECTORY ${CMAKE_BINARY_DIR})
	add_test(NAME install_symlink
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/install-symlink.py)
	darling_add_metadata_test(guest_metadata_declarations guest-metadata-declarations.py GuestMetadataDeclarations)
	# The declaration suite runs many separate CMake projects. Each command
	# retains its own 25-second limit inside the fixture.
	set_tests_properties(guest_metadata_declarations PROPERTIES TIMEOUT 180 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME framework_resource_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/framework-resource-metadata.py)
	set_tests_properties(framework_resource_metadata PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME installed_library_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/installed-library-metadata.py)
	set_tests_properties(installed_library_metadata PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_cctools_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/guest-cctools-metadata.py)
	set_tests_properties(guest_cctools_metadata PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	darling_add_metadata_test(guest_runtime_support_metadata guest-runtime-support-metadata.py RuntimeSupportMetadata "PYTHONDONTWRITEBYTECODE=1")
	set_tests_properties(guest_runtime_support_metadata PROPERTIES TIMEOUT 180 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	darling_add_metadata_test(guest_resource_metadata guest-resource-metadata.py ResourceMetadata "PYTHONDONTWRITEBYTECODE=1")
	set_tests_properties(guest_resource_metadata PROPERTIES TIMEOUT 180 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_install_archive
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/guest-install-archive.py)
	set_tests_properties(guest_install_archive PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_install
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/guest-install.py)
	set_tests_properties(guest_install PROPERTIES TIMEOUT 90 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_certificate_archive
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}" "PYTHONDONTWRITEBYTECODE=1"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/guest-certificate-archive.py)
	set_tests_properties(guest_certificate_archive PROPERTIES TIMEOUT 180 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_lzma_archive
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}" "PYTHONDONTWRITEBYTECODE=1"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/guest-lzma-archive.py)
	set_tests_properties(guest_lzma_archive PROPERTIES TIMEOUT 120 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_command_manual_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}" "PYTHONDONTWRITEBYTECODE=1"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/guest-command-manual-metadata.py)
	set_tests_properties(guest_command_manual_metadata PROPERTIES TIMEOUT 90 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_hostcerts_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}" "PYTHONDONTWRITEBYTECODE=1"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/guest-hostcerts-metadata.py)
	set_tests_properties(guest_hostcerts_metadata PROPERTIES TIMEOUT 90 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME framework_install_ownership
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/framework-install-ownership.py)
	set_tests_properties(framework_install_ownership PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME setcap_installation_staging
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/setcap-install.py)
	set_tests_properties(setcap_installation_staging PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME guest_metadata_payloads
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/guest-metadata-payloads.py)
	set_tests_properties(guest_metadata_payloads PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME package_metadata
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/package-metadata.py)
	set_tests_properties(package_metadata PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME package_metadata_triggers
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/package-metadata-triggers.py)
	set_tests_properties(package_metadata_triggers PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME image_generation_publisher
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/image-generation.py)
	set_tests_properties(image_generation_publisher PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME composefs_installation_selection
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/composefs-installation-selection.py)
	set_tests_properties(composefs_installation_selection PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME complete_image_envelope
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/complete-image-envelope.py)
	set_tests_properties(complete_image_envelope PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME cli_image_coverage
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/image-coverage.py)
	set_tests_properties(cli_image_coverage PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME native_prefix_envelope_control
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tests/native-prefix-envelope.py)
	set_tests_properties(native_prefix_envelope_control PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME native_image_publication_control
		COMMAND ${Python3_EXECUTABLE} -I -B ${CMAKE_SOURCE_DIR}/tools/upstream-sudo/image-generation-native/tests.py)
	set_tests_properties(native_image_publication_control PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME direct_uninstall
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/direct-uninstall.py)
	set_tests_properties(direct_uninstall PROPERTIES TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED")
	add_test(NAME install_sdk
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/install-sdk.py)
	add_test(NAME android_layout
		COMMAND ${CMAKE_COMMAND} -P ${CMAKE_SOURCE_DIR}/tests/android-layout.cmake)
	add_test(NAME architecture
		COMMAND ${CMAKE_COMMAND} -P ${CMAKE_SOURCE_DIR}/tests/architecture.cmake)
	add_test(NAME darling_vulkan
		COMMAND ${CMAKE_COMMAND} -P ${CMAKE_SOURCE_DIR}/tests/darling-vulkan.cmake)
	add_test(NAME darling_unit
		COMMAND ${CMAKE_COMMAND} -P ${CMAKE_SOURCE_DIR}/tests/darling-unit.cmake)
	add_test(NAME cmake_mig_paths
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/cmake-mig-paths.py)
	add_test(NAME cmake_link_paths
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/cmake-link-paths.py)
	add_test(NAME cmake_swift_depfile
		COMMAND ${CMAKE_COMMAND} -E env "CMAKE=${CMAKE_COMMAND}"
			${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/cmake-swift-depfile.py)
	add_test(NAME opengl_generated
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/opengl-generated.py ${CMAKE_SOURCE_DIR})
	add_test(NAME uttype_newer_constants
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tests/uttype-newer-constants.py ${CMAKE_SOURCE_DIR})
	add_test(NAME debian_packaging
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/debian-packaging.py)
	# debian-packaging.py exits with 77 when debhelper is not installed
	set_tests_properties(debian_packaging PROPERTIES SKIP_RETURN_CODE 77)
	add_test(NAME rpm_packaging
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/rpm-packaging.py)
	# rpm-packaging.py exits with 77 when rpmspec is not installed
	set_tests_properties(rpm_packaging PROPERTIES SKIP_RETURN_CODE 77)
	add_test(NAME arch_packaging
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/arch-packaging.py)
	# arch-packaging.py exits with 77 when makepkg is not installed
	set_tests_properties(arch_packaging PROPERTIES SKIP_RETURN_CODE 77)
	# classic-gen self-test; exits with 77 when PyYAML or the Multiversal submodule is missing
	add_test(NAME classic_gen
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tools/classic-gen/test_gen.py
			${CMAKE_SOURCE_DIR}/src/external/multiversal/defs)
	set_tests_properties(classic_gen PROPERTIES SKIP_RETURN_CODE 77)
	add_test(NAME classic_gen_cfm68k
		COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_SOURCE_DIR}/tools/classic-gen/test_cfm68k.py
			${CMAKE_SOURCE_DIR}/src/external/multiversal/defs)
	set_tests_properties(classic_gen_cfm68k PROPERTIES SKIP_RETURN_CODE 77)
	add_test(NAME target_conditionals
		COMMAND sh ${CMAKE_SOURCE_DIR}/tests/headers/target-conditionals.sh ${CMAKE_SOURCE_DIR})
	add_test(NAME carboncore_folders_header
		COMMAND sh ${CMAKE_SOURCE_DIR}/tests/headers/carboncore-folders-header.sh
			${CMAKE_SOURCE_DIR}/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk)
	add_test(NAME iosurface_module
		COMMAND sh ${CMAKE_SOURCE_DIR}/tests/headers/iosurface-module.sh
			${CMAKE_SOURCE_DIR}/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk)
	add_test(NAME coreaudio_wave_layout_tags
		COMMAND sh ${CMAKE_SOURCE_DIR}/tests/headers/coreaudio-wave-layout-tags.sh
			${CMAKE_SOURCE_DIR}/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk)
endif()

# tools/ctest-summary.sh on a ctest project of its own
add_test(NAME ctest_summary
	COMMAND sh ${CMAKE_CURRENT_SOURCE_DIR}/tools/ctest-summary-test.sh ${CMAKE_CTEST_COMMAND})
# tools/uninstall on fake installations
add_test(NAME uninstall_script
	COMMAND sh ${CMAKE_SOURCE_DIR}/tests/uninstall.sh ${CMAKE_SOURCE_DIR})
# the generated darling-desktop of a build with another CMAKE_INSTALL_BINDIR
add_test(NAME install_bindir
	COMMAND sh ${CMAKE_SOURCE_DIR}/tests/install-bindir.sh ${CMAKE_SOURCE_DIR})

if (DEBIAN_PACKAGING)
	set(COMPONENTS_DEFAULT "all")
else()
	set(COMPONENTS_DEFAULT "stock")
endif()

set(COMPONENTS "${COMPONENTS_DEFAULT}" CACHE STRING "Choose which components of Darling to build")
include(darling_parse_components)
darling_parse_components("${COMPONENTS}")

set(COMPILE_PY2_BYTECODE AUTO CACHE STRING "Pre-compile bytecode for Python 2 packages")
set_property(CACHE COMPILE_PY2_BYTECODE PROPERTY STRINGS AUTO ON OFF)

string(TOLOWER "${COMPILE_PY2_BYTECODE}" COMPILE_PY2_BYTECODE)

if (COMPILE_PY2_BYTECODE STREQUAL "auto")
	find_package(Python2 QUIET COMPONENTS Interpreter)

	if (Python2_Interpreter_FOUND)
		set(COMPILE_PY2_BYTECODE ON)
		message("Found Python 2; enabling pre-compilation of Python bytecode")
	else()
		set(COMPILE_PY2_BYTECODE OFF)
		message("Python 2 not available; bytecode compilation is disabled")
	endif (Python2_Interpreter_FOUND)
endif (COMPILE_PY2_BYTECODE STREQUAL "auto")

if (COMPILE_PY2_BYTECODE)
	find_package(Python2 REQUIRED COMPONENTS Interpreter)
endif (COMPILE_PY2_BYTECODE)

set(ENABLE_METAL AUTO CACHE STRING "Build Darling with Metal support")
set_property(CACHE ENABLE_METAL PROPERTY STRINGS AUTO ON OFF)

string(TOLOWER "${ENABLE_METAL}" BUILD_METAL)

include(darling_vulkan)
darling_select_metal("${BUILD_METAL}" BUILD_METAL)

FindDsymutil()
find_package(Setcap REQUIRED)

# Missing CMakeLists.txt must trigger an error
cmake_policy(SET CMP0014 NEW)

generate_architecture()
include(darling_library_directories)
darling_install_guest_library_directories()

# Programs are built for the 64-bit slices, so a build of the Mach-O part needs one of them. Only a build
# of some slices to be joined with the others later (the per-slice CI) may go without.
if (DARLING_BUILD_MACHO AND NOT DARLING_ARCHS_64BIT AND NOT DARLING_SKIP_EMPTY_SLICES)
	message(FATAL_ERROR "DARLING_ARCHS (${DARLING_ARCHS}) has no 64-bit slice: Darling's programs are built "
		"for x86_64 and/or arm64. Add one of them, or set DARLING_SKIP_EMPTY_SLICES=ON for a build of the "
		"other slices that is joined with a 64-bit one later.")
endif ()

# The ppc slice of the libraries that have one; nothing happens unless DARLING_PPC is ON
include(darling_ppc)
add_subdirectory(tests/ld64)

# Optional: builds the Swift SDK overlays in src/external/swift when a Swift toolchain is available
include(swift_toolchain)
include(darling_swift)

# Whether this is an Android build; the subdirectories use the result
darling_host_is_android(DARLING_ANDROID_HOST)

if(NOT DEBIAN_PACKAGING)
	# For a full direct install, run before payload rules, including src. CMP0082 NEW
	# (CMake 3.14) preserves this declaration order through subdirectory installs.
	# Staged (DESTDIR) installs must not touch running instances.
	set(DARLING_INSTALL_LAUNCHER "")
    if (NOT CMAKE_INSTALL_BINDIR STREQUAL "bin")
        set(DARLING_INSTALL_LAUNCHER "${CMAKE_INSTALL_FULL_BINDIR}/darling")
    endif()
    install(CODE "if (\"\$ENV{DESTDIR}\" STREQUAL \"\")
		execute_process(COMMAND bash \"${DARLING_TOP_DIRECTORY}/tools/shutdown-user.sh\" \"\${CMAKE_INSTALL_PREFIX}\" \"${DARLING_INSTALL_LAUNCHER}\"
			RESULT_VARIABLE DARLING_SHUTDOWN_RESULT)
		if (NOT DARLING_SHUTDOWN_RESULT STREQUAL \"0\")
			message(FATAL_ERROR \"Running Darling containers could not be shut down; installation stopped\")
		endif()
	endif()")
endif(NOT DEBIAN_PACKAGING)

# Create the base directories and aliases before component installs use them.
# CMP0082 NEW preserves this order instead of moving all root rules before src.
install(DIRECTORY DESTINATION libexec/darling/private)
install(DIRECTORY DESTINATION libexec/darling/private/etc)
install(DIRECTORY DESTINATION libexec/darling/private/var)
install(DIRECTORY DESTINATION libexec/darling/private/tmp)
install(DIRECTORY DESTINATION libexec/darling/private/var/tmp)

# Shared physical ancestors have one explicit owner in the core catalog, even
# when their children are installed by cli, gui or core_native. These are
# authored guest values; native creation/ownership never supplies metadata.
foreach(guest_directory IN ITEMS
	Library System System/Library System/Library/LaunchDaemons System/Volumes
	bin private/var/db private/var/db/timezone sbin
	usr/bin usr/libexec usr/libexec/darling usr/sbin usr/share)
	install(DIRECTORY DESTINATION "libexec/darling/${guest_directory}"
		DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
		COMPONENT core)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 0755 COMPONENT core)
endforeach()

# As on macOS, the shared temporary directories are world-writable with the sticky bit (the install
# command has no way to name the sticky bit, so it is set afterwards).
install(CODE "
	foreach (tmpdir private/tmp private/var/tmp)
		execute_process(COMMAND chmod 1777 \"\$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/\${tmpdir}\")
	endforeach ()
")
InstallSymlink(private/etc ${CMAKE_INSTALL_PREFIX}/libexec/darling/etc)
InstallSymlink(private/var ${CMAKE_INSTALL_PREFIX}/libexec/darling/var)

# Follow the host's resolver configuration, so that local DNS stubs and
# network changes apply in the guest. A copy edited inside a prefix stays
# in the prefix's own layer and takes precedence over this link.
InstallSymlink(/Volumes/SystemRoot/etc/resolv.conf ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/resolv.conf)
InstallSymlink(/Volumes/SystemRoot/etc/machine-id ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/machine-id)
InstallSymlink(/Volumes/SystemRoot/etc/nsswitch.conf ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/nsswitch.conf)

# The data volume of a macOS system holds the user's files. Here it is the same
# tree as the root, so paths under /System/Volumes/Data resolve as expected.
InstallSymlink(../.. ${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Volumes/Data)

install(DIRECTORY DESTINATION libexec/darling/Volumes)
install(DIRECTORY DESTINATION libexec/darling/Volumes/SystemRoot)
InstallSymlink(/ ${CMAKE_INSTALL_PREFIX}/libexec/darling/Volumes/DarlingEmulatedDrive)

install(DIRECTORY DESTINATION libexec/darling/proc)

install(DIRECTORY DESTINATION libexec/darling/var/root)
install(DIRECTORY DESTINATION libexec/darling/var/run)
InstallSymlink(/dev/log ${CMAKE_INSTALL_PREFIX}/libexec/darling/var/run/syslog)

install(DIRECTORY DESTINATION libexec/darling/usr)
install(DIRECTORY DESTINATION libexec/darling/usr/local)
install(DIRECTORY DESTINATION libexec/darling/usr/local/share)

InstallSymlink(/Volumes/SystemRoot/dev ${CMAKE_INSTALL_PREFIX}/libexec/darling/dev)
InstallSymlink(private/tmp ${CMAKE_INSTALL_PREFIX}/libexec/darling/tmp)

# An Android host has no /tmp and an application's temporary directory differs per application (its
# cache directory; $PREFIX/tmp under Termux). The guest's /private/tmp therefore stays a directory in the
# image, and the launcher links it to the host's temporary directory when it starts (see
# src/startup/launcher-tmp.c): TMPDIR as the launcher was started with it, or DARLING_ANDROID_TMPDIR.
set(DARLING_ANDROID_TMPDIR "" CACHE PATH "Android builds: host directory to use as the guest's /private/tmp when TMPDIR is not usable")
if (DARLING_ANDROID_HOST)
	# Host paths of the installation (/data/... on Android) resolve in the guest through a link named
	# like the host's first path component.
	darling_host_root_segment("${CMAKE_INSTALL_PREFIX}" DARLING_ANDROID_HOST_ROOT_SEGMENT)
	if (NOT DARLING_ANDROID_HOST_ROOT_SEGMENT STREQUAL "")
		InstallSymlink(/Volumes/SystemRoot/${DARLING_ANDROID_HOST_ROOT_SEGMENT} ${CMAKE_INSTALL_PREFIX}/libexec/darling/${DARLING_ANDROID_HOST_ROOT_SEGMENT})
	endif()
endif()

InstallSymlink(/proc/self/mounts ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/mtab)
#InstallSymlink(/Volumes/SystemRoot/etc/passwd ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/passwd)
#InstallSymlink(/Volumes/SystemRoot/etc/group ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/group)
InstallSymlink(/Volumes/SystemRoot/etc/localtime ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/localtime)

InstallSymlink(/Volumes/SystemRoot/usr/share/zoneinfo ${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/share/zoneinfo)
# macOS 10.13 and later keep the zone files in /var/db/timezone/zoneinfo, which
# libc and applications that read zone files themselves open. Point it at the
# zone directory above, so every reader finds the same data.
InstallSymlink(/usr/share/zoneinfo ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/var/db/timezone/zoneinfo)

install(DIRECTORY DESTINATION libexec/darling/Library/Preferences)

if (DARLING_BUILD_MACHO)
	# Install the in-prefix SDK so clang inside a guest finds one under
	# CommandLineTools/SDKs. Preserve intra-SDK relative symlinks while
	# dereferencing external symlinks, exclude usr/lib (which contains build-tree
	# symlinks), and lay build-generated headers over the installed copy.
	set(DARLING_CLT_SDK_SRC "Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk")
	set(DARLING_CLT_SDKS "${CMAKE_INSTALL_PREFIX}/libexec/darling/Library/Developer/CommandLineTools/SDKs")
	set(_darling_sdk_install_code [=[
		set(_sdk_dst "$ENV{DESTDIR}@DARLING_CLT_SDKS@/MacOSX.sdk")
		execute_process(
			COMMAND python3 "@DARLING_TOP_DIRECTORY@/tools/install-sdk.py"
				"${_sdk_dst}"
				"@CMAKE_SOURCE_DIR@/@DARLING_CLT_SDK_SRC@"
				--exclude-prefix usr/lib
				--overlay "@CMAKE_BINARY_DIR@/@DARLING_CLT_SDK_SRC@"
			RESULT_VARIABLE _sdk_rc)
		if(NOT _sdk_rc STREQUAL "0")
			message(FATAL_ERROR "Failed to install Darling SDK to ${_sdk_dst}: ${_sdk_rc}")
		endif()
	]=])
	string(CONFIGURE "${_darling_sdk_install_code}" _darling_sdk_install_code @ONLY)
	option(DARLING_SEPARATE_CLT_SDK "Stage the Command Line Tools SDK only via --component clt_sdk" OFF)
	set(_darling_sdk_install_args)
	if (DARLING_SEPARATE_CLT_SDK)
		set(_darling_sdk_install_args COMPONENT clt_sdk EXCLUDE_FROM_ALL)
	endif()
	install(CODE "${_darling_sdk_install_code}" ${_darling_sdk_install_args})
	InstallSymlink("MacOSX.sdk" "${DARLING_CLT_SDKS}/MacOSX10.13.sdk" ${_darling_sdk_install_args})
	unset(_darling_sdk_install_args)
endif()

# Explicit intended guest metadata for the literal base-image declarations above.
# These are physical names in the lower image, not guest aliases: installation
# through var/root and var/run reaches private/var/root and private/var/run.
# No metadata is inferred from native ownership, modes, host exports, or names.
# Unlisted objects (including other producers' implicit parents and the Android-only link) remain
# outside this partial declaration catalog. Nothing consumes it as authority yet.
foreach(guest_directory IN ITEMS
	private private/etc private/var Volumes Volumes/SystemRoot proc
	private/var/root private/var/run usr usr/local usr/local/share Library/Preferences)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 0755 COMPONENT core)
endforeach()
foreach(guest_directory IN ITEMS private/tmp private/var/tmp)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 1777 COMPONENT core)
endforeach()
darling_declare_guest_metadata(PATH etc TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET private/etc)
darling_declare_guest_metadata(PATH var TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET private/var)
darling_declare_guest_metadata(PATH tmp TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET private/tmp)
darling_declare_guest_metadata(PATH dev TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/dev)
darling_declare_guest_metadata(PATH private/etc/resolv.conf TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/resolv.conf)
darling_declare_guest_metadata(PATH private/etc/machine-id TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/machine-id)
darling_declare_guest_metadata(PATH private/etc/nsswitch.conf TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/nsswitch.conf)
darling_declare_guest_metadata(PATH System/Volumes/Data TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET ../..)
darling_declare_guest_metadata(PATH Volumes/DarlingEmulatedDrive TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /)
darling_declare_guest_metadata(PATH private/var/run/syslog TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /dev/log)
darling_declare_guest_metadata(PATH private/etc/mtab TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /proc/self/mounts)
darling_declare_guest_metadata(PATH private/etc/localtime TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/localtime)
darling_declare_guest_metadata(PATH usr/share/zoneinfo TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/usr/share/zoneinfo)
darling_declare_guest_metadata(PATH private/var/db/timezone/zoneinfo TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /usr/share/zoneinfo)

add_subdirectory(src)

# The optional ELF adapters share a single guest directory. Select its core
# declaration after both backend targets are known, including single-adapter builds.
if(TARGET darling-accelerate-elf OR TARGET darling-dmg-probe-elf)
	install(DIRECTORY DESTINATION libexec/darling/lib
		DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
		COMPONENT core)
	darling_declare_guest_metadata(PATH lib TYPE directory UID 0 GID 0 MODE 0755 COMPONENT core)
endif()

# Keep the two selected host checks in the same parallel build as the core,
# even when the rest of the Server test directory is excluded from all.
option(DARLING_BUILD_MESSAGE_QUEUE_TESTS "Build the two managed exec message queue tests with the core" OFF)
if (DARLING_BUILD_MESSAGE_QUEUE_TESTS)
	add_custom_target(darling_message_queue_tests ALL)
	add_dependencies(darling_message_queue_tests dserver_message_recv_reuse_test dserver_message_send_stall_test)
endif()

# Hosted benchmark only: change neither optimization level nor test links.
if (BURDETTIE_CI_CORE_OPT STREQUAL "icu-pipe")
    if (NOT TARGET icucore)
        message(FATAL_ERROR "ICU benchmark target missing")
    endif()
    target_compile_options(icucore PRIVATE "$<$<COMPILE_LANGUAGE:C,CXX>:-pipe>")
elseif (BURDETTIE_CI_CORE_OPT MATCHES "^(cmake-cache|server-cache|icu-pch|libcxx-cache|server-objects|expanded-native-cache|server-all-cache)$")
    if (NOT EXISTS "${BURDETTIE_CI_CORE_CACHE}" OR NOT EXISTS "/usr/bin/ccache")
        message(FATAL_ERROR "Private compiler cache missing")
    endif()
    set(ci_cache_targets dserver_process_filesystem_test dserver_open_file_description_test
        dserver_composefs_authority_test)
    if (BURDETTIE_CI_CORE_OPT STREQUAL "server-cache")
        set(ci_cache_targets darlingserver darlingserver_duct_tape)
    elseif (BURDETTIE_CI_CORE_OPT STREQUAL "server-objects")
        list(APPEND ci_cache_targets darlingserver darlingserver_duct_tape)
    elseif (BURDETTIE_CI_CORE_OPT STREQUAL "expanded-native-cache")
        list(APPEND ci_cache_targets dserver_image_generation_authority_test dserver_protected_generation_test
            dserver_message_recv_reuse_test dserver_message_send_stall_test)
    elseif (BURDETTIE_CI_CORE_OPT STREQUAL "libcxx-cache")
        # Independent static/dynamic objects retain distinct flags; ccache may
        # only hit when its exact preprocessed compiler inputs match.
        list(APPEND ci_cache_targets cxx_obj cxx_static)
    elseif (BURDETTIE_CI_CORE_OPT STREQUAL "server-all-cache")
        # Do not omit any test or change its definitions/flags/link inputs.
        # Cache only actual Server test executables, not custom build recipes.
        get_property(ci_server_targets DIRECTORY "${CMAKE_SOURCE_DIR}/src/external/darlingserver/tests"
            PROPERTY BUILDSYSTEM_TARGETS)
        set(ci_cache_targets "")
        foreach(ci_server_target IN LISTS ci_server_targets)
            get_target_property(ci_server_type "${ci_server_target}" TYPE)
            if (ci_server_target MATCHES "^dserver_.+_test$" AND ci_server_type STREQUAL "EXECUTABLE")
                list(APPEND ci_cache_targets "${ci_server_target}")
            endif()
        endforeach()
        list(LENGTH ci_cache_targets ci_server_test_count)
        if (ci_server_test_count LESS 8)
            message(FATAL_ERROR "Server compiler cache candidate has incomplete coverage")
        endif()
        message(STATUS "Server same-job compiler cache target count: ${ci_server_test_count}")
    elseif (BURDETTIE_CI_CORE_OPT STREQUAL "icu-pch")
        # C++ only; no altered ICU macros, sources, visibility, or link flags.
        target_precompile_headers(icucore PRIVATE
            "$<$<COMPILE_LANGUAGE:CXX>:${CMAKE_SOURCE_DIR}/src/external/icu/icu/icu4c/source/common/unicode/utypes.h>")
    endif()
    foreach(ci_target IN LISTS ci_cache_targets)
        if (NOT TARGET "${ci_target}")
            message(FATAL_ERROR "Compiler cache target missing: ${ci_target}")
        endif()
        set_target_properties("${ci_target}" PROPERTIES
            C_COMPILER_LAUNCHER "${CMAKE_COMMAND};-E;env;CCACHE_CONFIGPATH=${BURDETTIE_CI_CORE_CACHE};/usr/bin/ccache"
            CXX_COMPILER_LAUNCHER "${CMAKE_COMMAND};-E;env;CCACHE_CONFIGPATH=${BURDETTIE_CI_CORE_CACHE};/usr/bin/ccache")
    endforeach()
elseif (BURDETTIE_CI_CORE_OPT)
    message(FATAL_ERROR "Unknown core optimization")
endif()

if (DARLING_BUILD_MACHO)
	verify_sdk_header_include()
endif()

darling_install_guest_metadata_declarations()

option(DARLING_GENERATE_CLI_IMAGE_DECLARATIONS
	"Write the CLI image plan for separate verification of a finished private install" OFF)
if (DARLING_GENERATE_CLI_IMAGE_DECLARATIONS)
	include(darling_complete_image)
	darling_generate_cli_image_declarations()
endif()

# Capture regular-file bytes only after the full ordinary install has completed.
# Component installs leave a partial declaration set without a payload receipt.
darling_install_guest_metadata_payloads()

# tools/uninstall looks in <prefix>/bin; another program directory has to be named, without ".."
if (NOT CMAKE_INSTALL_BINDIR STREQUAL "bin")
	get_filename_component(DARLING_UNINSTALL_BINDIR "${CMAKE_INSTALL_FULL_BINDIR}" ABSOLUTE)
endif()
add_custom_target(uninstall
	COMMAND ${CMAKE_CURRENT_SOURCE_DIR}/tools/uninstall "${CMAKE_INSTALL_PREFIX}" ${DARLING_UNINSTALL_BINDIR}
	COMMENT "Uninstall Darling and kernel module"
	VERBATIM)

# Optional hosted full-integration scheduling experiment. No test membership,
# command, dependency, timeout, fixture or resource property is changed.
option(DARLING_CI_CTEST_COST_PRIORITY "Prioritize measured long-running host tests" OFF)
if (DARLING_CI_CTEST_COST_PRIORITY)
    if (CMAKE_VERSION VERSION_LESS 3.28)
        message(FATAL_ERROR "Hosted test cost scheduling requires CMake 3.28 or newer")
    endif()
    include("${CMAKE_CURRENT_SOURCE_DIR}/cmake/ci-ctest-costs.cmake")
    darling_ci_apply_ctest_costs("${CMAKE_CURRENT_SOURCE_DIR}")
endif()
