#!/usr/bin/env python3
"""Summarize one sudo replacement run without treating absent evidence as a pass.

This is a coverage ledger for the exact source/runtime receipt. It does not
attest a build or authorize publication. Host controls never fill guest gates.
Each phase runs once through run-phase.py. Its start record and final seal bind
the candidate, run/attempt ID, runtime receipt and every expected output hash.
The wrapper verifies live sources and installed images at the phase boundaries.
An ordinary nonzero phase exit can retain another gate's complete evidence;
signals, incomplete phases, missing outputs and changed receipts cannot pass.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import stat
import sys
import xml.etree.ElementTree as ET


SUDO_COMMIT = "d1b48c651cec19fe37d1f0d3299d2283fb0f88e4"

# https://github.com/burdettadam/darling/actions/runs/46808696358
# Preserve every recorded host regression; extra cases are welcome.
BASELINE_HOST_CASES = tuple("""
sudo_parser
sudo_cli
sudo_identity
submodule_remotes
swift_toolchain
install_symlink
android_layout
architecture
debian_packaging
rpm_packaging
target_conditionals
carboncore_folders_header
corebluetooth_wire
wrapgen_arm64_wrappers
wrapgen_variadic_warning
darlingserver_message_recv
darlingserver_message_recv_reuse
darlingserver_message_send
darlingserver_message_direct_send
darlingserver_message_credentials
darlingserver_workqueue_inline
darlingserver_task_credentials
darlingserver_credential_operations
darlingserver_credential_taint
darlingserver_credential_token_readers
darlingserver_fork_reservation
darlingserver_fork_snapshot
darlingserver_task_credential_tokens
darlingserver_task_construction
darlingserver_logging
darlingserver_system_config
darlingserver_platform_identity
darlingserver_iosurface_registry
darlingserver_prefix_setup
darlingserver_run_mode
darlingserver_process_memory
darlingserver_process_credentials
darlingserver_supplementary_groups
darlingserver_credential_taint_query
darlingserver_guest_uid
darlingserver_identity_readers
darlingserver_legacy_uidgid
darlingserver_mach_sq_attach
darlingserver_call_peer_uid
darlingserver_call_pid_order
darlingserver_call_push_reply_pipe
darlingserver_call_thread_owner
darlingserver_call_fork_checkin
darlingserver_call_sigprocess_legacy
darlingserver_call_refused_pending
darlingserver_call_body_validation
darlingserver_arg_parse
darlingserver_process_fork_architecture
darlingserver_process_state
darlingserver_prefix_preinit
darlingserver_launchd_handshake
darlingserver_guest_core_limit
darlingserver_thread_discovery
darlingserver_microthread_migration
darlingserver_process_maps
darlingserver_pthread_cancel
darlingserver_exception_codes
darlingserver_rpc_reply_fd
adhoc_sign_fixtures
adhoc_sign_outputs
adhoc_sign_framework
adhoc_sign_installed
texturecodec_astc_block
texturecodec_astc_decode
texturecodec_astc_endpoint
texturecodec_astc_file
texturecodec_astc_image
texturecodec_astc_ise
texturecodec_astc_partition
texturecodec_fuzz
texturecodec_vectors
shellspawn_fds
shellspawn_shell
od_passwd_file
launcher_ids
launcher_env
launcher_locale
launcher_hostlink
launcher_pulse
launcher_path
launcher_openargs
launcher_tmp
launcher_mode
launcher_rootless_ns
launcher_prefix
launcher_server
launcher_prefix_state
launcher_profile_prefix
binfmt_host_config
darling_binfmt_helper
darling_binfmt_launcher_env
launcher_missing_init
launcher_stale_init_pid
shellspawn_accept
shellspawn_identity
prefsd_validate
shellspawn_forwarded_signals
mldr_socket_bitmap
mldr_native_fork
mldr_image_protection
mldr_interpreter_path
mldr_fat_slice
mldr_thread_stack
mldr_commpage
mldr_tsd_rewrite
mldr_segment_mapping
mldr_cpu_caps_x86
mldr_sockpath_missing
mldr_sockpath_empty
mldr_sockpath_set
mldr_layout_retry
mldr_exec_policy
darling_desktop
xnu_vchroot_paths
xnu_ownership_inputs
xnu_getattrlist_basic_metadata
xnu_credential_client
xnu_supplementary_groups_client
libtrace_host_decode
libtrace_host_compose
libtrace_host_os_log_create
libm_signbit_header
dyld_host_tests
""".split())

# Preserve the earlier 128-case baseline above as historical evidence. These
# new component controls must also run for candidates built after recovery.
COMPONENT_HOST_CASES = (
    "darlingserver_filesystem_object",
    "darlingserver_filesystem_capabilities",
    "darlingserver_process_info",
    "darlingserver_exec_attempts",
    "darlingserver_monitor_registration",
    "darlingserver_vchroot_publication",
    "xnu_process_info_credentials",
    "libinfo_reentrant_storage",
    "libinfo_cold_initialization",
    "darlingserver_fork_completion",
    "darlingserver_readable_object",
    "darlingserver_exec_protocol_transport",
    "darlingserver_startup_directories",
    "darlingserver_kqchan_ordering",
    "guest_metadata_declarations",
    "framework_resource_metadata",
    "installed_library_metadata",
    "guest_cctools_metadata",
    "guest_runtime_support_metadata",
    "guest_resource_metadata",
    "framework_install_ownership",
    "setcap_installation_staging",
    "darlingserver_guest_metadata",
    "mldr_exec_transition",
    "mldr_xnu_exec_transition",
    "xnu_vchroot_object_metadata",
    "xnu_shared_path_operations",
    "xnu_metadata_mutations",
    "darlingserver_registry",
    "guest_metadata_payloads",
    "direct_uninstall",
    "darlingserver_workqueue_prepared",
    "darlingserver_kernel_cleanup",
    "darlingserver_thread_registration",
    "darlingserver_credential_pairs",
    "darlingserver_credential_transition", "darlingserver_exec_retirement",
    "darlingserver_recorded_stat_projection", "darlingserver_executable_preparation",
    "darlingserver_kernel_async",
    "darlingserver_stack_pool",
    "darlingserver_ordinary_lifetime",
    "darlingserver_ordinary_lifetime_scheduler",
    "darlingserver_impersonation_admission",
    "darlingserver_machport_admission",
    "darlingserver_filesystem_records",
    "darlingserver_filesystem_account",
    "darlingserver_filesystem_authority",
    "darlingserver_filesystem_path_bound",
    "darlingserver_filesystem_path_context",
    "darlingserver_filesystem_path_resolver",
    "darlingserver_filesystem_identity_profile",
    "darlingserver_filesystem_path_mutations",
    "darlingserver_process_filesystem",
    "darlingserver_open_file_description",
    "darlingserver_image_generation_authority",
    "xnu_vchroot_ancestor_resolution",
    "xnu_credential_pairs_client",
    "package_metadata",
    "package_metadata_triggers",
    "image_generation_publisher",
    "complete_image_envelope",
    "native_image_publication_control",
)
# The pinned Arm astcenc migration retired four private decoder-internal
# test targets. Keep the historical baseline intact for audit, but qualify
# its replacement through the live public decode/file/image, fuzz and
# reference-vector targets. The default vector suite requires all 104 files,
# including varied endpoints, partition counts and trit/quint/bit encodings.
# See src/libtexturecodec/tests/{vectors,vectors-random}/README.md.
ASTC_RETIRED_INTERNAL_CASES = frozenset((
    "texturecodec_astc_block",
    "texturecodec_astc_endpoint",
    "texturecodec_astc_ise",
    "texturecodec_astc_partition",
))
ASTC_PUBLIC_CASES = (
    "texturecodec_astc_decode", "texturecodec_astc_file",
    "texturecodec_astc_image", "texturecodec_fuzz", "texturecodec_vectors",
)
REQUIRED_HOST_CASES = tuple(name for name in BASELINE_HOST_CASES
                           if name not in ASTC_RETIRED_INTERNAL_CASES) + COMPONENT_HOST_CASES
assert set(ASTC_PUBLIC_CASES).issubset(REQUIRED_HOST_CASES)

# Both installation layouts must exercise every registered recipe control and
# the actual pinned-source input/build cases. A matching count is insufficient.
SUDO_RECIPE_CASES = tuple("""
upstream_sudo_manifest
upstream_sudo_contract_runner
upstream_sudo_acceptance_ledger
upstream_sudo_policy_runner
upstream_sudo_delivery
upstream_sudo_delivery_transaction
upstream_sudo_delivery_runtime
upstream_sudo_pam_runner
upstream_sudo_od_account_backend
upstream_sudo_pam_control_initialization
upstream_sudo_pam_control_conversation
upstream_sudo_pam_control_authentication
upstream_sudo_pam_control_account
upstream_sudo_pam_control_credentials
upstream_sudo_pam_control_session
upstream_sudo_pam_control_entry
upstream_sudo_pam_control_inputs
upstream_sudo_pam_accounts
upstream_sudo_pam_install
upstream_sudo_pam_inputs
upstream_sudo_production_pam
upstream_sudo_package_producer
upstream_sudo_package_artifacts
upstream_sudo_package_baseline
upstream_sudo_package_isolation
upstream_sudo_package_lifecycle
upstream_sudo_account_contracts
upstream_sudo_saved_id_review
upstream_sudo_saved_id_decision
upstream_sudo_saved_id_fixture
upstream_sudo_authenticated_policy
upstream_sudo_authentication
upstream_sudo_command_runner
upstream_sudo_credential_completion
upstream_sudo_credential_boundaries
upstream_sudo_ownership_persistence
upstream_sudo_lifecycle
upstream_sudo_direct_runner
upstream_sudo_syntax_darling-clang
upstream_sudo_syntax_configure-sudo.sh
upstream_sudo_syntax_build-and-stage.sh
upstream_sudo_syntax_prepare-libressl-prefix.sh
upstream_sudo_inputs
upstream_sudo_build
""".split())

POLICY_CASES = tuple("guest-sudo-policy." + case for case in (
    "direct-root", "valid-policy", "invalid-policy", "wrong-owner", "wrong-mode",
    "deny-command", "deny-argument", "deny-runas-user", "deny-runas-group", "list-allowed", "list-denied"))
COMMAND_CASES = tuple("guest-sudo-command." + case for case in (
    "argv", "environment", "pipe", "pty", "exit", "signal", "signal-pty"))
AUTHENTICATION_CASES = tuple("guest-sudo-auth." + case for case in (
    "correct-password", "wrong-password", "unknown-account", "locked-account", "session-close"))
PAM_CASES = ("guest-pam.password-lifecycle",)
ACCOUNT_CASES = tuple("guest-accounts." + case for case in (
    "lookup", "groups", "opendirectory", "pam-same-user", "pam-denied-shell", "pam-unknown",
    "reentrant-concurrent", "reentrant-buffers"))
ACCOUNT_IMAGE = "/opt/darling-account-contracts/account-contract"
DELIVERY_SCENARIOS = ("fresh", "existing", "restarted")
DELIVERY_CONTRACT_CASES = POLICY_CASES + COMMAND_CASES + PAM_CASES + AUTHENTICATION_CASES
DELIVERY_SUMMARY_CASES = tuple("guest-delivery." + name for name in (
    "fresh", "upgrade", "persistence", "rollback", "policy", "authentication", "commands"))
DELIVERY_CASES = DELIVERY_SUMMARY_CASES + tuple(
    "guest-delivery." + scenario + "." + name
    for scenario in DELIVERY_SCENARIOS for name in DELIVERY_CONTRACT_CASES)

# Each tuple is (label, milestone, status files, JUnit file, required cases,
# minimum count). The remaining interfaces describe evidence that is still
# required; an unwired project remains NOT RUN, never a successful placeholder.
REQUIREMENTS = (
    ("Complete CLI and host regressions", 6, ("build-integration", "darling-ctest"),
        "results/darling-ctest.xml", REQUIRED_HOST_CASES, len(REQUIRED_HOST_CASES)),
    ("Unchanged sudo build", 3, ("sudo-recipe-ctest",),
        "results/sudo-recipe-ctest.xml", SUDO_RECIPE_CASES, len(SUDO_RECIPE_CASES)),
    ("Ordinary IPC", 2, ("ordinary-ipc",),
        "privilege-contracts/results/ordinary-ipc.xml",
        ("guest-ipc.payload-trailers-timeouts", "guest-ipc.cross-process",
         "guest-ipc.port-sets", "guest-ipc.out-of-line"), 4),
    ("File attribute formats", 2, ("attributes",),
        "privilege-contracts/results/attributes.xml", ("guest-attributes.basic-metadata",), 1),
    ("Supplementary groups", 2, ("groups",),
        "privilege-contracts/results/groups.xml",
        tuple("guest-groups." + lane for lane in ("normal", "setuid", "setgid", "setid")), 4),
    ("File object contracts", 2, ("file-identity",),
        "privilege-contracts/results/file-identity.xml", ("guest-files.object-lifecycle",), 1),
    ("Independent set-ID and access", 2, ("guest-privileges",),
        "privilege-contracts/results/ctest.xml",
        tuple("guest-privileges." + lane for lane in ("normal", "setuid", "setgid", "setid")), 4),
    ("Documented paired IDs", 2, ("credential-pairs",),
        "privilege-contracts/results/credential-pairs.xml", ("guest-credentials.pairs",), 1),
    ("Independent guest run completion", 2, ("privilege-contracts",),
        "privilege-contracts/results/ordinary-ipc.xml",
        ("guest-ipc.payload-trailers-timeouts", "guest-ipc.cross-process",
         "guest-ipc.port-sets", "guest-ipc.out-of-line"), 4),
    ("Credential visibility, child independence and exec results", 2, ("credential-completion",),
        "privilege-contracts/results/credential-completion.xml",
        ("guest-credentials.concurrent", "guest-credentials.fork-activation",
         "guest-credentials.exec-transitions"), 3),
    ("Credential fork and exec transition boundaries", 2, ("credential-transition-boundaries",),
        "privilege-contracts/results/credential-transition-boundaries.xml",
        ("guest-credentials.fork-boundary-snapshot", "guest-credentials.exec-transaction-boundary"), 2),
    ("Reviewed saved-ID transition rules", 2, ("credential-saved-ids", "credential-saved-id-decision"),
        "privilege-contracts/results/credential-saved-ids.xml",
        ("guest-credentials.saved-ids",), 1),
    ("Persistent ownership and copy-up", 2, ("ownership-persistence",),
        "privilege-contracts/results/ownership-persistence.xml",
        ("guest-files.persistence", "guest-files.copy-up", "guest-files.copy-up-links"), 3),
    ("Direct sudo and policy", 3, ("direct-policy", "direct-runtime", "pam-inputs"),
        "policy-contracts/results/ctest.xml",
        tuple("guest-sudo-policy." + case for case in ("direct-root", "valid-policy",
            "invalid-policy", "wrong-owner", "wrong-mode", "deny-command", "deny-argument",
            "deny-runas-user", "deny-runas-group", "list-allowed", "list-denied")), 11),
    ("Active policy rejection", 3, ("direct-active-policy",),
        "active-policy/results/ctest.xml",
        tuple("guest-sudo-policy.active-" + case for case in
              ("wrong-owner", "wrong-mode", "invalid-policy")), 3),
    ("Ordinary account, directory and PAM account checks", 4,
        ("account-contracts", "pam-inputs", "direct-runtime"),
        "account-contracts/results/ctest.xml", ACCOUNT_CASES, len(ACCOUNT_CASES)),
    ("Real PAM and account/session", 4, ("pam-contracts", "pam-inputs", "pam-guest-metadata", "direct-runtime"),
        "pam-contracts/results/ctest.xml", ("guest-pam.entry", "guest-pam.password-pair", "guest-pam.password-lifecycle"), 3),
    ("Sudo authentication and account rejection", 4, ("sudo-authentication", "pam-inputs", "pam-guest-metadata", "direct-runtime"),
        "pam-contracts/results/sudo-authentication.xml",
        tuple("guest-sudo-auth." + case for case in
              ("correct-password", "wrong-password", "unknown-account", "locked-account", "session-close")), 5),
    ("Arguments, environment, PTY, signals, status", 4, ("command-contracts", "direct-runtime", "pam-inputs"),
        "command-contracts/results/ctest.xml",
        tuple("guest-sudo-command." + case for case in
              ("argv", "environment", "pipe", "pty", "exit", "signal", "signal-pty")), 7),
    ("System layout build", 5, ("system-layout",),
        "system-layout/results/ctest.xml", SUDO_RECIPE_CASES, len(SUDO_RECIPE_CASES)),
    ("Package inventory and file rehearsal", 5, ("delivery-inventory", "delivery-files"),
        "system-layout/results/ctest.xml", SUDO_RECIPE_CASES, len(SUDO_RECIPE_CASES)),
    ("Normal-path fresh/upgrade/persistence/rollback", 5, ("delivery-runtime", "delivery-restoration"),
        "delivery-runtime/results/ctest.xml", DELIVERY_CASES, len(DELIVERY_CASES)),
    ("Package-manager install, upgrade and removal", 5, ("package-lifecycle",),
        "delivery-runtime/results/package-lifecycle.xml",
        ("guest-packages.install", "guest-packages.upgrade", "guest-packages.remove", "guest-packages.rollback"), 4),
    ("Prefix lifecycle and shutdown", 1, ("lifecycle",),
        "lifecycle/results/ctest.xml", ("guest-lifecycle.fresh", "guest-lifecycle.existing",
        "guest-lifecycle.shutdown", "guest-lifecycle.no-survivors"), 4),
)

PHASE_FOR_STATUS = {
    "build-integration": "build", "darling-ctest": "build", "sudo-recipe-ctest": "build",
    "ordinary-ipc": "primitives", "attributes": "primitives", "groups": "primitives",
    "file-identity": "primitives", "guest-privileges": "primitives",
    "credential-pairs": "primitives", "privilege-contracts": "primitives",
    "credential-completion": "primitives", "credential-saved-ids": "primitives",
    "credential-saved-id-decision": "primitives",
    "credential-transition-boundaries": "primitives",
    "ownership-persistence": "primitives",
    "lifecycle": "primitives", "direct-policy": "direct", "direct-runtime": "direct",
    "command-contracts": "direct", "pam-contracts": "direct", "sudo-authentication": "direct",
    "account-contracts": "direct",
    "pam-inputs": "direct", "pam-guest-metadata": "direct",
    "direct-active-policy": "active-policy", "system-layout": "system",
    "delivery-inventory": "system", "delivery-files": "system",
    "delivery-runtime": "delivery-runtime", "delivery-restoration": "delivery-runtime",
    "package-lifecycle": "packages",
}
SERVER_CACHE = "darling-build/CMakeCache.txt"
PHASE_EXTRA_OUTPUTS = {
    "build": (SERVER_CACHE, "runtime-inputs.json", "results/runtime-inputs.sha256",
        "sudo-build/build-configuration.json", "sudo-build/input-manifest.json",
        "sudo-build/config.h", "sudo-build/signing-manifest.json"),
    "system": ("logs/delivery-inventory.json", "logs/delivery-files.json",
        "sudo-system-build/build-configuration.json", "sudo-system-build/input-manifest.json",
        "sudo-system-build/config.h", "sudo-system-build/signing-manifest.json",
        "sudo-system-build/pam-policy.json"),
    "primitives": ("privilege-contracts/results/probes.sha256",
        "results/lifecycle-build.status", "lifecycle/results/observations.json",
        "privilege-contracts/logs/lifecycle-build.log", "privilege-contracts/logs/lifecycle.log") + tuple(
            "lifecycle/logs/" + stage + ".log" for stage in (
                "initial-stopped", "fresh", "fresh-mode", "fresh-shutdown", "fresh-stopped",
                "existing", "existing-mode", "existing-shutdown", "existing-stopped",
                "cleanup-shutdown", "cleanup-stopped")) + (
        # Partial fork-only observations never fill the required two-case
        # transition-boundary status/JUnit interface above.
        "results/credential-fork-boundary-build.status",
        "results/credential-fork-boundary.status",
        "privilege-contracts/results/credential-fork-boundary.json",
        "privilege-contracts/results/credential-fork-boundary.xml",
        # Only a read-only observation; never a substitute for execution.
        "privilege-contracts/results/credential-entry-paths.txt",
        "privilege-contracts/logs/credential-entry-stat.log",
        "privilege-contracts/logs/credential-entry-stat-stderr.log",
        "privilege-contracts/results/credential-entry-metadata.json",
        "privilege-contracts/logs/credential-fork-boundary.log",
        "privilege-contracts/results/credential-saved-id-review.json",
        "results/credential-saved-id-review.status",
        "privilege-contracts/results/credential-saved-id-decision.json",
        "results/credential-saved-ids-build.status",
        "privilege-contracts/results/credential-saved-ids-before.json",
        "privilege-contracts/results/credential-saved-ids-after.json",
        "privilege-contracts/results/ownership-lower-before.json",
        "privilege-contracts/results/ownership-mode-selection.json",
        "privilege-contracts/results/ownership-backing-prepared.json",
        "privilege-contracts/results/ownership-backing-verified.json",
        "privilege-contracts/results/ownership-links-lower-before.json",
        "privilege-contracts/results/ownership-links-selection.json",
        "privilege-contracts/results/ownership-links-backing-prepared.json",
        "privilege-contracts/results/ownership-links-backing-verified.json",
        "privilege-contracts/results/ownership-mount-startup.json",
        "privilege-contracts/results/ownership-mount-restarted.json",
        "privilege-contracts/logs/ownership-mount-startup.log",
        "privilege-contracts/logs/ownership-mount-restarted.log",
        "privilege-contracts/logs/ownership-mount-startup-producer.log",
        "privilege-contracts/logs/ownership-mount-restarted-producer.log") + tuple(
            "results/ownership-" + name + ".status" for name in (
                "build", "stop-initialized", "mode-selection", "mode-startup",
                "prepare-persistence", "prepare-copy-up", "stop-prepared", "backing-prepared",
                "restart", "configure", "ctest", "stop-verified", "backing-verified",
                "links-selection", "prepare-copy-up-links", "links-backing-prepared", "links-backing-verified",
                "mount-startup", "mount-restarted")),
    "direct": ("direct-contracts/account-stage/manifest.json",
        "direct-contracts/auth-policy/manifest.json",
        "results/account-fixture-build.status",
        "results/direct-startup-initialize.status", "results/direct-startup-unmodified.status",
        "results/direct-startup-direct.status", "results/direct-startup-authenticated.status",
        "direct-contracts/logs/pam-account-native-metadata.json",
        "direct-contracts/results/pam-inputs-before.json",
        "direct-contracts/results/pam-inputs-after.json",
        "direct-contracts/results/pam-metadata-paths.txt",
        "direct-contracts/results/pam-metadata-expected.txt",
        "direct-contracts/logs/pam-metadata.log",
        "direct-contracts/logs/pam-metadata-stderr.log",
        "results/pam-installed-descriptor-metadata.status",
        "direct-contracts/logs/pam-installed-descriptor-metadata.log",
        "results/pam-backing.status", "results/pam-mounted-declaration.status",
        "results/pam-writable-identity.status",
        "results/pam-writable-store-write.status", "results/pam-writable-store-resume.status",
        "results/pam-writable-stat.status", "direct-contracts/logs/pam-writable-stat.log",
        "results/pam-writable-publication.status", "direct-contracts/logs/pam-writable-publication.log",
        "results/pam-published-store-write.status", "results/pam-published-store-resume.status",
        "direct-contracts/logs/pam-backing.log",
        "direct-contracts/logs/pam-mounted-declaration.log",
        "results/pam-mounted-declaration-restart.status",
        "direct-contracts/logs/pam-mounted-declaration-restart-native.log",
        "direct-contracts/logs/pam-mounted-declaration-restart.log",
        "results/pam-stopped-home-scope.status",
        "results/pam-mounted-home-scope-initial.status", "results/pam-mounted-home-scope-restart.status",
        "direct-contracts/logs/pam-stopped-home-prepare.log",
        "direct-contracts/logs/pam-writable-store.log"),
    "active-policy": (),
    "delivery-runtime": ("delivery-runtime/results/prerequisites.json",
        "delivery-runtime/policy-fixtures/manifest.json",
        "delivery-runtime/results/events.json", "delivery-runtime/results/report.json",
        "delivery-runtime/results/system-before.json", "delivery-runtime/results/system-installed.json",
        "delivery-runtime/results/system-restored.json",
        "delivery-runtime/results/existing-configuration-before.json",
        "delivery-runtime/results/existing-configuration-upgraded.json",
        "delivery-runtime/results/existing-configuration-restored.json") + tuple(
            "delivery-runtime/results/" + name + ".txt" for name in (
                "existing-state-before", "existing-state-upgraded", "existing-state-restarted",
                "existing-state-restored", "fresh-state-before", "fresh-state-after")) + tuple(
            "delivery-runtime/prefixes/" + prefix + "/" + name
            for prefix in ("fresh", "existing")
            for name in ("account-stage/manifest.json", "auth-policy/manifest.json")) + tuple(
            "delivery-runtime/" + scenario + "/results/" + name
            for scenario in DELIVERY_SCENARIOS
            for name in ("base.xml", "authentication.xml", "base-inputs-before.json", "base-inputs-after.json",
                         "auth-inputs-before.json", "auth-inputs-after.json", "metadata-expected.txt",
                         "base-metadata.txt", "auth-metadata.txt")),
    # Artifact preparation is a separate invocation. It cannot fill or seal the
    # later package-manager lifecycle phase, and adds no circular prerequisite.
    "package-artifacts": ("results/package-artifacts.status",
        "package-artifacts/results/prerequisites.json",
        "package-artifacts/results/report.json", "package-artifacts/results/archives.json"),
    "packages": (),
}


def expected_outputs(phase):
    result = set(PHASE_EXTRA_OUTPUTS[phase])
    for requirement in REQUIREMENTS:
        statuses, junit = requirement[2:4]
        if PHASE_FOR_STATUS[statuses[0]] == phase:
            result.update("results/" + name + ".status" for name in statuses)
            result.add(junit)
    return sorted(result)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output_digest(work, relative):
    """Hash a regular in-work result, rejecting aliases to previous evidence."""
    path = work / relative
    for component in (path, *path.parents):
        if component == work:
            break
        if component.is_symlink():
            raise ValueError("Result path is a symlink: " + relative)
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError("Result path is not a regular file: " + relative)
    return digest(path)


def phase_record_path(phase, started=False):
    return "results/phases/" + phase + (".started.json" if started else ".json")


def inspect_phase(work, phase, source_sha, run_id, runtime_digest):
    relative = phase_record_path(phase)
    start_relative = phase_record_path(phase, started=True)
    try:
        if output_digest(work, relative) is None:
            if output_digest(work, start_relative) is not None:
                raise ValueError("Phase started but has no completed seal")
            return {"status": "not_run", "reason": "Phase was not invoked"}
        seal = json.loads((work / relative).read_text())
        start_hash = output_digest(work, start_relative)
        if start_hash is None or start_hash != seal.get("started_sha256"):
            raise ValueError("Phase start record differs from the sealed invocation")
        start = json.loads((work / start_relative).read_text())
        identity = {"format": 1, "phase": phase, "source": source_sha, "run_id": run_id}
        if any(seal.get(key) != value or start.get(key) != value for key, value in identity.items()):
            raise ValueError("Phase belongs to another candidate, run/attempt, or schema")
        if (not isinstance(seal.get("invocation"), str) or
                not re.fullmatch(r"[0-9a-f]{32}", seal["invocation"]) or
                start.get("invocation") != seal["invocation"] or
                start.get("command_sha256") != seal.get("command_sha256")):
            raise ValueError("Phase invocation identity is incomplete or changed")
        status = seal.get("command_status")
        if (seal.get("completed") is not True or type(status) is not int or
                not 0 <= status < 124 or seal.get("problems") != []):
            raise ValueError("Phase did not finish normally")
        if not runtime_digest or seal.get("runtime_after") != runtime_digest:
            raise ValueError("Phase used a different source/runtime receipt")
        before = None if phase == "build" else runtime_digest
        if seal.get("runtime_before") != before or start.get("runtime_before") != before:
            raise ValueError("Source/runtime receipt changed during the phase")
        if (seal.get("verified_runtime_before") != before or
                start.get("verified_runtime_before") != before or
                seal.get("verified_runtime_after") != runtime_digest):
            raise ValueError("Phase lacks matching live source/runtime verification")
        outputs = seal.get("outputs")
        if not isinstance(outputs, dict) or set(outputs) != set(expected_outputs(phase)):
            raise ValueError("Phase output inventory is incomplete or differs from this candidate")
        for name, expected in outputs.items():
            if expected is not None and (not isinstance(expected, str) or
                                        not re.fullmatch(r"[0-9a-f]{64}", expected)):
                raise ValueError("Invalid sealed output digest: " + name)
            if output_digest(work, name) != expected:
                raise ValueError("Phase output changed or appeared after completion: " + name)
        return {"status": "passed", "sha256": digest(work / relative),
                "command_status": status, "invocation": seal["invocation"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"status": "failed", "reason": str(error)}


def junit_cases(root):
    """Read JUnit structure and counters without losing suite-level failures."""
    problems = []
    if root.tag not in ("testsuite", "testsuites"):
        return [], ["unrecognized JUnit root: " + root.tag]

    def walk(element):
        cases = []
        for child in element:
            if child.tag == "testsuite" or (child.tag == "testsuites" and element.tag == "testsuites"):
                cases.extend(walk(child))
            elif child.tag == "testcase" and element.tag == "testsuite":
                cases.append(child)
            elif child.tag in ("properties", "system-out", "system-err"):
                if child.findall(".//testcase") or child.findall(".//testsuite"):
                    problems.append("test cases hidden inside JUnit metadata")
            else:
                problems.append("unexpected JUnit suite element: " + child.tag)
        for attribute in ("tests", "failures", "errors", "skipped", "disabled"):
            value = element.get(attribute)
            if value is None:
                continue
            if not re.fullmatch(r"[0-9]+", value):
                problems.append("invalid JUnit counter: " + attribute)
            elif attribute == "tests":
                if int(value) != len(cases):
                    problems.append(f"JUnit tests counter is {value}, found {len(cases)} cases")
            elif int(value) != 0:
                problems.append("nonzero JUnit suite counter: " + attribute + "=" + value)
        return cases

    return walk(root), problems


def source_receipt(work, source_sha):
    path = work / "runtime-inputs.json"
    expected_digest = work / "results/runtime-inputs.sha256"
    try:
        receipt = json.loads(path.read_text())
        checksum = digest(path)
        if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
            raise ValueError("expected source must be a full commit SHA")
        if receipt["format"] != 1 or receipt["darling"]["commit"] != source_sha:
            raise ValueError("runtime receipt does not identify this candidate")
        if receipt["sudo"]["commit"] != SUDO_COMMIT:
            raise ValueError("upstream sudo revision differs from the pinned source")
        if expected_digest.read_text().split()[0] != checksum:
            raise ValueError("runtime receipt differs from the build checksum")
        revisions = receipt["darling"]["submodules"]
        files = receipt["runtime"]["files"]
        required = {"src/external/darlingserver", "src/external/xnu",
                    "src/external/libc", "src/external/libutil"}
        if not isinstance(revisions, dict) or not required.issubset(revisions):
            raise ValueError("runtime receipt omits a required component revision")
        if any(not re.fullmatch(r"[0-9a-f]{40}", value) for value in revisions.values()):
            raise ValueError("runtime receipt contains an invalid component revision")
        # The build's manifest verifier is the authority for the complete file
        # list; the ledger additionally requires the principal credential paths.
        required_files = {"bin/darling", "bin/darlingserver", "libexec/darling/bin/sh",
            "libexec/darling/usr/lib/dyld", "libexec/darling/usr/lib/libpam.2.dylib",
            "libexec/darling/usr/lib/system/libsystem_kernel.dylib",
            "libexec/darling/usr/lib/system/libsystem_c.dylib"}
        if not isinstance(files, dict) or not required_files.issubset(files):
            raise ValueError("runtime receipt omits a required installed image")
        if any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in files.values()):
            raise ValueError("runtime receipt contains an invalid image checksum")
        return {"status": "passed", "sha256": checksum, "components": revisions}
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        return {"status": "failed", "reason": str(error)}


def inspect_gate(work, requirement):
    label, milestone, statuses, junit, required, minimum = requirement
    result = {"gate": label, "milestone": milestone, "status": "passed",
              "tests": 0, "problems": [], "evidence": {}}
    missing, failed = [], []
    for name in statuses:
        relative = "results/" + name + ".status"
        path = work / relative
        try:
            value = path.read_text().strip()
            result["evidence"][relative] = digest(path)
            if value in ("not-run", "blocked"):
                missing.append(relative + ": " + value)
            elif value != "0":
                failed.append(relative + ": " + value)
        except FileNotFoundError:
            missing.append(relative + ": absent")
        except OSError as error:
            failed.append(relative + ": " + str(error))
    path = work / junit
    try:
        tree = ET.parse(path)
        cases, xml_problems = junit_cases(tree.getroot())
        failed.extend(xml_problems)
        names = [case.get("name", "") for case in cases]
        result["tests"] = len(cases)
        result["skipped"] = sum(case.find("skipped") is not None or
            case.get("status", "").lower() in ("notrun", "disabled", "skipped") for case in cases)
        result["evidence"][junit] = digest(path)
        if len(cases) < minimum:
            failed.append(f"incomplete suite: {len(cases)} cases, at least {minimum} required")
        duplicates = [name for name, count in Counter(names).items() if count != 1]
        if duplicates or "" in names:
            failed.append("missing or duplicate testcase names")
        absent = sorted(set(required) - set(names))
        if absent:
            failed.append("missing cases: " + ", ".join(absent))
        for case in cases:
            if (case.find("failure") is not None or case.find("error") is not None or
                    case.find("skipped") is not None or
                    case.get("status", "run").lower() not in ("run", "passed")):
                failed.append("not passed: " + case.get("name", "<unnamed>"))
    except FileNotFoundError:
        missing.append(junit + ": absent")
    except (ET.ParseError, OSError) as error:
        failed.append(junit + ": " + str(error))
    if failed:
        result["status"] = "failed"
    elif missing:
        result["status"] = "not_run"
    result["problems"] = failed + missing
    return result


def saved_id_evidence(work, source_sha, runtime_receipt):
    """Require approved source inputs and an unchanged installed probe.

    The separate guest status/XML remains mandatory. These receipts cannot
    themselves establish that a public credential call executed or succeeded.
    """
    prefix = 'privilege-contracts/results/'
    names = [prefix + 'credential-saved-id-decision.json',
             prefix + 'credential-saved-ids-before.json', prefix + 'credential-saved-ids-after.json',
             prefix + 'credential-saved-id-review.json', prefix + 'probes.sha256',
             'results/credential-saved-id-review.status', 'results/credential-saved-ids-build.status']
    checksums = {name: output_digest(work, name) for name in names}
    if any(value is None for value in checksums.values()):
        raise ValueError('Saved-ID evidence lacks its decision, history or before/after probe inputs')
    if ((work / names[-2]).read_text().strip() != '2' or
            (work / names[-1]).read_text().strip() != '0'):
        raise ValueError('Saved-ID history verification or probe build did not complete')
    directory = Path(__file__).with_name('credential-saved-ids')
    approved_path = directory / 'development-decision.json'
    approved = json.loads(approved_path.read_text())
    historical_path = directory.parent / 'credential-pairs/saved-id-review.json'
    historical_source = json.loads(historical_path.read_text())
    native = {key: historical_source['native_observation'][key] for key in
              ('source_sha', 'run_id', 'job_id', 'decoded_log_sha256', 'fixture_sha256')}
    decision = json.loads((work / names[0]).read_text())
    expected_heads = {name: runtime_receipt.get('components', {}).get(name)
                      for name in ('src/external/darlingserver', 'src/external/xnu')}
    if (not isinstance(decision, dict) or decision.get('format') != 1 or
            decision.get('kind') != 'paired-id-development-decision' or
            decision.get('source_sha') != source_sha or
            decision.get('review_status') != 'approved-development' or
            decision.get('development_rule_approved') is not True or
            decision.get('runtime_qualified') is not False or decision.get('native_target_qualified') is not False or
            decision.get('decision_sha256') != digest(approved_path) or
            decision.get('bound_sources') != approved.get('bound_sources') or
            decision.get('component_bound_sources') != approved.get('component_bound_sources') or
            decision.get('component_heads') != expected_heads or any(value is None for value in expected_heads.values()) or
            decision.get('historical_review_sha256') != approved.get('historical_review_sha256') or
            decision.get('historical_review_sha256') != digest(historical_path) or
            decision.get('native_evidence') != native or
            decision.get('required_guest_test') != 'guest-credentials.saved-ids' or
            decision.get('required_gate') != 'Reviewed saved-ID transition rules'):
        raise ValueError('Saved-ID development decision differs from the source/runtime cohort')
    historical = json.loads((work / names[3]).read_text())
    if (not isinstance(historical, dict) or historical.get('source_sha') != source_sha or
            historical.get('kind') != 'paired-id-review' or historical.get('review_status') != 'unresolved' or
            historical.get('review_qualified') is not False or historical.get('runtime_qualified') is not False or
            historical.get('review_ledger_sha256') != decision['historical_review_sha256'] or
            historical.get('native_evidence') != decision.get('native_evidence')):
        raise ValueError('Saved-ID development must preserve the bounded historical observation record')
    before = json.loads((work / names[1]).read_text())
    after = json.loads((work / names[2]).read_text())
    image = '/opt/darling-privilege-contracts/credential-saved-ids'
    built = str(work / 'privilege-contracts/bin/credential-saved-ids')
    if (not isinstance(before, dict) or before != after or before.get('format') != 1 or
            before.get('kind') != 'saved-id-probe-inputs' or before.get('source_sha') != source_sha or
            before.get('runtime_inputs_sha256') != runtime_receipt.get('sha256') or
            before.get('decision_receipt_sha256') != checksums[names[0]] or
            before.get('guest_image') != image or before.get('built_path') != built or
            before.get('installed_path') != '/usr/libexec/darling' + image or
            before.get('guest_executed') is not False or before.get('runtime_qualified') is not False or
            not isinstance(before.get('image_sha256'), str) or
            not re.fullmatch('[a-f0-9]{64}', before['image_sha256'])):
        raise ValueError('Saved-ID probe inputs changed or belong to another source/runtime cohort')
    identities = [before.get(name) for name in ('built_identity', 'installed_identity')]
    fields = {'dev', 'ino', 'mode', 'uid', 'gid', 'size', 'mtime_ns', 'ctime_ns'}
    if any(not isinstance(value, dict) or set(value) != fields or
           any(type(number) is not int or number < 0 for number in value.values()) or
           not stat.S_ISREG(value['mode']) or not 4 <= value['size'] <= 32 * 1024 * 1024
           for value in identities):
        raise ValueError('Saved-ID probe input identity is incomplete or nonregular')
    original, installed = identities
    if ((installed['uid'], installed['gid'], stat.S_IMODE(installed['mode'])) != (0, 0, 0o6755) or
            original['size'] != installed['size'] or
            (original['dev'], original['ino']) == (installed['dev'], installed['ino'])):
        raise ValueError('Saved-ID installed probe lacks distinct protected backing')
    if (work / names[4]).read_text().splitlines().count(before['image_sha256'] + '  ' + built) != 1:
        raise ValueError('Saved-ID probe hash is absent or duplicated in the signed build inventory')
    return checksums


def pam_input_evidence(work, source_sha, runtime_digest):
    """A zero checker status also needs its matching sealed before/after data.

    The input checker owns dependency/file validation. The ledger requires its
    actual output, equality and cohort binding instead of trusting status alone.
    """
    before = "direct-contracts/results/pam-inputs-before.json"
    after = "direct-contracts/results/pam-inputs-after.json"
    stage = "direct-contracts/account-stage/manifest.json"
    checksums = {name: output_digest(work, name) for name in (before, after, stage)}
    if any(value is None for value in checksums.values()):
        raise ValueError("PAM input verification lacks before/after or account-stage evidence")
    first = json.loads((work / before).read_text())
    last = json.loads((work / after).read_text())
    if (not isinstance(first, dict) or first != last or first.get("format") != 1 or
            first.get("kind") != "installed-pam-inputs" or first.get("source_sha") != source_sha or
            first.get("runtime_inputs_sha256") != runtime_digest or
            first.get("account_stage_manifest_sha256") != checksums[stage] or
            not first.get("signed_images") or not first.get("services") or not first.get("modules")):
        raise ValueError("PAM input receipts are incomplete, changed or belong to another cohort")
    return checksums


def guest_stat_evidence(work):
    """Compare the sealed direct guest output with the validated fixture selection."""
    stage = 'direct-contracts/account-stage/manifest.json'
    paths = 'direct-contracts/results/pam-metadata-paths.txt'
    expected = 'direct-contracts/results/pam-metadata-expected.txt'
    observed = 'direct-contracts/logs/pam-metadata.log'
    checksums = {name: output_digest(work, name) for name in (stage, paths, expected, observed)}
    if None in checksums.values():
        raise ValueError('Missing direct guest stat evidence')
    spec = importlib.util.spec_from_file_location('guest_stat_inputs', Path(__file__).with_name('pam_fixture_metadata.py'))
    metadata = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(metadata)
    manifest = json.loads((work / stage).read_text())
    names, text = metadata.direct_stat_request(manifest)
    if (work / paths).read_bytes() != ('\n'.join(names) + '\n').encode():
        raise ValueError('Guest stat paths differ from the account stage')
    wanted = text.encode()
    if (work / expected).read_bytes() != wanted:
        raise ValueError('Guest stat expectations differ from the account stage')
    actual = (work / observed).read_bytes()
    if actual != wanted:
        message = 'Guest account metadata: ' + '; '.join(metadata.metadata_differences(wanted, actual))
        # The stopped-prefix installation receipt describes native owners only.
        # Correlate the independent read-only guest observation on failure.
        # This never changes the result or supplies missing guest evidence.
        try:
            native = json.loads((work / 'direct-contracts/logs/pam-account-native-metadata.json').read_text())
            correlation = metadata.native_owner_correlation(wanted, actual, native)
            if correlation is not None and correlation[0]:
                mismatched, matched = correlation
                message += f'; {matched}/{mismatched} guest owner mismatches match installed native owners'
        except (OSError, ValueError, TypeError):
            pass
        raise ValueError(message)
    return checksums


def account_input_evidence(work):
    """Bind ordinary account results to the real fixture and its dependencies.

    These assertions supplement the shared before/after input validation. They
    do not require privileged metadata or qualify password/session behavior.
    """
    inputs = json.loads((work / "direct-contracts/results/pam-inputs-before.json").read_text())
    entries = inputs.get("entry_images")
    modules = inputs.get("modules")
    image = modules.get(ACCOUNT_IMAGE) if isinstance(modules, dict) else None
    if (not isinstance(entries, list) or entries.count(ACCOUNT_IMAGE) != 1 or
            not isinstance(image, dict) or not isinstance(image.get("sha256"), str) or
            not re.fullmatch(r"[0-9a-f]{64}", image["sha256"])):
        raise ValueError("Ordinary account results lack the bound fixture dependency input")
    return {"account_fixture_sha256": image["sha256"]}


def ownership_evidence(work, source_sha, run_id, receipt_hash):
    """Require the actual stopped backing and mode-selection observations."""
    checksums = {}

    def read(name, json_value=True):
        checksum = output_digest(work, name)
        if checksum is None:
            raise ValueError('Ownership evidence is absent: ' + name)
        checksums[name] = checksum
        content = (work / name).read_text()
        return json.loads(content) if json_value else content.strip()

    names = ('build', 'stop-initialized', 'mode-selection', 'mode-startup', 'prepare-persistence',
        'prepare-copy-up', 'stop-prepared', 'backing-prepared', 'restart', 'configure', 'ctest',
        'stop-verified', 'backing-verified', 'links-selection', 'prepare-copy-up-links',
        'links-backing-prepared', 'links-backing-verified', 'mount-startup', 'mount-restarted')
    for name in names:
        if read('results/ownership-' + name + '.status', False) != '0':
            raise ValueError('Ownership execution stage did not pass: ' + name)
    read('privilege-contracts/results/probes.sha256', False)
    root = 'privilege-contracts/results/'
    before = read(root + 'ownership-lower-before.json')
    selected = read(root + 'ownership-mode-selection.json')
    prepared = read(root + 'ownership-backing-prepared.json')
    verified = read(root + 'ownership-backing-verified.json')
    if any(not isinstance(value, dict) for value in (before, selected, prepared, verified)):
        raise ValueError('Single copy-up requires complete receipt records')
    guest = '/opt/darling-ownership-contracts/lower'

    def identity(record):
        fields = ('st_dev', 'st_ino')
        if not isinstance(record, dict) or any(
                type(record.get(key)) is not int or record[key] < 0 for key in fields):
            raise ValueError('Copy-up evidence lacks a native device and inode')
        return tuple(record[key] for key in fields)

    lower = before.get('lower', {})
    lower_id = identity(lower)
    upper = prepared.get('upper_identity')
    upper_id = identity(upper)
    if set(upper) != {'st_dev', 'st_ino'} or upper_id == lower_id:
        raise ValueError('Single copy-up requires a distinct upper object')
    if (before.get('format') != 1 or before.get('runtime') != '/usr/libexec/darling' or
            before.get('guest') != guest or before.get('guest_ownership_qualified') is not False or
            type(lower.get('st_nlink')) is not int or lower['st_nlink'] != 1 or
            lower.get('st_size') != len(b'Darling copy-up lower payload.\n') or
            (lower.get('st_uid'), lower.get('st_gid'), lower.get('st_mode'), lower.get('sha256')) !=
            (0, 0, stat.S_IFREG | 0o666, hashlib.sha256(b'Darling copy-up lower payload.\n').hexdigest())):
        raise ValueError('Ownership lower-object receipt does not describe the required native fixture')
    mode = selected.get('selected_mode')
    wanted_selection = {'format': 1, 'guest': guest, 'prefix': str(work / 'privilege-contracts/prefix'),
        'selected_mode': mode, 'upper_absent_before_preparation': True,
        'lower_snapshot_sha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
        'guest_ownership_qualified': False}
    path = Path(__file__).with_name('ownership-persistence') / 'backing.py'
    spec = importlib.util.spec_from_file_location('ownership_mounted_results', path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    if selected != wanted_selection or mode not in producer.OVERLAY_MODES:
        raise ValueError('Ownership evidence lacks the exact initial overlay selection and upper absence')
    if identity(verified.get('upper_identity')) != upper_id:
        raise ValueError('Single copy-up upper object changed across restart')
    wanted_after = {'format': 1, 'filesystem_mode': mode, 'guest': guest,
        'upper_identity': upper,
        'selection_sha256': hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest(),
        'lower_unchanged': True, 'distinct_upper_present': True,
        'upper_sha256': hashlib.sha256(b'Darling copy-up modified payload.\n').hexdigest(),
        'guest_ownership_qualified': False}
    if prepared != verified or prepared != wanted_after:
        raise ValueError('Ownership backing observations differ, omit copy-up or identify another mode selection')
    links_guest = '/opt/darling-ownership-contracts/links'
    links_before = read(root + 'ownership-links-lower-before.json')
    links_selected = read(root + 'ownership-links-selection.json')
    links_prepared = read(root + 'ownership-links-backing-prepared.json')
    links_verified = read(root + 'ownership-links-backing-verified.json')
    if any(not isinstance(value, dict) for value in (links_before, links_selected, links_prepared, links_verified)):
        raise ValueError('Hard-link evidence must contain complete receipt records')

    def pair(value, second, payload, *, exact_links=True):
        if not isinstance(value, dict) or set(value) != {'source', second}:
            raise ValueError('Hard-link evidence omits one required name')
        first, other = value['source'], value[second]
        fields = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns')
        if (not isinstance(first, dict) or first != other or
                any(type(first.get(field)) is not int or first[field] < 0 for field in fields) or
                not stat.S_ISREG(first['st_mode']) or first['st_nlink'] < 2 or
                (exact_links and first['st_nlink'] != 2) or
                first['st_size'] != len(payload) or first.get('sha256') != hashlib.sha256(payload).hexdigest()):
            raise ValueError('Hard-link evidence describes separate objects or wrong bytes')
        return first

    fixture_root = links_before.get('root')
    directory = links_before.get('directory', {})
    if (not isinstance(fixture_root, dict) or not isinstance(directory, dict) or
            set(fixture_root) != {'st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode'} or
            any(type(v) is not int for v in fixture_root.values()) or
            (fixture_root['st_uid'], fixture_root['st_gid'], fixture_root['st_mode']) !=
            (0, 0, stat.S_IFDIR | 0o755) or fixture_root['st_dev'] != directory.get('st_dev') or
            fixture_root['st_ino'] == directory.get('st_ino')):
        raise ValueError('Missing or invalid copy-up fixture root')
    if (links_before.get('format') != 1 or links_before.get('runtime') != '/usr/libexec/darling' or
            links_before.get('guest') != links_guest or links_before.get('guest_ownership_qualified') is not False or
            (directory.get('st_uid'), directory.get('st_gid'), directory.get('st_mode')) !=
            (0, 0, stat.S_IFDIR | 0o777)):
        raise ValueError('Hard-link lower receipt does not identify the trusted writable-parent fixture')
    lower_pair = pair(links_before.get('lower'), 'alias', b'Darling copy-up lower payload.\n')
    if (lower_pair['st_uid'], lower_pair['st_gid'], lower_pair['st_mode']) != (0, 0, stat.S_IFREG | 0o666):
        raise ValueError('Hard-link lower files lack the original trusted owner/mode')
    wanted_links_selection = {'format': 1, 'guest': links_guest, 'prefix': str(work / 'privilege-contracts/prefix'),
        'selected_mode': mode, 'upper_names_absent_before_preparation': True,
        'lower_snapshot_sha256': hashlib.sha256(json.dumps(links_before, sort_keys=True).encode()).hexdigest(),
        'mode_selection_sha256': hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest(),
        'guest_ownership_qualified': False}
    if links_selected != wanted_links_selection:
        raise ValueError('Hard-link receipts lack the exact initial names and mode selection')
    upper_pairs = []
    for observed in (links_prepared, links_verified):
        upper_pair = pair(observed.get('upper'), 'renamed', b'Darling copy-up modified payload.\n', exact_links=False)
        if identity(upper_pair) == identity(lower_pair):
            raise ValueError('Hard-link upper receipt aliases the lower object')
        wanted_links_after = {'format': 1, 'guest': links_guest, 'filesystem_mode': mode,
            'selection_sha256': hashlib.sha256(json.dumps(links_selected, sort_keys=True).encode()).hexdigest(),
            'lower_unchanged': True, 'distinct_upper_pair_present': True, 'upper': observed['upper'],
            'guest_ownership_qualified': False}
        if observed != wanted_links_after:
            raise ValueError('Hard-link preservation has incomplete backing evidence')
        upper_pairs.append({key: value for key, value in upper_pair.items() if key != 'st_nlink'})
    if len({lower_id, upper_id, identity(lower_pair), identity(upper_pairs[0])}) != 4:
        raise ValueError('Single and linked copy-up fixtures share a backing object')
    if upper_pairs[0] != upper_pairs[1]:
        raise ValueError('The observed upper object changed across restart')
    producer.check_declarations(links_before.get('declarations'))
    checksums.update(producer.verify_mounted(work, source_sha, run_id, receipt_hash, selected))
    return checksums


def delivery_runtime_evidence(work, source_sha, run_id, phases):
    """Recompute the result from its real cases, command logs and receipts."""
    checksums = {}
    for relative in expected_outputs('delivery-runtime'):
        checksum = output_digest(work, relative)
        if checksum is None:
            raise ValueError('Normal-path qualification omits required evidence: ' + relative)
        checksums[relative] = checksum
    path = Path(__file__).with_name('delivery-runtime') / 'results.py'
    spec = importlib.util.spec_from_file_location('normal_path_ledger_results', path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    expected, unused_junit = producer.produce(work, source_sha, run_id)
    recorded = json.loads((work / 'delivery-runtime/results/report.json').read_text())
    if recorded != expected or expected.get('status') != 'passed' or expected.get('restoration') != 'passed':
        raise ValueError('Normal-path result does not match its actual guest/lifecycle/restoration evidence')
    for phase, checksum in expected['required_phase_seals'].items():
        if phases.get(phase, {}).get('status') != 'passed' or phases[phase].get('sha256') != checksum:
            raise ValueError('Normal-path prerequisites use a different phase invocation: ' + phase)
    checksums.update(expected['evidence'])
    return checksums


def lifecycle_evidence(work, source_sha, run_id, receipt_hash):
    """Require actual startup modes, ordinary identities and both stop boundaries."""
    if (work / "results/lifecycle-build.status").read_text().strip() != "0":
        raise ValueError("Lifecycle fixture/observer build did not pass")
    path = Path(__file__).with_name('lifecycle') / 'run.py'
    spec = importlib.util.spec_from_file_location('prefix_lifecycle_results', path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    checksums = producer.verify_evidence(work, source_sha, run_id, receipt_hash)
    checksums['results/lifecycle-build.status'] = digest(work / 'results/lifecycle-build.status')
    return checksums


def server_build_notes(work, build_phase):
    """The indexed overlay receipt alone cannot identify the executable startup path."""
    if build_phase.get("status") != "passed":
        return []
    try:
        # Only the digest is sealed. Never copy cache values into the report.
        entries = (work / SERVER_CACHE).read_bytes().splitlines()
    except OSError:
        return []

    def cache_value(name, kind):
        prefix = name + b":"
        key = prefix + kind + b"="
        matches = [line for line in entries if line.startswith(prefix)]
        if len(matches) == 1 and matches[0].startswith(key):
            return matches[0][len(key):]
        return None

    notes = []
    composefs = cache_value(b"DARLING_COMPOSEFS_INSTALLATION_ROOT", b"PATH")
    if composefs == b"":
        notes.append("The CLI build left the Composefs installation root unset. "
                     "Indexed overlay ownership checks do not exercise Composefs startup.")
    elif composefs and composefs.startswith(b"/"):
        notes.append("The CLI build configured a Composefs installation root. "
                     "Runtime selection still requires independent evidence.")

    root = cache_value(b"DARLING_LEGACY_GENERATION_ROOT", b"STRING")
    generation = cache_value(b"DARLING_LEGACY_GENERATION_ID", b"STRING")
    manifest = cache_value(b"DARLING_LEGACY_MANIFEST_SHA256", b"STRING")
    managed_stat = cache_value(b"DARLING_MANAGED_PATH_STAT", b"BOOL")
    if root == generation == manifest == b"":
        notes.append("The CLI build left the protected legacy generation unset. "
                     "Indexed overlay ownership checks do not exercise protected legacy guest stat.")
    elif (composefs == b"" and managed_stat == b"ON" and root and
          re.fullmatch(rb"/[-A-Za-z0-9_./+]+", root) and
          all(part not in (b"", b".", b"..") for part in root[1:].split(b"/")) and
          generation and re.fullmatch(rb"[0-9a-f]{32}", generation) and
          manifest and re.fullmatch(rb"[0-9a-f]{64}", manifest) and manifest != b"0" * 64):
        notes.append("The CLI build configured a protected legacy generation with managed stat. "
                     "Runtime selection still requires independent evidence.")
    return notes


def entry_diagnostics(work, gates):
    """Summarize sealed observations without changing any gate or printing guest text."""
    notes = []
    groups = gates["Supplementary groups"]
    if groups["status"] == "failed" and groups.get("phase_seal_sha256"):
        results = work / "privilege-contracts/results"
        try:
            metadata = json.loads((results / "credential-entry-metadata.json").read_text())
            cases, _ = junit_cases(ET.parse(results / "groups.xml").getroot())
            rows = {}
            for case in cases:
                matches = re.findall(r"^Group lane: expected=(\d+:\d+/\d+:\d+) observed=(\d+:\d+/\d+:\d+)$",
                                     case.findtext("system-out") or "", re.MULTILINE)
                if len(matches) == 1:
                    rows[case.get("name")] = matches[0]
            baseline, actual = rows["guest-groups.normal"]
            uid, gid = baseline.split("/")
            real_uid, real_gid = uid.split(":")[0], gid.split(":")[0]
            targets = (f"{real_uid}:0/{gid}", f"{uid}/{real_gid}:0", f"{real_uid}:0/{real_gid}:0")
            if (metadata["complete_match"] is True and metadata["qualifies_credential_entry"] is False
                    and len(cases) == 4 and actual == baseline == f"{real_uid}:{real_uid}/{real_gid}:{real_gid}"
                    and int(real_uid) and int(real_gid)
                    and all(rows["guest-groups." + lane] == (target, baseline)
                            for lane, target in zip(("setuid", "setgid", "setid"), targets))):
                notes.append("Guest stat matched the credential fixtures. All three set-ID group tests "
                             "observed the ordinary caller's IDs at entry.")
        except (OSError, ValueError, TypeError, KeyError, ET.ParseError):
            pass
    boundary = gates["Credential fork and exec transition boundaries"]
    if boundary["status"] == "not_run" and boundary.get("phase_seal_sha256"):
        try:
            status = (work / "results/credential-fork-boundary.status").read_text().strip()
            built = (work / "results/credential-fork-boundary-build.status").read_text().strip()
            if built == "0" and re.fullmatch("[1-9][0-9]{0,2}", status):
                notes.append("The separate fork probe failed. The combined fork and exec suite has no result.")
        except (OSError, ValueError):
            pass
    return notes


def collect(work, source_sha, run_id):
    receipt = source_receipt(work, source_sha)
    phases = {phase: inspect_phase(work, phase, source_sha, run_id, receipt.get("sha256"))
              for phase in PHASE_EXTRA_OUTPUTS}
    gates = []
    for requirement in REQUIREMENTS:
        gate = inspect_gate(work, requirement)
        phase = PHASE_FOR_STATUS[requirement[2][0]]
        gate["phase"] = phase
        evidence = phases[phase]
        if evidence["status"] != "passed":
            if evidence["status"] == "failed" or gate["evidence"]:
                gate["status"] = "failed"
            elif gate["status"] == "passed":
                gate["status"] = "not_run"
            gate["problems"].append("phase " + phase + ": " + evidence["reason"])
        else:
            gate["phase_seal_sha256"] = evidence["sha256"]
        if "credential-saved-ids" in requirement[2] and gate["status"] == "passed":
            try:
                gate["evidence"].update(saved_id_evidence(work, source_sha, receipt))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if "pam-inputs" in requirement[2] and gate["status"] == "passed":
            try:
                gate["evidence"].update(pam_input_evidence(work, source_sha, receipt.get("sha256")))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if ("pam-guest-metadata" in requirement[2] and evidence["status"] == "passed" and
                gate["status"] != "not_run"):
            try:
                gate["evidence"].update(guest_stat_evidence(work))
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if "account-contracts" in requirement[2] and gate["status"] == "passed":
            try:
                gate["evidence"].update(account_input_evidence(work))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if requirement[0] == 'Persistent ownership and copy-up' and gate['status'] == 'passed':
            try:
                gate['evidence'].update(ownership_evidence(work, source_sha, run_id, receipt.get('sha256')))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate['status'] = 'failed'
                gate['problems'].append(str(error))
        if requirement[0] == 'Prefix lifecycle and shutdown' and gate['status'] == 'passed':
            try:
                gate['evidence'].update(lifecycle_evidence(work, source_sha, run_id, receipt.get('sha256')))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate['status'] = 'failed'
                gate['problems'].append(str(error))
        gates.append(gate)
    # A rejection is meaningful only after the same candidate's direct positive
    # profile has worked. Do not rely on workflow ordering to enforce this when
    # reading retained results or an interrupted run.
    by_name = {gate["gate"]: gate for gate in gates}
    active = by_name["Active policy rejection"]
    positive = by_name["Direct sudo and policy"]
    if positive["status"] != "passed":
        if active["status"] == "passed":
            active["status"] = "failed"
        active["problems"].append("Required same-cohort direct positive policy gate is " + positive["status"])
    else:
        active["positive_phase_seal_sha256"] = positive["phase_seal_sha256"]
    normal = by_name['Normal-path fresh/upgrade/persistence/rollback']
    prior = [gate for gate in gates if gate['gate'] not in (
        'Normal-path fresh/upgrade/persistence/rollback', 'Package-manager install, upgrade and removal')]
    if normal['status'] == 'passed':
        try:
            if any(gate['status'] != 'passed' for gate in prior):
                raise ValueError('Required same-cohort prerequisites did not all pass before normal-path acceptance')
            normal['evidence'].update(delivery_runtime_evidence(work, source_sha, run_id, phases))
        except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
            normal['status'] = 'failed'
            normal['problems'].append(str(error))
    complete = receipt["status"] == "passed" and all(g["status"] == "passed" for g in gates)
    return {"format": 1, "source": source_sha, "run_id": run_id, "sudo_source": SUDO_COMMIT,
            "diagnostics": server_build_notes(work, phases["build"]) + entry_diagnostics(work, by_name),
            "declared_scope": {"guest_architecture": "x86_64", "launcher_mode_target": "Root",
                "other_launcher_modes": "not_evaluated_by_this_workflow"},
            "receipt": receipt, "phases": phases, "gates": gates,
            "conclusion": "ACCEPTANCE_PASSED" if complete else "NOT_QUALIFIED",
            "publication": "Separate PR-series review and owner authorization are required."}


def markdown(report):
    lines = ["## Sudo replacement: " + report["conclusion"], "",
        "Candidate: `" + report["source"] + "`.", "",
        "Declared target: x86_64 with Root launcher startup and an ordinary guest caller. "
        "Launcher mode needs its own runtime observation; overlay selection does not establish it. "
        "Rootless and NonRoot need separate qualification.", "",
        "| Milestone | Required evidence | Result | Cases | Skipped |",
        "|---|---|---|---:|---:|"]
    for gate in report["gates"]:
        lines.append(f"| {gate['milestone']} | {gate['gate']} | "
                     f"{gate['status'].upper().replace('_', ' ')} | {gate['tests']} | {gate.get('skipped', 'â€”')} |")
    for note in report.get("diagnostics", []):
        lines.extend(["", note])
    if report["receipt"]["status"] != "passed":
        lines += ["", "Source/runtime receipt failed validation."]
    lines += ["", "Missing, skipped, malformed or incomplete results cannot pass. "
        "Host controls, policy-only authentication bypasses, saved-ID observations "
        "and shim bootstrap results do not qualify the corresponding guest gates. "
        "Ordinary account/account-only PAM checks do not qualify passwords, credential "
        "establishment, sessions or sudo authentication. Package archives do not qualify "
        "package-manager lifecycle operations.",
        "", report["publication"], ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--run-id", required=True, help="Unique run and attempt, e.g. GITHUB_RUN_ID:GITHUB_RUN_ATTEMPT")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    report = collect(args.work.resolve(), args.source_sha, args.run_id)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.markdown:
        with args.markdown.open("a") as stream:
            stream.write(markdown(report))
    return 0 if report["conclusion"] == "ACCEPTANCE_PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
