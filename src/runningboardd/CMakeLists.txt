project(runningboardd)

add_darling_executable(runningboardd runningboardd.c handshake.c acquire.c archive.m)
target_link_libraries(runningboardd Foundation)

install(TARGETS runningboardd DESTINATION libexec/darling/usr/libexec
	PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
	COMPONENT cli_gui_common)
darling_declare_guest_metadata(PATH usr/libexec/runningboardd TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli_gui_common)
install(FILES com.apple.runningboard.plist DESTINATION libexec/darling/System/Library/LaunchDaemons
	PERMISSIONS OWNER_READ OWNER_WRITE GROUP_READ WORLD_READ COMPONENT cli_gui_common)
darling_declare_guest_metadata(PATH System/Library/LaunchDaemons/com.apple.runningboard.plist TYPE file
	UID 0 GID 0 MODE 0644 COMPONENT cli_gui_common)
