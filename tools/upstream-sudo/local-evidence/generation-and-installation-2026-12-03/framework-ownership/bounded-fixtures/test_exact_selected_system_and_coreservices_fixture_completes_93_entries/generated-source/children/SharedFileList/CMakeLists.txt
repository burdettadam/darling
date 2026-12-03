set(SUBFRAMEWORK_VERSION "A")
add_framework(SharedFileList
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES
		constants.c
		sharedfilelist.c

	DEPENDENCIES
		CoreFoundation
		system
)
