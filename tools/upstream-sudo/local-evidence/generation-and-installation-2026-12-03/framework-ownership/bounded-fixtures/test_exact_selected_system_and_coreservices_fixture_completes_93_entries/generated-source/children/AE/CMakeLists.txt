set(SUBFRAMEWORK_VERSION "A")
add_framework(AE
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES
		empty.c
		AEBuild.c
		AEDescriptors.c
		AEEvents.c
		AEStream.c

	DEPENDENCIES
		CoreFoundation
		CarbonCore
		system
)
