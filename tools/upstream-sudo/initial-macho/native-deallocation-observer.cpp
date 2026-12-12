// SPDX-License-Identifier: GPL-3.0-or-later
// Linked only into the native integration fixture with --wrap=free. The
// production allocator and native teardown remain unchanged.
#include "native-deallocation-observer.hpp"
#include <array>
#include <atomic>
#include <cstdint>

namespace {
enum class Phase : unsigned { Empty, Preparing, Armed, Forwarding, Completed };
struct Observation {
    std::atomic<uintptr_t> address{0};
    std::atomic<Phase> phase{Phase::Empty};
};
static_assert(std::atomic<uintptr_t>::is_always_lock_free &&
    std::atomic<Phase>::is_always_lock_free,
    "the allocator observer must not call locking atomic helpers");
constexpr unsigned slotCount = static_cast<unsigned>(NativeDeallocationObserver::Slot::Count);
std::array<Observation, slotCount> observations{};
}

bool NativeDeallocationObserver::arm(Slot slot, const void* allocation) noexcept {
    const auto index = static_cast<unsigned>(slot);
    if (index >= slotCount || !allocation) return false;
    const auto address = reinterpret_cast<uintptr_t>(allocation);
    auto& selected = observations[index];
    if (selected.phase.load(std::memory_order_acquire) != Phase::Empty) return false;
    // There is one registration controller. A completed slot may refer to a
    // recycled address, but an allocation must not occupy two live slots.
    for (const auto& observation : observations) {
        const auto phase = observation.phase.load(std::memory_order_acquire);
        if ((phase == Phase::Armed || phase == Phase::Forwarding) &&
            observation.address.load(std::memory_order_relaxed) == address) return false;
    }
    auto expected = Phase::Empty;
    if (!selected.phase.compare_exchange_strong(expected, Phase::Preparing,
            std::memory_order_acq_rel, std::memory_order_acquire)) return false;
    selected.address.store(address, std::memory_order_relaxed);
    selected.phase.store(Phase::Armed, std::memory_order_release);
    return true;
}

bool NativeDeallocationObserver::completed(Slot slot) noexcept {
    const auto index = static_cast<unsigned>(slot);
    return index < slotCount &&
        observations[index].phase.load(std::memory_order_acquire) == Phase::Completed;
}

extern "C" void __real_free(void* allocation) noexcept;
extern "C" void __wrap_free(void* allocation) noexcept {
    unsigned selected = slotCount;
    // Compare opaque address identity only while allocation is still valid.
    // Claiming the slot before forwarding prevents address reuse from being
    // mistaken for a second completion; after free, only the slot is touched.
    const auto address = reinterpret_cast<uintptr_t>(allocation);
    if (allocation) {
        for (unsigned index = 0; index < slotCount; ++index) {
            auto& observation = observations[index];
            if (observation.phase.load(std::memory_order_acquire) != Phase::Armed ||
                observation.address.load(std::memory_order_relaxed) != address) continue;
            auto expected = Phase::Armed;
            if (observation.phase.compare_exchange_strong(expected, Phase::Forwarding,
                    std::memory_order_acq_rel, std::memory_order_acquire)) selected = index;
            break;
        }
    }
    // Always call the same allocator exactly once, including for null and
    // unrelated allocations. No allocation, logging, native lock or reference
    // operation is permitted on this forwarding path.
    __real_free(allocation);
    if (selected < slotCount)
        observations[selected].phase.store(Phase::Completed, std::memory_order_release);
}
