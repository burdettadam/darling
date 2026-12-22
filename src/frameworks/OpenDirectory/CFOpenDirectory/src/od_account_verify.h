// Private local account backend. Keep the single crypt lock in this translation unit.
// Included once by CFOpenDirectoryLocal.c and independently by host fixture tests.
#pragma once
#include <errno.h>
#include <pthread.h>
#include <pwd.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

// crypt() returns a static buffer
static pthread_mutex_t cryptLock = PTHREAD_MUTEX_INITIALIZER;

static bool constantTimeEquals(const char* a, const char* b)
{
	const size_t length = strlen(a);
	return length == strlen(b) && timingsafe_bcmp(a, b, length) == 0;
}

// Checks the password against the hash Libinfo returns for the account. An
// account without a usable hash (empty, "*" or disabled with "!") never
// verifies, and Libinfo hands out hashes only to callers allowed to see them.
static bool verifyAgainstAccountEx(const char* name, const char* password, bool* hasHash)
{
	size_t size = 4096;
	bool matches = false;

	if (hasHash != NULL)
		*hasHash = false;

	for (;;)
	{
		char* buffer = malloc(size);
		struct passwd pw, *result = NULL;
		int err;

		if (buffer == NULL)
			return false;

		err = getpwnam_r(name, &pw, buffer, size, &result);
		if (err == 0 && result != NULL)
		{
			const char* hash = result->pw_passwd;
			if (hash != NULL && strlen(hash) > 2 && hash[0] != '*' && hash[0] != '!')
			{
				if (hasHash != NULL)
					*hasHash = true;
				pthread_mutex_lock(&cryptLock);
				const char* computed = crypt(password, hash);
				matches = computed != NULL && constantTimeEquals(computed, hash);
				pthread_mutex_unlock(&cryptLock);
			}
		}

		memset(buffer, 0, size);
		free(buffer);
		if (err != ERANGE || size >= 1024 * 1024)
			break;
		size *= 2;
	}

	return matches;
}

static bool verifyAgainstAccount(const char* name, const char* password)
{
	return verifyAgainstAccountEx(name, password, NULL);
}
