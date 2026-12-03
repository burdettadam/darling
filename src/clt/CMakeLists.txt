project(clt)

set(CLT_ROOT libexec/darling/Library/Developer/DarlingCLT)

# Core installs and declares the shared DarlingCLT directories.

add_definitions(-DDEBUG)

add_darling_executable(xcrun_clt xcrun.c)
set_target_properties(xcrun_clt PROPERTIES OUTPUT_NAME xcrun)
install(TARGETS xcrun_clt DESTINATION ${CLT_ROOT}/usr/bin
	PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
	COMPONENT cli)
darling_declare_guest_metadata(PATH Library/Developer/DarlingCLT/usr/bin/xcrun TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli)
