# Process credential completion contracts

Three independent guest cases cover behavior not established by the paired-ID
fixture or the ordinary host credential tests:

* `concurrent` creates four observer threads and primes their ID getters. After
  each completed effective-ID change or rejected unrelated-ID request, all four
  threads must observe the new process state. Six transitions repeat sixteen
  times. Synchronization deliberately avoids treating separate getters as one
  atomic snapshot while another thread changes the credentials.
* `fork-activation` defers the child's first explicit credential query until
  after the parent changes its own IDs. It requires the child to retain the
  state inherited at fork, then checks independent changes in both processes.
  Sixteen children exercise the same ordering.
* `exec-transitions` checks successful ordinary and set-ID execs, failed missing
  and malformed images, preservation of real IDs, and the documented saved-ID
  effect of exec. Each successful exec runs the same independently staged image.

The source is written from the public
[effective-ID contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/seteuid.2.html),
[exec contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html),
[POSIX fork contract](https://pubs.opengroup.org/onlinepubs/9799919799/functions/fork.html)
and [pthread interfaces](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/pthread.3.html).
No Apple implementation code is used. These cases do not assert an undocumented
`setreuid`/`setregid` saved-ID rule, adopt the native observation matrix, prove
all possible concurrent interleavings, or complete the separate saved-ID review.

The ordinary launcher must execute the root-owned mode-6755 `privileged` image.
The suite does not call Darling's sudo shim. The `ordinary` image has mode-0755;
`invalid` is a root-owned mode-6755 regular file containing a deliberately invalid
executable header. Both executable probes are built from the same source with
the source-tree SDK and signed by the source-built signer. Staging occurs only
while the disposable guest is stopped.

Each case has its own CTest result, and the preparation/execution status is
recorded separately from every other primitive suite. The existing credential,
group, ownership and host-boundary tests remain required.

The nine host controls use actual threads, pipes, fork, exec and wait with an
explicit synthetic credential model. They require the fixture to reject stale
per-thread IDs, incorrect fork inheritance, unauthorized setters, state changes
on a failed setter/exec, and retained saved privilege after ordinary exec. They
do not alter any host IDs and never fill a guest acceptance gate.
