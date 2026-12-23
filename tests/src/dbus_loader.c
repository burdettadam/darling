// Copyright (C) 2026 Lubos Dolezel
//
// The shared loader of the dbus wrapper library (src/libdarlingdbus): it
// reports a library that cannot be loaded (-1) and a library without the
// libdbus functions (-2) without touching the caller's table, hands the same
// table to every thread, and, where the wrapper is usable, the functions work
// (escaping, and a method call on a private bus when DBUS_LOADER_TEST_BUS is
// set to its address).
//
// Build the loader source into the test, with src/libdarlingdbus/include and
// the dbus-1 headers in the include path:
//   cc -o t tests/src/dbus_loader.c src/libdarlingdbus/darling_dbus.c \
//       -Isrc/libdarlingdbus/include $(pkg-config --cflags dbus-1)
#include "darling_dbus.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int g_failures = 0;
static unsigned int g_flags;

#define CHECK(cond) do { if (!(cond)) { printf("FAIL %d: %s\n", __LINE__, #cond); g_failures++; } } while (0)

static const struct darling_dbus* g_seen[8];

static void* get_thread(void* arg)
{
	g_seen[(long) arg] = darling_dbus_get(g_flags);
	return NULL;
}

static int table_is_empty(const struct darling_dbus* table)
{
	static const struct darling_dbus empty;
	return memcmp(table, &empty, sizeof(empty)) == 0;
}

static void test_failures(void)
{
	struct darling_dbus table;

	memset(&table, 0, sizeof(table));
	CHECK(darling_dbus_load("/nonexistent/libdbus.dylib", 0, &table) == -1);
	CHECK(table_is_empty(&table));

	// a library that loads but has no libdbus functions
	CHECK(darling_dbus_load(g_flags ? "libc.so.6" : "/usr/lib/libSystem.B.dylib", 0, &table) == -2);
	CHECK(table_is_empty(&table));

	// the host fallback only adds library names: inside the prefix none of them loads
	if (g_flags) {
		CHECK(darling_dbus_load("/nonexistent/libdbus.dylib", DARLING_DBUS_HOST_FALLBACK, &table) == 0);
		CHECK(!table_is_empty(&table));
	} else {
		CHECK(darling_dbus_load("/nonexistent/libdbus.dylib", DARLING_DBUS_HOST_FALLBACK, &table) == -1);
		CHECK(table_is_empty(&table));
	}
}

static void test_shared_table(void)
{
	pthread_t threads[8];
	struct darling_dbus direct;
	int usable;

	memset(&direct, 0, sizeof(direct));
	usable = darling_dbus_load(NULL, g_flags, &direct) == 0;
	if (g_flags) CHECK(usable);

	for (long i = 0; i < 8; i++)
		CHECK(pthread_create(&threads[i], NULL, get_thread, (void*) i) == 0);
	for (int i = 0; i < 8; i++)
		pthread_join(threads[i], NULL);

	for (int i = 1; i < 8; i++)
		CHECK(g_seen[i] == g_seen[0]);
	CHECK(darling_dbus_get(g_flags) == g_seen[0]);
	if (g_flags) CHECK(darling_dbus_get(0) == NULL); // host fallback is opt-in
	CHECK(darling_dbus_get(DARLING_DBUS_HOST_FALLBACK) == g_seen[0]);
	// the shared loader finds the wrapper exactly when a direct load of it succeeds
	CHECK((g_seen[0] != NULL) == usable);
	printf("%s %s\n", g_flags ? "host fallback" : "wrapper", usable ? "usable" : "not usable");

	if (g_seen[0] == NULL)
		return;

	char* escaped = g_seen[0]->address_escape_value("a b");
	CHECK(escaped != NULL && strcmp(escaped, "a%20b") == 0);
	g_seen[0]->free(escaped);

	DBusError error;
	g_seen[0]->error_init(&error);
	DBusConnection* connection = g_seen[0]->connection_open_private("unix:path=/nonexistent/bus-socket", &error);
	CHECK(connection == NULL);
	CHECK(error.name != NULL);
	g_seen[0]->error_free(&error);
}

