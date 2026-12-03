set(SUBFRAMEWORK_VERSION "A")
add_framework(DictionaryServices
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES
		Dictionaries.c
		DictionaryServices.c
	RESOURCES
		Info.plist Info.plist

	DEPENDENCIES
		CoreFoundation
		system
)
