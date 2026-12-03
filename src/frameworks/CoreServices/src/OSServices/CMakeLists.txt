set(SUBFRAMEWORK_VERSION "A")

generate_sdk_subframework(OSServices
	BASE_PATH ${coreservices_sdk_path}
	VERSION ${SUBFRAMEWORK_VERSION}
	HEADER "../../include/OSServices"
)

add_framework(OSServices
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES
		Power.c

	DEPENDENCIES
		CoreFoundation
		system
)
