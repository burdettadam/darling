# Selected loader startup transport integration

The descriptor-plan guest run exposed a production loader transport gap. The
generated startup RPC now supports optional reply descriptors and requires an
atomic close-on-exec receive hook. The loader's production hook header exposed
only the legacy receive function. Consequently, its generated explicit startup
wrapper returned `-EBADMSG` before sending a request. Host transport fixtures had
provided the missing hook themselves, so their successful checks did not cover
this production integration.

The exact failed guest cohort is run 48813012830 at root
`96e9d37b4d73eaf2035273df0372fa42bacb2c9b`, tree
`48104f7bb32918a37e7ad731317fb2186d9f7195`, Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f` and XNU
`96b5c80398cfea7bf3055ef350c2bbe5cfdf0393`. Initial signed, unsigned and tampered
cases passed; ordinary replacement captured its new memory but never retained
a completed supervisor phase sample. Its diagnostic was too broad to name the
internal return. Later preprocessing and the real generated-wrapper regression
reproduce the pre-send refusal with the unchanged production hook header.

## Correction

The loader now exposes `dserver_rpc_hooks_receive_message_cloexec`, backed by
native `recvmsg(MSG_CMSG_CLOEXEC)`. A shared receive helper keeps the existing
errno translation and server-to-client message refusal for both entry points.
The legacy hook still uses flags 0. Descriptor-bearing replies acquire
close-on-exec atomically; no later `fcntl` fallback is introduced. The shared
header serves both native loader targets.

No Server, XNU, protocol, privilege-policy or admission guard changes are
required. The existing owner staging, installation and Confirm transaction
continue to validate and retire returned references.

## Regression and diagnostics

`tests/mldr/run-startup-transport.py` generates the complete production RPC
translation unit and force-includes the actual loader hook header. Its authored
local peer exercises real UNIX descriptor transfer for Admit and Confirm,
optional slot shapes, refusal, malformed reply cleanup, atomic close-on-exec,
legacy receive semantics, errno translation and the existing S2C refusal.
Against the pinned original hook it records 29 checks and 13 failures, with
actual `-74` responses and absent peer requests. Against the corrected hook,
all **49 checks pass**; independent review repeated that result. Both attempts
are retained. The focused managed-exec workflow and CTest run the regression.

Loader startup failures now emit one bounded fixed phase label and the actual
negative return code. Successful startup emits nothing. The diagnostic carries
no paths, process identities, descriptor contents or environment values. All
guards, returned errors and cleanup order remain intact, including first-error
precedence if signal restoration also fails.

The actual-body loader controls pass 65 loader, 32 image and 82 descriptor/
diagnostic checks. The updated extraction harness also passes the original
65/32/44 checks against the failed cohort's source. These checks and the
generated-wrapper regression do not replace the next exact-source guest run.

## Qualification boundary

The preceding owned native exec observer passed all ten original real native
controls in run 48820081414 at `ae83b8d0def8a1044e460f061ee49b59e244f479`.
Its integration with this corrected loader still needs the combined format-9
guest case. Preserve the earlier failed format-8 guest result and both native
attempts. Restricted startup, continuous descriptor quiescence, Mach observer
retirement, selected native fork and unchanged sudo/plugins remain separate.
The historical sudo ledger remains **9 passed / 10 failed / 5 not run**, with
production selection **OFF**.
