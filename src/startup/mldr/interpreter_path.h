/*
This file is part of Darling.

Copyright (C) 2026 Darling Developers

Darling is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

Darling is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with Darling.  If not, see <http://www.gnu.org/licenses/>.
*/

#ifndef _MLDR_INTERPRETER_PATH_H_
#define _MLDR_INTERPRETER_PATH_H_

#include "loader.h"
#include <darling-config.h>
#include <string.h>

/* Translate a host spelling for argv or executable_path. The input may
 * already be in the output buffer. This does not resolve or open a path. */
static inline bool mldr_unexpand_path(const struct load_results* lr, const char* path,
		char* out, size_t capacity)
{
	size_t prefix = 0;
	size_t root = lr->root_path_length;
	if (root) {
		while (root && lr->root_path[root - 1] == '/')
			--root;
		if (strncmp(path, lr->root_path, root) == 0 && (path[root] == '/' || path[root] == '\0')) {
			path = path[root] ? path + root : "/";
		} else {
			prefix = sizeof(SYSTEM_ROOT) - 1;
		}
	}

	size_t length = strlen(path);
	if (prefix >= capacity || length >= capacity - prefix)
		return false;
	memmove(out + prefix, path, length + 1);
	if (prefix)
		memcpy(out, SYSTEM_ROOT, prefix);
	return true;
}

/**
 * Called when argv[0] names an interpreter: converts it from a host path to a
 * path inside the prefix ("unexpands" it). A path under the prefix root loses
 * the root, any other path gets SYSTEM_ROOT in front. The result lives in a
 * static buffer of 4096 bytes; a path that does not fit ends the process with
 * an error. Does nothing when there is no prefix root.
 */
void vchroot_unexpand_interpreter(struct load_results* lr);

#endif