static void test_method_call(const struct darling_dbus* api, const char* address)
{
	DBusError error;
	api->error_init(&error);
	DBusConnection* connection = api->connection_open_private(address, &error);
	CHECK(connection != NULL);
	if (connection == NULL)
		return;
	CHECK(api->bus_register(connection, &error));

	DBusMessage* call = api->message_new_method_call("org.freedesktop.DBus", "/org/freedesktop/DBus",
		"org.freedesktop.DBus", "ListNames");
	CHECK(call != NULL);
	DBusMessage* reply = api->connection_send_with_reply_and_block(connection, call, 5000, &error);
	CHECK(reply != NULL);
	int found = 0;
	if (reply != NULL)
	{
		DBusMessageIter iter, names;
		CHECK(api->message_iter_init(reply, &iter));
		CHECK(api->message_iter_get_arg_type(&iter) == DBUS_TYPE_ARRAY);
		api->message_iter_recurse(&iter, &names);
		while (api->message_iter_get_arg_type(&names) == DBUS_TYPE_STRING)
		{
			const char* name = NULL;
			api->message_iter_get_basic(&names, &name);
			if (name != NULL && strcmp(name, "org.freedesktop.DBus") == 0)
				found = 1;
			api->message_iter_next(&names);
		}
		api->message_unref(reply);
	}
	CHECK(found);
	api->message_unref(call);
	api->connection_close(connection);
	api->connection_unref(connection);
	api->error_free(&error);
}

static void test_typed_messages(const struct darling_dbus* api)
{
	DBusMessage* message = api->message_new_method_call("org.freedesktop.DBus",
		"/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames");
	CHECK(message != NULL);
	if (!message) return;
	DBusMessageIter args, dict;
	const unsigned char sample[] = {0, 127, 255};
	const char* text = "hello";
	dbus_bool_t flag = TRUE;
	dbus_uint32_t count = 42;
	api->message_iter_init_append(message, &args);
	if (!api->message_iter_open_container(&args, DBUS_TYPE_ARRAY, "{sv}", &dict)) {
		CHECK(0); api->message_unref(message); return;
	}
	if (!darling_dbus_append_basic_variant(api, &dict, "text", DBUS_TYPE_STRING, &text) ||
	    !darling_dbus_append_basic_variant(api, &dict, "flag", DBUS_TYPE_BOOLEAN, &flag) ||
	    !darling_dbus_append_basic_variant(api, &dict, "count", DBUS_TYPE_UINT32, &count)) {
		CHECK(0); api->message_iter_abandon_container(&args, &dict);
		api->message_unref(message); return;
	}
	if (!api->message_iter_close_container(&args, &dict) ||
	    !darling_dbus_append_bytes(api, &args, sample, sizeof(sample)) ||
	    !darling_dbus_append_bytes(api, &args, NULL, 0)) {
		CHECK(0); api->message_unref(message); return;
	}
	CHECK(strcmp(api->message_get_signature(message), "a{sv}ayay") == 0);
	DBusMessageIter read;
	if (api->message_iter_init(message, &read)) {
		const unsigned char* bytes = NULL;
		int size = -1;
		CHECK(!darling_dbus_read_bytes(api, &read, &bytes, &size));
		CHECK(api->message_iter_next(&read));
		CHECK(darling_dbus_read_bytes(api, &read, &bytes, &size));
		CHECK(size == (int)sizeof(sample) && bytes && memcmp(bytes, sample, sizeof(sample)) == 0);
		CHECK(api->message_iter_next(&read));
		CHECK(darling_dbus_read_bytes(api, &read, &bytes, &size));
		CHECK(size == 0);
	} else CHECK(0);
	api->message_unref(message);
}


