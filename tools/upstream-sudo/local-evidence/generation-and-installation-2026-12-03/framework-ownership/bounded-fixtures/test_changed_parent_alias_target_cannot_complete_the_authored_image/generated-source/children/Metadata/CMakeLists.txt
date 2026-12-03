set(SUBFRAMEWORK_VERSION "A")
add_framework(Metadata
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES
		MDQuery.c
		MDItem.c
	RESOURCES
		Info.plist Info.plist

	DEPENDENCIES
		CoreFoundation
		system
)
