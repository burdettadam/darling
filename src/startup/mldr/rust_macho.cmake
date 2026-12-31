# SPDX-License-Identifier: GPL-3.0-or-later
# Explicit source checkout. Never resolve a moving branch or download at build time.
set(BURDETTIE_MACHO_DIR "" CACHE PATH "Burdettie OS checkout containing the private host ABI")
# Darling forces CMAKE_CROSSCOMPILING even for its native host tools.
# Use its Linux build switch and normalize the project and uname spellings.
string(REPLACE "x86-64" "x86_64" macho_cpu "${CMAKE_SYSTEM_PROCESSOR}")
string(REPLACE "arm64" "aarch64" macho_cpu "${macho_cpu}")
string(REPLACE "arm64" "aarch64" macho_host "${CMAKE_HOST_SYSTEM_PROCESSOR}")
include(CheckCSourceCompiles)
check_c_source_compiles("
    #include <features.h>
    #ifndef __GLIBC__
    #error glibc required
    #endif
    int main(void) { return 0; }" MLDR_GLIBC)
if (DARLING_CROSS_BUILD OR DARLING_ANDROID_HOST OR NOT MLDR_GLIBC OR NOT CMAKE_SYSTEM_NAME STREQUAL "Linux"
    OR NOT macho_cpu MATCHES "^(x86_64|aarch64)$" OR NOT macho_cpu STREQUAL macho_host
    OR NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
	message(FATAL_ERROR "The mldr Rust trial supports native Linux x86_64 and aarch64 GNU hosts only")
endif()
find_program(MLDR_CARGO cargo NO_CMAKE_FIND_ROOT_PATH)
if (NOT MLDR_CARGO)
	message(FATAL_ERROR "The mldr Rust trial needs Cargo and Rust 1.93 or newer")
endif()
get_filename_component(macho_source "${BURDETTIE_MACHO_DIR}" REALPATH)
set(macho_ffi "${macho_source}/crates/burdettie-macho-ffi")
set(macho_core "${macho_source}/crates/burdettie-macho-core")
if (NOT BURDETTIE_MACHO_DIR OR NOT EXISTS "${macho_ffi}/include/burdettie_macho.h" OR NOT EXISTS "${macho_ffi}/Cargo.lock"
    OR NOT EXISTS "${macho_core}/Cargo.toml")
	message(FATAL_ERROR "Set BURDETTIE_MACHO_DIR to a pinned Burdettie OS checkout with the v1 ABI")
endif()
set(macho_target "${macho_cpu}-unknown-linux-gnu")
# Switching between worktrees must not reuse another checkout's archive.
string(SHA256 macho_key "${macho_source}")
set(macho_build "${CMAKE_CURRENT_BINARY_DIR}/macho-cargo/${macho_key}")
set(macho_archive "${macho_build}/${macho_target}/release/libburdettie_macho_ffi.a")
# Let Cargo check its own source, lockfile and toolchain dependencies. With
# Ninja, an unchanged archive leaves already linked executables untouched.
# Optimize the opt-in Linux loader for speed. Leave the upstream archive's
# size-oriented release profile alone for other consumers.
add_custom_target(mldr_macho_archive
	COMMAND "${MLDR_CARGO}" build --manifest-path "${macho_ffi}/Cargo.toml"
		--config profile.release.opt-level=3
		--target "${macho_target}" --target-dir "${macho_build}" --release --locked --offline
	BYPRODUCTS "${macho_archive}"
	WORKING_DIRECTORY "${macho_ffi}" VERBATIM)
add_library(mldr_macho STATIC IMPORTED)
set_target_properties(mldr_macho PROPERTIES IMPORTED_LOCATION "${macho_archive}"
	INTERFACE_INCLUDE_DIRECTORIES "${macho_ffi}/include")
add_dependencies(mldr_macho mldr_macho_archive)

function(mldr_enable_rust_macho target)
	target_compile_definitions(${target} PRIVATE MLDR_RUST_MACHO=1)
	target_link_libraries(${target} PRIVATE mldr_macho)
	target_link_options(${target} PRIVATE -Wl,--gc-sections -Wl,--exclude-libs,libburdettie_macho_ffi.a)
endfunction()
