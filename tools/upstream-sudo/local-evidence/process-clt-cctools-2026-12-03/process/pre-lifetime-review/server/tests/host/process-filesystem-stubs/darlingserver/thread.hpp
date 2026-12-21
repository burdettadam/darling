#pragma once
#include <cstdint>
namespace DarlingServer {
struct Thread {
	uint64_t nativeNamespaceID = 1, identity = 11;
	uint64_t nsid() const { return nativeNamespaceID; }
	uint64_t eternalID() const { return identity; }
};
}
