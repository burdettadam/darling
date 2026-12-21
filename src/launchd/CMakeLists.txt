project(launchd-top)

include_directories(
	${CMAKE_CURRENT_SOURCE_DIR}/src
)

add_subdirectory(liblaunch)
add_subdirectory(src)
add_subdirectory(support)

install(FILES man/launchctl.1 DESTINATION libexec/darling/usr/share/man/man1 COMPONENT core)
darling_declare_guest_metadata(PATH usr/share/man/man1/launchctl.1 TYPE file
	UID 0 GID 0 MODE 0644 COMPONENT core)
install(FILES man/launchd.8 DESTINATION libexec/darling/usr/share/man/man8 COMPONENT core)
darling_declare_guest_metadata(PATH usr/share/man/man8/launchd.8 TYPE file
	UID 0 GID 0 MODE 0644 COMPONENT core)

# Core owns these shared physical directories, including the manual-page
# ancestors used by optional tools. Other components declare only their files.
foreach(guest_directory IN ITEMS
	usr/share/doc usr/share/man usr/share/man/man1 usr/share/man/man3
	usr/share/man/man5 usr/share/man/man6 usr/share/man/man7 usr/share/man/man8
	Library/LaunchDaemons Library/LaunchAgents)
	install(DIRECTORY DESTINATION "libexec/darling/${guest_directory}"
		DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
		COMPONENT core)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 0755 COMPONENT core)
endforeach()
