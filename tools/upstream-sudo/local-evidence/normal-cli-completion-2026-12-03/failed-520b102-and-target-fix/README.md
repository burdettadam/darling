# Exact 520b normal build failure and isolated target fix

The exact clean published root 520b102/server 7bdf81a full normal build failed after 12.837 seconds. Its original source, flags, generated RPC header and failure are retained. The four-line target-specific CMake patch then passed the actual normal target build and its 146-control CTest, with unchanged warning flags and generated RPC bytes. The patched target proof is distinct from the failed clean full build; no full patched build, private stage, system install or guest execution is claimed. The final clean full build must use a newly committed tuple containing the patch.

All payloads are plain UTF-8 text, at most 160,000 bytes each; the index binds every payload.
