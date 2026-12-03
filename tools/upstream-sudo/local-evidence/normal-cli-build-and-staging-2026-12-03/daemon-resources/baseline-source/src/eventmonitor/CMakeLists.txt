project(eventmonitor)

add_definitions(-nostdinc)
add_compile_options(-fblocks)

add_darling_executable(eventmonitor eventmonitor.c)
target_link_libraries(eventmonitor CoreFoundation CoreServices)

install(TARGETS eventmonitor DESTINATION libexec/darling/usr/libexec COMPONENT cli_gui_common)
darling_declare_guest_metadata(PATH usr/libexec/eventmonitor TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli_gui_common)
install(FILES org.darlinghq.eventmonitor.plist DESTINATION libexec/darling/System/Library/LaunchDaemons COMPONENT cli_gui_common)
darling_declare_guest_metadata(PATH System/Library/LaunchDaemons/org.darlinghq.eventmonitor.plist TYPE file
	UID 0 GID 0 MODE 0644 COMPONENT cli_gui_common)
