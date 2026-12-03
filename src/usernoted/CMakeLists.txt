project(usernoted)

include_directories(
	${CMAKE_CURRENT_SOURCE_DIR}
	${CMAKE_SOURCE_DIR}/src/native/include
)

# The host's libdbus-1, used through the dbus wrapper library
find_package(PkgConfig REQUIRED)
pkg_check_modules(PC_DBUS REQUIRED dbus-1)
include_directories(${PC_DBUS_INCLUDE_DIRS})

add_darling_executable(usernoted usernoted.m usernoted_dbus.c)
target_link_libraries(usernoted Foundation dbus darling_dbus_loader)

install(TARGETS usernoted DESTINATION libexec/darling/usr/libexec
	PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
	COMPONENT cli_gui_common)
darling_declare_guest_metadata(PATH usr/libexec/usernoted TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli_gui_common)
install(FILES com.apple.usernoted.plist DESTINATION libexec/darling/System/Library/LaunchDaemons
	PERMISSIONS OWNER_READ OWNER_WRITE GROUP_READ WORLD_READ COMPONENT cli_gui_common)
darling_declare_guest_metadata(PATH System/Library/LaunchDaemons/com.apple.usernoted.plist TYPE file
	UID 0 GID 0 MODE 0644 COMPONENT cli_gui_common)
