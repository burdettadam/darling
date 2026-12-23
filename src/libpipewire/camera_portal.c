/*
 * This file is part of Darling.
 *
 * Copyright (C) 2026 Darling developers
 *
 * Darling is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 */

/*
 * A small client of the documented org.freedesktop.portal.Camera interface.
 * It uses Darling's injected libdbus function table so the same code runs
 * against the wrapped host library inside the prefix and against the host's
 * library in tests.
 */

#ifndef _GNU_SOURCE
#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#endif

#include "camera_portal.h"

#include "portal_common.h"

#include <stdlib.h>
#include <string.h>

#define CAMERA_INTERFACE "org.freedesktop.portal.Camera"

static struct darling_portal_api camera_api(const struct darling_camera_portal_api* api)
{
	if (!api)
		return (struct darling_portal_api) { 0 };
	return (struct darling_portal_api) { api->dbus, api->getenv, api->timeout_ms };
}

static int bool_reply(const struct darling_camera_portal_api* api, DBusMessage* reply)
{
	const struct darling_dbus* dbus = api->dbus;
	DBusMessageIter args, variant;
	dbus_bool_t value = 0;

	if (!dbus->message_iter_init(reply, &args))
		return -1;
	if (dbus->message_iter_get_arg_type(&args) == DBUS_TYPE_VARIANT)
	{
		dbus->message_iter_recurse(&args, &variant);
		if (dbus->message_iter_get_arg_type(&variant) != DBUS_TYPE_BOOLEAN)
			return -1;
		dbus->message_iter_get_basic(&variant, &value);
		return value != 0;
	}
	return -1;
}

int darling_camera_portal_is_present(const struct darling_camera_portal_api* api)
{
	const struct darling_dbus* dbus;
	DBusConnection* connection;
	DBusMessage* call;
	DBusMessage* reply;
	DBusError error;
	const char* interface = CAMERA_INTERFACE;
	const char* property = "IsCameraPresent";
	int present, result;

	const struct darling_portal_api common = camera_api(api);
	if (!darling_portal_api_complete(&common))
		return DARLING_CAMERA_PORTAL_NOT_AVAILABLE;
	dbus = api->dbus;
	connection = darling_portal_open_session_bus(&common);
	if (!connection)
		return DARLING_CAMERA_PORTAL_NOT_AVAILABLE;

	call = dbus->message_new_method_call(DARLING_PORTAL_NAME, DARLING_PORTAL_PATH,
		DARLING_PROPERTIES_INTERFACE, "Get");
	if (!call)
	{
		dbus->connection_close(connection);
		dbus->connection_unref(connection);
		return DARLING_CAMERA_PORTAL_FAILED;
	}

	DBusMessageIter args;
	dbus->message_iter_init_append(call, &args);
	if (!dbus->message_iter_append_basic(&args, DBUS_TYPE_STRING, &interface)
		|| !dbus->message_iter_append_basic(&args, DBUS_TYPE_STRING, &property))
	{
		dbus->message_unref(call);
		dbus->connection_close(connection);
		dbus->connection_unref(connection);
		return DARLING_CAMERA_PORTAL_FAILED;
	}

	dbus->error_init(&error);
	reply = dbus->connection_send_with_reply_and_block(connection, call,
		darling_portal_timeout_ms(&common), &error);
	dbus->message_unref(call);

	if (reply)
	{
		present = bool_reply(api, reply);
		dbus->message_unref(reply);
		result = present < 0 ? DARLING_CAMERA_PORTAL_FAILED
			: (present ? DARLING_CAMERA_PORTAL_OK : DARLING_CAMERA_PORTAL_NOT_AVAILABLE);
	}
	else
		result = darling_portal_unavailable(error.name)
			? DARLING_CAMERA_PORTAL_NOT_AVAILABLE : DARLING_CAMERA_PORTAL_FAILED;

	dbus->error_free(&error);
	dbus->connection_close(connection);
	dbus->connection_unref(connection);
	return result;
}

