project(compression)

set(DYLIB_INSTALL_NAME "/usr/lib/libcompression.dylib")
set(DYLIB_COMPAT_VERSION "1.0.0")
set(DYLIB_CURRENT_VERSION "1.0.0")

# LZFSE comes from the reference implementation and Brotli from Google's brotli library, both built into the
# library as on macOS. Brotli includes its own headers relative to its c directory ("common/constants.h"), as its
# own build sets up.
set(LZFSE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../external/lzfse/src)
set(LZ4_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../external/lz4/lib)
set(BROTLI_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../external/brotli/c)
file(GLOB BROTLI_SOURCES ${BROTLI_DIR}/common/*.c ${BROTLI_DIR}/dec/*.c ${BROTLI_DIR}/enc/*.c)

add_darling_library(compression
	src/compression.c
	src/bv4.c
	${LZ4_DIR}/lz4.c
	${LZFSE_DIR}/lzfse_decode.c
	${LZFSE_DIR}/lzfse_decode_base.c
	${LZFSE_DIR}/lzfse_encode.c
	${LZFSE_DIR}/lzfse_encode_base.c
	${LZFSE_DIR}/lzfse_fse.c
	${LZFSE_DIR}/lzvn_decode_base.c
	${LZFSE_DIR}/lzvn_encode_base.c
	${BROTLI_SOURCES}
)
target_include_directories(compression PRIVATE ${LZ4_DIR} ${LZFSE_DIR} ${BROTLI_DIR} ${BROTLI_DIR}/include ${CMAKE_CURRENT_SOURCE_DIR}/../external/liblzma/src/liblzma/api)
set_source_files_properties(
	${LZFSE_DIR}/lzfse_decode.c
	${LZFSE_DIR}/lzfse_decode_base.c
	${LZFSE_DIR}/lzfse_encode.c
	${LZFSE_DIR}/lzfse_encode_base.c
	${LZFSE_DIR}/lzfse_fse.c
	${LZFSE_DIR}/lzvn_decode_base.c
	${LZFSE_DIR}/lzvn_encode_base.c
	PROPERTIES COMPILE_FLAGS "-Wno-unknown-pragmas -Wno-unused-variable"
)
# LZ4 is an internal backend, not part of the libcompression ABI.
set_source_files_properties(${LZ4_DIR}/lz4.c PROPERTIES COMPILE_FLAGS "-fvisibility=hidden -DLZ4LIB_VISIBILITY=")
make_fat(compression)
target_link_libraries(compression system z lzma)

darling_install_guest_dylib(TARGET compression NAME libcompression.dylib
	DESTINATION usr/lib COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
install(FILES ${LZ4_DIR}/LICENSE DESTINATION share/doc/darling RENAME LICENSE.lz4 COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
