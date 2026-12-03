set(SUBFRAMEWORK_VERSION "A")
add_framework(SearchKit
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES
		SKAnalysis.c
		SKIndex.c
		SKSummary.c
	RESOURCES
		Info.plist Info.plist

	DEPENDENCIES
		CoreFoundation
		system
)
