// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_INITIAL_NATIVE_DEALLOCATION_OBSERVER_HPP
#define DARLING_INITIAL_NATIVE_DEALLOCATION_OBSERVER_HPP

namespace NativeDeallocationObserver {

// These fixture-only slots live until process exit. Each is armed once by the
// observer, while it owns the allocation or a native reference preventing its
// destruction. They never retain, release, or dereference that allocation.
enum class Slot : unsigned {
    ForwardingControl,
    PredecessorTask,
    PredecessorThread,
    CurrentTask,
    CurrentThread,
    Count,
};

bool arm(Slot slot, const void* allocation) noexcept;
bool completed(Slot slot) noexcept;

} // namespace NativeDeallocationObserver

#endif
