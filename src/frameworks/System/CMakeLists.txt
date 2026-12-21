project(System)

include(InstallSymlink)
include(darling_guest_metadata)

set(guest_system_framework "System/Library/Frameworks/System.framework")
foreach(directory "${guest_system_framework}" "${guest_system_framework}/Versions"
    "${guest_system_framework}/Versions/B" "${guest_system_framework}/Versions/B/Resources")
    install(DIRECTORY DESTINATION "libexec/darling/${directory}"
        DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
            GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE COMPONENT core)
    darling_declare_guest_metadata(PATH "${directory}" TYPE directory
        UID 0 GID 0 MODE 0755 COMPONENT core)
endforeach()

install(FILES Info.plist
    DESTINATION libexec/darling/System/Library/Frameworks/System.framework/Versions/B/Resources
    PERMISSIONS OWNER_READ OWNER_WRITE GROUP_READ WORLD_READ COMPONENT core
)
darling_declare_guest_metadata(PATH "${guest_system_framework}/Versions/B/Resources/Info.plist"
    TYPE file UID 0 GID 0 MODE 0644 COMPONENT core)

InstallSymlink(../../../../../../usr/lib/libSystem.B.dylib "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/System.framework/Versions/B/System" COMPONENT core)
darling_declare_guest_metadata(PATH "${guest_system_framework}/Versions/B/System" TYPE symlink
    UID 0 GID 0 MODE 0777 COMPONENT core TARGET "../../../../../../usr/lib/libSystem.B.dylib")
InstallSymlink(B "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/System.framework/Versions/Current" COMPONENT core)
darling_declare_guest_metadata(PATH "${guest_system_framework}/Versions/Current" TYPE symlink
    UID 0 GID 0 MODE 0777 COMPONENT core TARGET B)
InstallSymlink(Versions/Current/System "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/System.framework/System" COMPONENT core)
darling_declare_guest_metadata(PATH "${guest_system_framework}/System" TYPE symlink
    UID 0 GID 0 MODE 0777 COMPONENT core TARGET "Versions/Current/System")
InstallSymlink(Versions/Current/Resources "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/System.framework/Resources" COMPONENT core)
darling_declare_guest_metadata(PATH "${guest_system_framework}/Resources" TYPE symlink
    UID 0 GID 0 MODE 0777 COMPONENT core TARGET "Versions/Current/Resources")
