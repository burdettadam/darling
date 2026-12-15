foreach(guest_directory IN ITEMS
	usr/share/man usr/share/man/man1 usr/share/man/man3
	usr/share/man/man5 usr/share/man/man7 usr/share/man/man8
	Library/LaunchDaemons Library/LaunchAgents)
	install(DIRECTORY DESTINATION "libexec/darling/${guest_directory}"
		DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
		COMPONENT core)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 0755 COMPONENT core)
endforeach()
