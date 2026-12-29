project(libgcc)

cmake_minimum_required(VERSION 3.13)

if(COMMAND cmake_policy)
	cmake_policy(SET CMP0003 NEW)
endif(COMMAND cmake_policy)

set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -nostdinc")
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -nostdlib -Wl,-sub_library,libcompiler_rt")

set(libgcc_sources
	dummy.c
)

set(DYLIB_COMPAT_VERSION "1.0.0")
set(DYLIB_CURRENT_VERSION "1.0.0")
set(DYLIB_INSTALL_NAME "/usr/lib/libgcc_s.1.dylib")
add_darling_library(gcc_s SHARED ${libgcc_sources})
make_fat(gcc_s)
target_link_libraries(gcc_s PRIVATE compiler_rt)
# Like the system's libgcc_s.1.dylib, re-export libunwind: images linked for old systems import _Unwind_* from libgcc_s.
reexport(gcc_s unwind ${CMAKE_BINARY_DIR}/src/external/libunwind/libunwind.dylib)
set_target_properties(gcc_s PROPERTIES OUTPUT_NAME "gcc_s.1")

InstallSymlink("libgcc_s.1.dylib" "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/lib/libgcc_s.dylib"
	COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
darling_declare_guest_metadata(PATH usr/lib/libgcc_s.dylib TYPE symlink UID 0 GID 0 MODE 0777
	COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}" TARGET "libgcc_s.1.dylib")

darling_install_guest_dylib(TARGET gcc_s NAME libgcc_s.1.dylib
	DESTINATION usr/lib COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")


# its ppc slice is merged from src/external/libstdcxx (darling_ppc_merge()); here the link ends with it too
if (DARLING_PPC)
	darling_ppc_merge_after_link(gcc_s gcc_s_1)
endif ()
