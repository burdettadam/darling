project(libDiagnosticMessagesClient)

set(DYLIB_INSTALL_NAME "/usr/lib/libDiagnosticMessagesClient.dylib")
add_darling_library(DiagnosticMessagesClient SHARED
	src/functions.c
)
target_link_libraries(DiagnosticMessagesClient system)
make_fat(DiagnosticMessagesClient)

darling_install_guest_dylib(TARGET DiagnosticMessagesClient NAME libDiagnosticMessagesClient.dylib
	DESTINATION usr/lib COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
