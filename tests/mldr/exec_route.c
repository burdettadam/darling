// Exercise the production execve route before any loader or native path lookup.
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <darlingserver/readonly-filesystem-protocol.h>

static int route_status, probe_status, prepare_status, relocate_status, closed;
static unsigned queries, copies, probes, preparations;
static uint32_t route;
#define LINUX_SC_PAGESIZE 30
#define native_sysconf(n) 4096
#define errno_linux_to_bsd(n) (n)
int darling_readonly_file_route(uint32_t* value) {
	++queries;
	*value = route;
	return route_status;
}
long darling_copyinstr(char* path, const char* name, size_t capacity, size_t page) {
	++copies;
	assert(capacity == 4096 && page == 4096);
	if (!name) return -EFAULT;
	strcpy(path, name);
	return (long)strlen(path);
}
int darling_readonly_exec_probe(void) {
	++probes;
	return probe_status;
}
int darling_readonly_prepare_exec(const char* name, size_t length, int* fd, uint64_t* size) {
	++preparations;
	assert(!strcmp(name, "/test") && length == 5 && *fd == -1);
	if (prepare_status) return prepare_status;
	*fd = 1;
	*size = 512;
	return 0;
}
int relocate_exec_descriptor(int* fd) {
	assert(*fd == 1);
	if (relocate_status) return relocate_status;
	*fd = 4;
	return 0;
}
void close_internal(int fd) { assert(fd == 1); ++closed; }

static int select_image(const char* fname) {
	struct { char path[4096]; } vc;
	int ret, fd = -1;
	bool selected_exec = false, is_macho = false;
#include "xnu-exec-route.inc"
	assert(selected_exec == is_macho && fd == (selected_exec ? 4 : -1));
	return selected_exec;
}

int main(void) {
	route = DSERVER_READONLY_FILESYSTEM_ROUTE_NATIVE;
	assert(select_image("/test") == 0 && queries == 1 && !copies);
	route_status = -ENXIO;
	assert(select_image("/test") == -ENXIO && !copies);
	route_status = 1;
	assert(select_image("/test") == -EPROTO && !copies);
	route_status = 0;
	route = UINT32_MAX;
	assert(select_image("/test") == -EPROTO && !copies);
	route = DSERVER_READONLY_FILESYSTEM_ROUTE_MANAGED;
	assert(select_image(NULL) == -EFAULT && !probes);
	assert(select_image("") == -ENOENT && !probes);
	probe_status = -EOPNOTSUPP;
	assert(select_image("/test") == -EOPNOTSUPP && !preparations);
	probe_status = 0;
	prepare_status = -EPERM;
	assert(select_image("/test") == -EPERM && !closed);
	prepare_status = 0;
	relocate_status = -EMFILE;
	assert(select_image("/test") == -EMFILE && closed == 1);
	relocate_status = 0;
	assert(select_image("/test") == 1 && closed == 1);
	assert(queries == 10 && copies == 6 && probes == 4 && preparations == 3);
	puts("PASS: default exec route, managed refusal, source handoff and cleanup");
}
