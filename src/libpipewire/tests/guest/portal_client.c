/* Exercise the production portal clients through Darling's wrapped libdbus.
 * The host launcher supplies a private session bus and a synthetic portal. */
#include "camera_portal.h"
#include "screencast_portal.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "FAIL: %s\n", #expr); return 1; } } while (0)

static int valid_remote(int fd)
{
	int flags = fcntl(fd, F_GETFD);
	return flags >= 0 && (flags & FD_CLOEXEC);
}

int main(int argc, char** argv)
{
	CHECK(argc == 3);
	CHECK(setenv("DBUS_SESSION_BUS_ADDRESS", argv[2], 1) == 0);
	const struct darling_dbus* dbus = darling_dbus_get(0);
	CHECK(dbus);
	if (!strcmp(argv[1], "camera"))
	{
		struct darling_camera_portal_api api = { dbus, getenv, 5000 };
		int fd = -1;
		CHECK(darling_camera_portal_is_present(&api) == DARLING_CAMERA_PORTAL_OK);
		CHECK(darling_camera_portal_request_access(&api) == DARLING_CAMERA_PORTAL_OK);
		CHECK(darling_camera_portal_open_remote(&api, &fd) == DARLING_CAMERA_PORTAL_OK);
		CHECK(valid_remote(fd));
		CHECK(close(fd) == 0);
	}
	else
	{
		CHECK(!strcmp(argv[1], "screencast"));
		struct darling_screencast_portal_api api = { dbus, getenv, 5000 };
		struct darling_screencast_session* session = NULL;
		uint32_t sources, cursors, version, count = 0;
		CHECK(darling_screencast_portal_properties(&api, &sources, &cursors, &version) == DARLING_SCREENCAST_OK);
		CHECK(sources == 7 && cursors == 7 && version == 6);
		CHECK(darling_screencast_session_create(&api, NULL, &session) == DARLING_SCREENCAST_OK);
		CHECK(valid_remote(darling_screencast_session_fd(session)));
		const struct darling_screencast_stream* streams = darling_screencast_session_streams(session, &count);
		CHECK(count == 1 && streams && streams[0].node_id == 42);
		darling_screencast_session_destroy(session);
	}
	printf("PASS: guest %s\n", argv[1]);
	return 0;
}
