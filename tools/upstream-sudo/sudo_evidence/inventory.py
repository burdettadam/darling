"""Required gate and phase inventory shared by all evaluators."""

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
upstream_sudo_ownership_observations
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
        "results/direct-startup-ownership-restart.status",
        "direct-contracts/logs/ownership-restart-startup.log",
        "direct-contracts/logs/pam-account-native-metadata.json",
        "direct-contracts/results/pam-inputs-before.json",
        "direct-contracts/results/pam-inputs-after.json",
        "direct-contracts/results/pam-metadata-paths.txt",
        "direct-contracts/results/pam-metadata-expected.txt",
        "direct-contracts/logs/pam-metadata.log",
        "direct-contracts/logs/pam-metadata-stderr.log",
        "results/pam-installed-descriptor-metadata.status",
        "direct-contracts/logs/pam-installed-descriptor-metadata.log",
        "direct-contracts/results/pam-installed-descriptor-comparison.json",
        "results/pam-installed-descriptor-metadata-restart.status",
        "direct-contracts/logs/pam-installed-descriptor-metadata-restart.log",
        "direct-contracts/results/pam-installed-descriptor-comparison-restart.json",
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
