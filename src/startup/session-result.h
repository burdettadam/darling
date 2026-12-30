// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_SESSION_RESULT_H
#define DARLING_SESSION_RESULT_H

// After dispatch only a confirmed guest result establishes completion.
// A lost reply never authorizes replay. Legacy peers flatten signal and exit.
enum session_outcome {
	SESSION_UNKNOWN,
	SESSION_TRANSPORT_LOST,
	SESSION_LEGACY_STATUS,
	SESSION_EXITED,
	SESSION_SIGNALED,
	SESSION_NOT_DISPATCHED,
	SESSION_DENIED,
	SESSION_AUTHENTICATION_REQUIRED,
	// Only the worker's fixed ordinary readiness command ran. Never
	// report a requested shell command as completed on this evidence.
	SESSION_ORDINARY_READY,
};

struct session_result {
	enum session_outcome outcome;
	int value;
};

static inline int session_cli_status(struct session_result result)
{
	switch (result.outcome) {
		case SESSION_EXITED:
		case SESSION_LEGACY_STATUS:
			return result.value;
		case SESSION_SIGNALED:
			return 128 + result.value;
		default:
			return 1;
	}
}
#endif
