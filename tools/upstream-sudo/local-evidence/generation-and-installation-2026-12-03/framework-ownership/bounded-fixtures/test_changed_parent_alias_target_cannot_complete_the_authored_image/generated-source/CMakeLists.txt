cmake_minimum_required(VERSION 3.14)
project(guest_metadata_fixture NONE)
set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)
include([[/workspace/scratch/8c7f57c41726/darling/cmake/darling_guest_metadata.cmake]])
enable_language(C)
set(CMAKE_MODULE_PATH [[/workspace/scratch/8c7f57c41726/darling/cmake]])
include([[/workspace/scratch/8c7f57c41726/darling/cmake/darling_framework.cmake]])
file(WRITE "${CMAKE_BINARY_DIR}/fixture.c" "int fixture(void) { return 1; }\n")
function(add_darling_library target)
add_library(${target} SHARED "${CMAKE_BINARY_DIR}/fixture.c")
endfunction()
function(add_circular target)
add_darling_library(${target})
endfunction()
function(add_darling_object_library target)
add_library(${target} OBJECT "${CMAKE_BINARY_DIR}/fixture.c")
endfunction()
function(make_fat)
endfunction()
function(add_swift_dylib_map)
endfunction()
function(darling_lipo target)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/${target}" "stand-in universal artifact\n")
add_library(${target} SHARED IMPORTED)
set_target_properties(${target} PROPERTIES IMPORTED_LOCATION "${CMAKE_CURRENT_BINARY_DIR}/${target}")
endfunction()
set(DARLING_ARCHS x86_64)
include([[/workspace/scratch/8c7f57c41726/darling/cmake/darling_framework_ownership.cmake]])
function(target_link_libraries)
endfunction()
install(DIRECTORY DESTINATION [[libexec/darling/System]] COMPONENT [[core]])
darling_declare_guest_metadata(PATH [[System]] TYPE [[directory]] UID [[0]] GID [[0]] MODE [[0755]] COMPONENT [[core]])
install(DIRECTORY DESTINATION [[libexec/darling/System/Library]] COMPONENT [[core]])
darling_declare_guest_metadata(PATH [[System/Library]] TYPE [[directory]] UID [[0]] GID [[0]] MODE [[0755]] COMPONENT [[core]])
set(COMPONENT_core TRUE)
add_subdirectory([[/workspace/scratch/8c7f57c41726/darling/src/frameworks]] frameworks)
function(ownership_coreservices)
set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli_gui_common)
set(FRAMEWORK_VERSION "A")
darling_install_framework_children(ROOT System/Library/Frameworks PARENT CoreServices
    VERSION ${FRAMEWORK_VERSION} COMPONENT cli_gui_common CURRENT_VERSION)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/AE")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/AE/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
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
]])
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/AE" children/AE)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/CarbonCore")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/CarbonCore/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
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
]])
configure_file([[/workspace/scratch/8c7f57c41726/darling/src/frameworks/CoreServices/src/CarbonCore/Info.plist]] "${CMAKE_CURRENT_SOURCE_DIR}/children/CarbonCore/Info.plist" COPYONLY)
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/CarbonCore" children/CarbonCore)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/DictionaryServices")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/DictionaryServices/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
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
]])
configure_file([[/workspace/scratch/8c7f57c41726/darling/src/frameworks/CoreServices/src/DictionaryServices/Info.plist]] "${CMAKE_CURRENT_SOURCE_DIR}/children/DictionaryServices/Info.plist" COPYONLY)
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/DictionaryServices" children/DictionaryServices)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/FSEvents")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/FSEvents/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
add_framework(FSEvents
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common
	SOURCES
		FSEvents.m
		FSEventsImpl.m
	DEPENDENCIES
		CoreFoundation
		Foundation
		system
)
]])
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/FSEvents" children/FSEvents)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/LaunchServices")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/LaunchServices/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
add_framework(LaunchServices
	FAT
	CURRENT_VERSION
	VERSION ${SUBFRAMEWORK_VERSION}
	PARENT "CoreServices"
	PARENT_MANAGED
	PARENT_COMPONENT cli_gui_common

	SOURCES
		IconsCore.c
		LaunchServices.c
		LaunchServices.cpp
		LSApplicationProxy.m
		LSBundleProxy.m
		LSApplicationWorkspace.m
		LSRunning.m
		constants.c
		LSHostOpen.c
		LSHostOpenURL.c
		LSHostOpenBus.c
		LSInfo.m
		LSOpen.m
		UTType.m

	DEPENDENCIES
		CoreFoundation
		Foundation
		cxx
		icucore
		system
		bsm.0
		CarbonCore
		AE
		FMDB
		darling_dbus_loader
)
]])
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/LaunchServices" children/LaunchServices)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/Metadata")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/Metadata/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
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
]])
configure_file([[/workspace/scratch/8c7f57c41726/darling/src/frameworks/CoreServices/src/Metadata/Info.plist]] "${CMAKE_CURRENT_SOURCE_DIR}/children/Metadata/Info.plist" COPYONLY)
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/Metadata" children/Metadata)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/OSServices")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/OSServices/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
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
]])
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/OSServices" children/OSServices)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/SearchKit")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/SearchKit/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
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
]])
configure_file([[/workspace/scratch/8c7f57c41726/darling/src/frameworks/CoreServices/src/SearchKit/Info.plist]] "${CMAKE_CURRENT_SOURCE_DIR}/children/SearchKit/Info.plist" COPYONLY)
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/SearchKit" children/SearchKit)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/SharedFileList")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/SharedFileList/CMakeLists.txt" [[set(SUBFRAMEWORK_VERSION "A")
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
]])
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/SharedFileList" children/SharedFileList)
configure_file([[/workspace/scratch/8c7f57c41726/darling/src/frameworks/CoreServices/Info.plist]] "${CMAKE_CURRENT_SOURCE_DIR}/Info.plist" COPYONLY)
add_framework(CoreServices
	FAT
	CURRENT_VERSION
	VERSION ${FRAMEWORK_VERSION}

	SOURCES
		constants.m

	DEPENDENCIES
		FSEvents
		LaunchServices
		CarbonCore
		AE
		DictionaryServices
		Metadata
		SearchKit
		SharedFileList
		OSServices
		system
		CoreFoundation
		${EXTRA_LIBS}

	RESOURCES
		Info.plist Info.plist
)
configure_file([[/workspace/scratch/8c7f57c41726/darling/src/frameworks/CoreServices/SystemVersion.plist.in]] "${CMAKE_CURRENT_SOURCE_DIR}/SystemVersion.plist.in" COPYONLY)
configure_file([[/workspace/scratch/8c7f57c41726/darling/src/frameworks/CoreServices/SystemVersionCompat.plist.in]] "${CMAKE_CURRENT_SOURCE_DIR}/SystemVersionCompat.plist.in" COPYONLY)
set_property(GLOBAL PROPERTY DARLING_OS_PRODUCT_VERSION 11.0)
set_property(GLOBAL PROPERTY DARLING_OS_BUILD_VERSION 20A2411)
get_property(DARLING_OS_PRODUCT_VERSION GLOBAL PROPERTY DARLING_OS_PRODUCT_VERSION)
get_property(DARLING_OS_BUILD_VERSION GLOBAL PROPERTY DARLING_OS_BUILD_VERSION)
if (NOT DARLING_OS_PRODUCT_VERSION OR NOT DARLING_OS_BUILD_VERSION)
	message(FATAL_ERROR "libsystem_kernel did not publish the emulated macOS version")
