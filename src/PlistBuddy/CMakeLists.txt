project(PlistBuddy)

add_darling_executable(PlistBuddy
	PlistBuddy.c
)

target_link_libraries(PlistBuddy CoreFoundation)

install(TARGETS PlistBuddy DESTINATION libexec/darling/usr/libexec COMPONENT cli)
darling_declare_guest_metadata(PATH usr/libexec/PlistBuddy TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli)

install(FILES PlistBuddy.8 DESTINATION libexec/darling/usr/share/man/man8 COMPONENT cli)
darling_declare_guest_metadata(PATH usr/share/man/man8/PlistBuddy.8 TYPE file
	UID 0 GID 0 MODE 0644 COMPONENT cli)
