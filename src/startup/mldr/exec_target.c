/*
This file is part of Darling.

Copyright (C) 2026 Cristian Magherusan-Stanciu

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

#include "exec_target.h"
#include <stddef.h>
#include <string.h>

const char* mldr_exec_target(int argc, char* const* argv, const char* env_path, enum mldr_exec_target_source* source)
{
	const char* bang = argc > 0 ? strchr(argv[0], '!') : NULL;

	if (bang != NULL)
	{
		*source = MLDR_TARGET_ARGV0;
		return bang + 1;
	}
	if (argc > 0 && env_path != NULL && env_path[0] != '\0')
	{
		*source = MLDR_TARGET_ENV;
		return env_path;
	}
	if (argc > 1)
	{
		*source = MLDR_TARGET_ARGV1;
		return argv[1];
	}
	*source = MLDR_TARGET_NONE;
	return NULL;
}

size_t mldr_remove_loader_argument(size_t argc, char** argv)
{
	if (argc == 0)
		return 0;

	// Linux also reads the original string area for the process command line.
	// Save its base before terminating the vector, even with no guest arguments.
	char* base = argv[0];
	size_t prefix = strlen(base) + 1;
	char* first = argv[1];
	size_t bytes = 0;
	--argc;
	for (size_t i = 0; i < argc; ++i) {
		argv[i] = base + bytes;
		bytes += strlen(argv[i + 1]) + 1;
	}
	argv[argc] = NULL;
	if (bytes)
		memmove(base, first, bytes);
	memset(base + bytes, 0, prefix);
	return argc;
}