endif ()
configure_file(SystemVersion.plist.in SystemVersion.plist @ONLY)
configure_file(SystemVersionCompat.plist.in SystemVersionCompat.plist @ONLY)

install(DIRECTORY DESTINATION "libexec/darling/System/Library/CoreServices"
    DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
        GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE COMPONENT cli_gui_common)
darling_declare_guest_metadata(PATH "System/Library/CoreServices" TYPE directory
    UID 0 GID 0 MODE 0755 COMPONENT cli_gui_common)
foreach(plist SystemVersion.plist SystemVersionCompat.plist)
    install(FILES "${CMAKE_CURRENT_BINARY_DIR}/${plist}" DESTINATION "libexec/darling/System/Library/CoreServices"
        PERMISSIONS OWNER_READ OWNER_WRITE GROUP_READ WORLD_READ COMPONENT cli_gui_common)
    darling_declare_guest_metadata(PATH "System/Library/CoreServices/${plist}" TYPE file
        UID 0 GID 0 MODE 0644 COMPONENT cli_gui_common)
endforeach()

endfunction()
ownership_coreservices()
include([[/workspace/scratch/8c7f57c41726/darling/cmake/darling_complete_image.cmake]])
darling_install_guest_metadata_declarations()
darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755
COMPONENT core COMPONENT cli_gui_common)
darling_install_guest_metadata_payloads()