static char* request_access(const struct darling_portal_api* api,
		DBusConnection* connection, DBusError* error)
{
	const struct darling_dbus* dbus = api->dbus;
	char token[64];
	DBusMessage* call;
	DBusMessage* reply;
	DBusMessageIter args;
	const char* handle = NULL;
	char* copy;

	darling_portal_make_token(api, connection, "camera", token, sizeof(token));

	darling_portal_add_request_match(api, connection, error);
	if (error->name)
		return NULL;

	call = dbus->message_new_method_call(DARLING_PORTAL_NAME, DARLING_PORTAL_PATH,
		CAMERA_INTERFACE, "AccessCamera");
	if (!call)
		return NULL;

	dbus->message_iter_init_append(call, &args);
	if (!darling_portal_append_handle_token(api, &args, token))
	{
		dbus->message_unref(call);
		return NULL;
	}
	reply = dbus->connection_send_with_reply_and_block(connection, call,
		darling_portal_timeout_ms(api), error);
	dbus->message_unref(call);
	if (!reply)
		return NULL;

	if (dbus->message_iter_init(reply, &args)
		&& dbus->message_iter_get_arg_type(&args) == DBUS_TYPE_OBJECT_PATH)
	{
		dbus->message_iter_get_basic(&args, &handle);
	}
	copy = handle ? strdup(handle) : NULL;
	dbus->message_unref(reply);
	return copy;
}

int darling_camera_portal_request_access(const struct darling_camera_portal_api* api)
{
	const struct darling_dbus* dbus;
	DBusConnection* connection;
	DBusError error;
	char* handle;
	int result;

	const struct darling_portal_api common = camera_api(api);
	if (!darling_portal_api_complete(&common))
		return DARLING_CAMERA_PORTAL_NOT_AVAILABLE;
	dbus = api->dbus;
	connection = darling_portal_open_session_bus(&common);
	if (!connection)
		return DARLING_CAMERA_PORTAL_NOT_AVAILABLE;

	dbus->error_init(&error);
	handle = request_access(&common, connection, &error);
	if (!handle)
		result = darling_portal_unavailable(error.name)
			? DARLING_CAMERA_PORTAL_NOT_AVAILABLE : DARLING_CAMERA_PORTAL_FAILED;
	else
		result = darling_portal_wait_response(&common, connection, handle, NULL, NULL);
	free(handle);
	dbus->error_free(&error);
	dbus->connection_close(connection);
	dbus->connection_unref(connection);
	return result;
}

int darling_camera_portal_open_remote(const struct darling_camera_portal_api* api, int* fd_out)
{
	const struct darling_portal_api common = camera_api(api);
	DBusConnection* connection;
	int result;

	if (!darling_portal_api_complete(&common) || !fd_out)
		return DARLING_CAMERA_PORTAL_NOT_AVAILABLE;
	*fd_out = -1;
	connection = darling_portal_open_session_bus(&common);
	if (!connection)
		return DARLING_CAMERA_PORTAL_NOT_AVAILABLE;

	result = darling_portal_open_remote(&common, connection, CAMERA_INTERFACE, NULL, fd_out);
	common.dbus->connection_close(connection);
	common.dbus->connection_unref(connection);
	return result;
}

const char* darling_camera_portal_strerror(int result)
{
	switch (result)
	{
		case DARLING_CAMERA_PORTAL_OK: return "success";
		case DARLING_CAMERA_PORTAL_NOT_AVAILABLE: return "camera portal unavailable";
		case DARLING_CAMERA_PORTAL_DENIED: return "camera access denied";
		case DARLING_CAMERA_PORTAL_CANCELLED: return "camera access request cancelled";
		case DARLING_CAMERA_PORTAL_FAILED: return "camera portal call failed";
		default: return "unknown camera portal error";
	}
}