/* Fail each encoder operation in turn. The caller must discard the
 * message on FALSE; each successfully opened, still-live iterator must
 * be closed or abandoned exactly once. No live D-Bus service is needed. */
static unsigned fault_at, fault_step, live_containers, abandoned;

static dbus_bool_t fault_operation(void)
{
	return ++fault_step != fault_at;
}

static dbus_bool_t fault_open(DBusMessageIter* parent, int type,
	const char* signature, DBusMessageIter* child)
{
	(void)parent; (void)type; (void)signature; (void)child;
	if (!fault_operation()) return FALSE;
	++live_containers;
	return TRUE;
}

static dbus_bool_t fault_append(DBusMessageIter* iter, int type, const void* value)
{
	(void)iter; (void)type; (void)value;
	return fault_operation();
}

static dbus_bool_t fault_append_array(DBusMessageIter* iter, int type,
	const void* value, int count)
{
	(void)count;
	return fault_append(iter, type, value);
}

static dbus_bool_t fault_close(DBusMessageIter* parent, DBusMessageIter* child)
{
	(void)parent; (void)child;
	CHECK(live_containers > 0);
	--live_containers;
	/* Closing invalidates the child even on failure. */
	return fault_operation();
}

static void fault_abandon(DBusMessageIter* parent, DBusMessageIter* child)
{
	(void)parent; (void)child;
	CHECK(live_containers > 0);
	--live_containers;
	++abandoned;
}

static void test_encoder_failures(void)
{
	const struct darling_dbus api = {
		.message_iter_open_container = fault_open,
		.message_iter_append_basic = fault_append,
		.message_iter_append_fixed_array = fault_append_array,
		.message_iter_close_container = fault_close,
		.message_iter_abandon_container = fault_abandon,
	};
	DBusMessageIter iter;
	dbus_uint32_t value = 42;
	const unsigned char bytes[] = {0, 127, 255};
	const unsigned expected_variant_abandons[] = {0, 0, 1, 1, 2, 1, 0};
	for (fault_at = 0; fault_at <= 6; ++fault_at) {
		fault_step = live_containers = abandoned = 0;
		CHECK(!!darling_dbus_append_basic_variant(&api, &iter, "count",
			DBUS_TYPE_UINT32, &value) == (fault_at == 0));
		CHECK(live_containers == 0);
		CHECK(abandoned == expected_variant_abandons[fault_at]);
	}
	const unsigned expected_array_abandons[] = {0, 0, 1, 0};
	for (fault_at = 0; fault_at <= 3; ++fault_at) {
		fault_step = live_containers = abandoned = 0;
		CHECK(!!darling_dbus_append_bytes(&api, &iter, bytes, 3) == (fault_at == 0));
		CHECK(live_containers == 0);
		CHECK(abandoned == expected_array_abandons[fault_at]);
	}
	fault_at = fault_step = live_containers = abandoned = 0;
	CHECK(!darling_dbus_append_bytes(&api, &iter, NULL, 1));
	CHECK(!darling_dbus_append_bytes(&api, &iter, bytes, -1));
	CHECK(!darling_dbus_append_basic_variant(&api, &iter, "count",
		DBUS_TYPE_ARRAY, &value));
	CHECK(fault_step == 0);
}

int main(void)
{
	g_flags = getenv("DBUS_LOADER_TEST_HOST") ? DARLING_DBUS_HOST_FALLBACK : 0;
	test_encoder_failures();
	test_failures();
	test_shared_table();
	if (g_seen[0] != NULL)
		test_typed_messages(g_seen[0]);

	const char* bus = getenv("DBUS_LOADER_TEST_BUS");
	if (g_flags) CHECK(bus != NULL && g_seen[0] != NULL);
	if (bus != NULL && g_seen[0] != NULL)
		test_method_call(g_seen[0], bus);

	if (g_failures == 0)
		printf("PASS\n");
	else
		printf("FAILED %d\n", g_failures);
	return g_failures == 0 ? 0 : 1;
}
