# SPDX-License-Identifier: GPL-3.0-or-later
project(libtexturecodec)

include(sources.cmake)
add_darling_static_library(darling_texturecodec FAT SOURCES ${codec_sources})
# This unit precedes the global libc++ include added after libstdc++.
target_include_directories(darling_texturecodec BEFORE PRIVATE
	"$<$<COMPILE_LANGUAGE:CXX>:${CMAKE_SOURCE_DIR}/src/external/libcxx/include>")
target_compile_definitions(darling_texturecodec PRIVATE
	"$<$<COMPILE_LANGUAGE:CXX>:_LIBC_NO_FEATURE_VERIFICATION>")
target_include_directories(darling_texturecodec PRIVATE "${arm_dir}")
# Use the compiler's baseline ISA. ASTCENC_DECOMPRESS_ONLY disables
# the block metadata API required by ImageIO.
target_compile_options(darling_texturecodec PRIVATE
	$<$<COMPILE_LANGUAGE:CXX>:-std=c++14>
	$<$<COMPILE_LANGUAGE:CXX>:-fexceptions>
	$<$<COMPILE_LANGUAGE:CXX>:-ffp-contract=off>)
target_include_directories(darling_texturecodec PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_definitions(darling_texturecodec PUBLIC DTC_API=)
target_compile_options(darling_texturecodec PRIVATE -fvisibility=hidden)

if (DARLING_PPC)
	darling_ppc_static_library(darling_texturecodec
		SOURCES ${codec_sources}
		DEFINITIONS -DDTC_API= -D_LIBC_NO_FEATURE_VERIFICATION
		INCLUDE_DIRECTORIES "${CMAKE_CURRENT_SOURCE_DIR}/include" "${arm_dir}"
		COMPILE_OPTIONS -fvisibility=hidden -ffp-contract=off)
endif ()
