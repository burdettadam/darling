// SPDX-License-Identifier: GPL-3.0-or-later
// The normal mode tests actual linker forwarding to libc. The controlled mode
// keeps the allocator call in flight to test completion publication ordering;
// it does not represent native Task/Thread destruction or a guest execution.
#include "native-deallocation-observer.hpp"
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <thread>

using NativeDeallocationObserver::Slot;
using NativeDeallocationObserver::arm;
using NativeDeallocationObserver::completed;
namespace {
unsigned checks = 0, failures = 0;
void expect(bool result, const char* label) {
    ++checks;
    if (!result) { ++failures; std::fprintf(stderr, "FAIL %s\n", label); }
}
}

#ifdef NATIVE_DEALLOCATION_CONTROLLED_FREE
namespace {
uintptr_t controlledAddress = 0;
std::atomic<bool> entered{false}, mayReturn{false}, incompleteAfterFree{false};
std::atomic<unsigned> forwards{0};
}
extern "C" void __wrap_free(void*) noexcept;
extern "C" void __real_free(void* allocation) noexcept {
    ++forwards;
    const bool controlled = reinterpret_cast<uintptr_t>(allocation) == controlledAddress;
    if (controlled) {
        entered.store(true, std::memory_order_release);
        while (!mayReturn.load(std::memory_order_acquire)) std::this_thread::yield();
    }
    std::free(allocation);
    if (controlled) {
        incompleteAfterFree.store(!completed(Slot::PredecessorTask), std::memory_order_release);
        errno = EDOM;
    }
}
#endif

int main() {
#ifdef NATIVE_DEALLOCATION_CONTROLLED_FREE
    void* owned = std::calloc(1, 1);
    if (!owned) return 2;
    controlledAddress = reinterpret_cast<uintptr_t>(owned);
    expect(arm(Slot::PredecessorTask, owned), "controlled allocation is armed");
    int returnedErrno = 0;
    std::thread worker([owned, &returnedErrno] {
        __wrap_free(owned);
        returnedErrno = errno;
    });
    owned = nullptr;
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);
    while (!entered.load(std::memory_order_acquire) && std::chrono::steady_clock::now() < deadline)
        std::this_thread::yield();
    expect(entered.load(std::memory_order_acquire), "forwarded allocator was entered");
    expect(!completed(Slot::PredecessorTask), "in-flight allocator is not completed");
    mayReturn.store(true, std::memory_order_release);
    worker.join();
    controlledAddress = 0;
    expect(incompleteAfterFree.load(std::memory_order_acquire), "completion is withheld until allocator returns");
    expect(completed(Slot::PredecessorTask), "completion becomes visible after allocator returns");
    expect(returnedErrno == EDOM, "wrapper preserves the forwarded allocator errno");
    void* unrelated = std::malloc(3);
    if (!unrelated) return 2;
    __wrap_free(nullptr);
    __wrap_free(unrelated);
    unrelated = nullptr;
    expect(forwards.load() == 3, "null and unrelated frees are each forwarded once");
#else
    void* first = std::malloc(1);
    void* task = std::malloc(32);
    void* thread = std::malloc(64);
    void* currentTask = std::malloc(32);
    void* currentThread = std::malloc(64);
    if (!first || !task || !thread || !currentTask || !currentThread) return 2;
    expect(!arm(Slot::ForwardingControl, nullptr), "null allocations are refused");
    expect(!arm(Slot::Count, first) && !completed(Slot::Count), "invalid slots are refused");
    expect(arm(Slot::ForwardingControl, first), "positive forwarding allocation is armed");
    expect(!arm(Slot::ForwardingControl, first), "a slot cannot be registered twice");
    expect(!arm(Slot::PredecessorTask, first), "one live allocation cannot occupy two slots");
    expect(!completed(Slot::ForwardingControl), "an armed allocation is not completed");
    void* unrelated = std::malloc(3);
    if (!unrelated) return 2;
    std::free(nullptr);
    std::free(unrelated);
    unrelated = nullptr;
    expect(!completed(Slot::ForwardingControl), "unrelated frees cannot complete a selected allocation");
    std::free(first);
    first = nullptr;
    expect(completed(Slot::ForwardingControl), "real forwarded control free is observed");
    expect(!arm(Slot::ForwardingControl, task), "a consumed slot cannot track a recycled allocation");
    expect(arm(Slot::PredecessorTask, task) && arm(Slot::PredecessorThread, thread),
        "distinct selected allocations are armed");
    expect(!completed(Slot::PredecessorTask) && !completed(Slot::PredecessorThread),
        "retained selected allocations are not freed");
    expect(arm(Slot::CurrentTask, currentTask) && arm(Slot::CurrentThread, currentThread),
        "both current slots coexist with the retained predecessor pair");
    expect(!completed(Slot::CurrentTask) && !completed(Slot::CurrentThread),
        "retained current allocations are not freed");
    std::thread currentWorker([currentThread] { std::free(currentThread); });
    currentThread = nullptr;
    currentWorker.join();
    expect(completed(Slot::CurrentThread), "real forwarded current thread-slot free is observed");
    expect(!completed(Slot::CurrentTask) && !completed(Slot::PredecessorTask) &&
        !completed(Slot::PredecessorThread), "a current free cannot complete any other live slot");
    std::free(currentTask);
    currentTask = nullptr;
    expect(completed(Slot::CurrentTask), "real forwarded current task-slot free is observed");
    expect(!completed(Slot::PredecessorTask) && !completed(Slot::PredecessorThread),
        "both predecessor allocations remain unfreed after the current pair is freed");
    std::thread worker([thread] { std::free(thread); });
    thread = nullptr;
    worker.join();
    expect(completed(Slot::PredecessorThread), "real forwarded thread-slot free is observed");
    expect(!completed(Slot::PredecessorTask), "another selected free cannot complete the task slot");
    std::free(task);
    task = nullptr;
    expect(completed(Slot::PredecessorTask), "real forwarded task-slot free is observed");
#endif
    std::printf("{\"checks\":%u,\"failures\":%u}\n", checks, failures);
    return failures ? 1 : 0;
}
