project(diskutil)

install(FILES diskutil DESTINATION libexec/darling/usr/sbin
	PERMISSIONS
		OWNER_READ OWNER_WRITE OWNER_EXECUTE
		GROUP_READ GROUP_EXECUTE
		WORLD_READ WORLD_EXECUTE
	COMPONENT cli
)
darling_declare_guest_metadata(PATH usr/sbin/diskutil TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli)
