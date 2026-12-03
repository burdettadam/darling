project(system_featureflags)

cmake_minimum_required(VERSION 3.13)

set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -nostdinc -fPIC")

set(DYLIB_INSTALL_NAME "/usr/lib/system/libsystem_featureflags.dylib")
set(DYLIB_CURRENT_VERSION "108.0.0")
add_darling_library(system_featureflags SHARED feature.c)
make_fat(system_featureflags)

darling_install_guest_dylib(TARGET system_featureflags NAME libsystem_featureflags.dylib
	DESTINATION usr/lib/system COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
