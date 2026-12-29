project(libquarantine)

cmake_minimum_required(VERSION 3.13)

set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -nostdinc -D__DARWIN_UNIX03 -fPIC -w -ggdb")
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -nostdlib")

include_directories(${CMAKE_SOURCE_DIR}/src/external/darlingserver/include) # for the disclaim spawn policy

set(DYLIB_INSTALL_NAME "/usr/lib/system/libquarantine.dylib")
add_darling_library(system_quarantine SHARED
	quarantine.c
)
set_target_properties(system_quarantine PROPERTIES OUTPUT_NAME "quarantine")
target_link_libraries(system_quarantine PRIVATE system_kernel system_c system_dyld system_malloc platform)
make_fat(system_quarantine)

darling_install_guest_dylib(TARGET system_quarantine NAME libquarantine.dylib
	DESTINATION usr/lib/system COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")

