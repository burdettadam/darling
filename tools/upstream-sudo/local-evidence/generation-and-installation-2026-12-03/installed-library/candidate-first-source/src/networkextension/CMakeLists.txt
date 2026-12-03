project(system_networkextension)

cmake_minimum_required(VERSION 3.13)

include_directories(${CMAKE_CURRENT_SOURCE_DIR}/include)

set(DYLIB_INSTALL_NAME "/usr/lib/system/libsystem_networkextension.dylib")
add_darling_library(system_networkextension
    SHARED
        ne_session.c
        NEHelperClient.c
)
target_link_libraries(system_networkextension
    PRIVATE
        system_c
        system_dyld
)
make_fat(system_networkextension)

darling_install_guest_dylib(TARGET system_networkextension NAME libsystem_networkextension.dylib
	DESTINATION usr/lib/system COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
