# Basic file attribute requests

This standalone guest CTest runs the matching XNU component's
`darling/tests/getattrlist-basic-metadata.c` fixture as an ordinary user. It
checks owner, group and mode fields in requests with and without
`ATTR_CMN_RETURNED_ATTRS`, through both path and descriptor APIs. The fixture
also covers field ordering, mixed requests and existing error cases. It creates
its temporary files under `/tmp`.

The integration runner compiles the fixture against the source SDK and installed
runtime, signs and stages it as an ordinary mode-0755 Mach-O executable, and
records its hash with the other probes. The existing contract wrapper preserves
both guest and launcher exit status. CTest requires the success marker, rejects
`FAIL:` output, and bounds execution at 45 seconds around the wrapper's 30-second
timeout.

With that matching executable staged in the guest:

```sh
cmake -S tools/upstream-sudo/file-attributes -B "$test_work/attribute-ctest" \
  -DGUEST_RUNNER="$DARLING_SRC/tools/upstream-sudo/contracts/run-contract.sh;darling" \
  -DGUEST_GETATTRLIST_BINARY=/opt/darling-privilege-contracts/getattrlist-basic-metadata
(cd "$test_work/attribute-ctest" && ctest --verbose --output-on-failure)
```

`run-privilege-contracts.sh` records preparation, configuration, discovery and
execution separately. A failure in this suite still permits the independent
group, object-lifecycle and privilege suites to run and fails the aggregate gate.
Their assertions and prerequisites remain required. This request-format test
does not qualify filesystem ownership, set-ID execution or sudo replacement.

The fixture follows the public
[Apple `getattrlist` manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getattrlist.2.html)
and reuses the matching component's existing metadata values and public headers.
