project(darling-hostcerts)
include(darling_install_guest)

add_definitions(-nostdinc)

add_darling_executable(darling-hostcerts-import darling-hostcerts-import.c)
target_link_libraries(darling-hostcerts-import system CoreFoundation Security)

install(TARGETS darling-hostcerts-import DESTINATION libexec/darling/usr/libexec)
darling_declare_guest_metadata(PATH usr/libexec/darling-hostcerts-import TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
darling_install_guest_files(ARCHIVE host-certificate-resources FILES org.darlinghq.hostcerts.plist
	DESTINATION System/Library/LaunchDaemons GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0644
	COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")

# Pristine copies of the anchor files generated from the shipped certificates (see
# darling-openssl_certificates), for restoring them when the host bundle is gone.
# They get a directory of their own so that older installed files cannot mix in.
add_dependencies(darling-hostcerts-import build-security-certificates)
darling_install_guest_files(ARCHIVE host-certificate-resources FILES
	"${CMAKE_BINARY_DIR}/certs/Certificates.bundle/Contents/Resources/certsIndex.data"
	"${CMAKE_BINARY_DIR}/certs/Certificates.bundle/Contents/Resources/certsTable.data"
	DESTINATION usr/libexec/darling-hostcerts
	GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0644 COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}"
)
darling_install_guest_directory(ARCHIVE host-certificate-resources PATH usr/libexec/darling-hostcerts
	GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0755 COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")

# The same for /etc/ssl/cert.pem: libressl-3.3.6 installs it into the guest's
# /private/etc/ssl, where the file written by the tool masks it, so the tool needs its own copy.
darling_install_guest_files(ARCHIVE host-certificate-resources FILES
	"${CMAKE_SOURCE_DIR}/src/external/libressl-3.3.6/cert.pem"
	DESTINATION usr/libexec/darling-hostcerts
	GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0644 COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}"
)
darling_install_guest_archive(ARCHIVE host-certificate-resources DEPENDS build-security-certificates)
