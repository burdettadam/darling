#ifndef _MLDR_LOADER_H_
#define _MLDR_LOADER_H_

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <darlingserver/exec-transition.h>
#include <darlingserver/exec-startup.h>
#include "initial_image.h"

struct load_results {
	unsigned long mh;
	unsigned long entry_point;
	unsigned long stack_size;
	unsigned long dyld_all_image_location;
	unsigned long dyld_all_image_size;
	uint8_t uuid[16];

	unsigned long vm_addr_max;
	bool _32on64;
	unsigned long base;
	uint32_t bprefs[4];
	char* root_path;
	size_t root_path_length;
	unsigned long stack_top;
	// size of the initial mapping below stack_top
	unsigned long stack_map_size;
	char* socket_path;
	int kernfd;
	int lifetime_pipe;

	// Private matched-runtime operation identity, not executable authority.
	// Retained through loader retries; never placed on the guest stack.
	dserver_exec_transition_t exec_transition;
	bool has_exec_transition;
	// Original direct Mach-O source. This owned descriptor survives loader
	// retries and is distinct from any sealed code-signing mapping snapshot.
	int exec_image_fd;
	bool has_exec_image;
	// Selected exec transports a guest spelling for metadata. Its source
	// still comes only from the independently checked owned descriptor.
	bool exec_path_is_guest;
	// Selected exec keeps caller environment data outside native environ.
	// The descriptor survives pre-checkin retries and is consumed only after
	// the exact Server startup admission. envp then owns the restored vector
	// and strings for the lifetime of this guest image.
	int exec_environment_fd;
	bool has_exec_environment;
	bool selected_startup_admitted;

	// Distinct first-launch owned source. Mutually exclusive with either
	// managed exec carrier; carries no guest or native credential authority.
	int initial_image_fd;
	bool has_initial_image;

	// seal the read-only segments of the images mldr maps (code_signing_gate())
	bool seal_images;

	// the main executable is arm64e (signs and authenticates pointers with the arm64e ABI)
	bool arm64e;

	// mldr turned the PAC keys off for this process; dyld is told through the apple vector
	bool ptrauth_disabled;

	size_t argc;
	size_t envc;
	char** argv;
	char** envp;
};

#endif // _MLDR_LOADER_H_
