set(SUBFRAMEWORK_VERSION "A")
add_framework(CarbonCore
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES 
		${CarbonCore_SRCS}
	RESOURCES
		Info.plist Info.plist
	
	DEPENDENCIES
		CoreFoundation
		Foundation
		system
		cxx
		icucore
		iconv
)
