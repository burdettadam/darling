project(launchd-support)

cmake_minimum_required(VERSION 3.13)

if(COMMAND cmake_policy)
	cmake_policy(SET CMP0003 NEW)
endif(COMMAND cmake_policy)

add_definitions(
	-w -nostdinc
)

include_directories(${CMAKE_CURRENT_SOURCE_DIR})
include_directories(${CMAKE_CURRENT_SOURCE_DIR}/../liblaunch/)
include_directories(${CMAKE_CURRENT_BINARY_DIR})

set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -fPIC -fblocks -include \"${CMAKE_SOURCE_DIR}/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk/usr/include/sys/fileport.h\"")

add_definitions(-DPRIVATE)

include(darling_exe)
add_darling_executable(launchctl launchctl.c)
target_link_libraries(launchctl xpc CoreFoundation edit)

add_darling_executable(launchproxy launchproxy.c)
target_link_libraries(launchproxy xpc)

install(TARGETS launchctl DESTINATION libexec/darling/bin)
install(TARGETS launchproxy DESTINATION libexec/darling/usr/libexec)
darling_declare_guest_metadata(PATH bin/launchctl TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)
darling_declare_guest_metadata(PATH usr/libexec/launchproxy TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)

