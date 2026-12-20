project(shellspawn)

add_definitions(-nostdinc)

# dserver_system_config_t, used by libsystem_kernel's __darling_wait_system_config
include_directories(${CMAKE_SOURCE_DIR}/src/external/darlingserver/include)

add_darling_executable(shellspawn shellspawn.c shellspawn-config.c duct_signals.c)
option(DARLING_TEST_SHELLSPAWN_ENTRY "Observe direct exec credential history in the ordinary VM" OFF)
if(DARLING_TEST_SHELLSPAWN_ENTRY)
    target_compile_definitions(shellspawn PRIVATE DARLING_TEST_SHELLSPAWN_ENTRY=1)
endif()

install(TARGETS shellspawn DESTINATION libexec/darling/usr/libexec)
install(FILES org.darlinghq.shellspawn.plist DESTINATION libexec/darling/System/Library/LaunchDaemons)
darling_declare_guest_metadata(PATH usr/libexec/shellspawn TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)
darling_declare_guest_metadata(PATH System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist TYPE file
	UID 0 GID 0 MODE 0644 COMPONENT core)

