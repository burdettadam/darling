#!/usr/bin/env python3
"""Run focused host controls directly, without configuring or building Darling."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[2]
SERVER = "src/external/darlingserver"
XNU = "src/external/xnu"
CCTOOLS = "src/external/cctools"
NCURSES = "src/external/ncurses"
DEFAULT_PROFILES = ("metadata", "filesystem", "exec", "packages")
PROFILES = DEFAULT_PROFILES + ("credential-pam",)


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def git(repository, *arguments):
    return subprocess.run(["git", "-C", str(repository), *arguments],
                          check=True, capture_output=True, timeout=15).stdout


def source_state(profiles):
    """Record current scoped bytes, including new files before they are staged."""
    scopes = {".": ["tools/upstream-sudo/run-local-checks.py"]}
    if {"metadata", "filesystem"} & set(profiles):
        scopes["."] += ["CMakeLists.txt", "cmake", "tests/guest-metadata-declarations.py",
                        "tests/framework-resource-metadata.py", "tests/installed-library-metadata.py",
                        "tests/guest-cctools-metadata.py", "tests/guest-runtime-support-metadata.py",
                        "tests/guest-resource-metadata.py", "src/clt/CMakeLists.txt",
                        "tests/framework-install-ownership.py", "tests/image-generation-authority.py",
                        "tests/setcap-install.py", "src/bsdln/CMakeLists.txt", "src/bsdln/ln.c",
                        "tests/guest-metadata-payloads.py", "tests/direct-uninstall.py",
                        "tests/package-metadata.py", "tests/package-metadata-triggers.py",
                        "tests/image-generation.py", "tests/complete-image-envelope.py", "tools/install",
                        "tools/upstream-sudo/image-generation-native", ".github/workflows/native-generation-fid.yaml",
                        "tools/debian", "debian",
                        "tests/shutdown-user-bounded.py", "tools/uninstall", "tools/shutdown-user.sh",
                        "src/launchd/CMakeLists.txt", "src/launchd/man/launchctl.1", "src/launchd/man/launchd.8",
                        "src/launchd/src/CMakeLists.txt", "src/launchd/support/CMakeLists.txt",
                        "src/PlistBuddy/CMakeLists.txt", "src/PlistBuddy/PlistBuddy.8",
                        "src/eventmonitor/CMakeLists.txt", "src/eventmonitor/org.darlinghq.eventmonitor.plist",
                        "src/prefsd/CMakeLists.txt", "src/prefsd/org.darlinghq.prefsd.plist",
                        "src/runningboardd/CMakeLists.txt", "src/runningboardd/com.apple.runningboard.plist",
                        "src/usernoted/CMakeLists.txt", "src/usernoted/com.apple.usernoted.plist",
                        "src/mediaremoted/CMakeLists.txt", "src/mediaremoted/com.apple.mediaremoted.plist",
                        "src/diskutil/CMakeLists.txt", "src/diskutil/diskutil", "src/ditto/CMakeLists.txt",
                        "src/unxip/CMakeLists.txt", "src/unxip/unxip", "src/xtrace/xtrace",
                        "src/xcselect/clt_install.py",
                        "src/startup/CMakeLists.txt", "src/startup/binfmt/darling-host.conf.in",
                        "src/shellspawn/CMakeLists.txt", "src/shellspawn/org.darlinghq.shellspawn.plist",
                        "src/startup/mldr/CMakeLists.txt", "src/tools/CMakeLists.txt",
                        "src/vchroot/CMakeLists.txt", "src/CMakeLists.txt", "src/native/CMakeLists.txt"]
        # The private install fixtures execute these actual producer rules and
        # resource inputs. Bind them as well as the shared cmake/tools modules.
        scopes["."] += ["src/" + name + "/CMakeLists.txt" for name in (
            "duct/src", "launchd/liblaunch", "lib/libdiskunlock", "lib/system/dnssd",
            "libcache", "libgcc", "libm", "libsystem_coreservices", "libsystem_featureflags",
            "networkextension", "quarantine", "sandbox", "libScreenReader", "libquit", "libsysmon",
            "xcselect", "xtrace", "libDiagnosticMessagesClient", "libIOReport", "libLaunchServicesSupport",
            "libMobileGestalt", "libcompression", "libpmenergy", "libsandbox", "libsystemstats")]
        scopes["."] += ["src/frameworks/CMakeLists.txt", "src/frameworks/System/CMakeLists.txt",
                        "src/frameworks/System/Info.plist", "src/frameworks/CoreServices/CMakeLists.txt",
                        "src/frameworks/CoreServices/Info.plist", "src/frameworks/CoreServices/SystemVersion.plist.in",
                        "src/frameworks/CoreServices/SystemVersionCompat.plist.in"]
        scopes["."] += ["src/frameworks/CoreServices/src/" + name + "/CMakeLists.txt" for name in (
            "AE", "CarbonCore", "DictionaryServices", "FSEvents", "LaunchServices", "Metadata",
            "OSServices", "SearchKit", "SharedFileList")]
        scopes["."] += ["src/frameworks/CoreServices/src/" + name + "/Info.plist" for name in (
            "CarbonCore", "DictionaryServices", "Metadata", "SearchKit")]
    if "metadata" in profiles:
        scopes["."] += ["src/frameworks/JavaVM/CMakeLists.txt",
                        "src/frameworks/JavaRuntimeSupport/CMakeLists.txt"]
        for module in ("shell_cmds", "file_cmds", "text_cmds", "misc_cmds"):
            scopes["src/external/" + module] = ["CMakeLists.txt"]
        scopes["src/external/network_cmds"] = ["ping.tproj/CMakeLists.txt", "netstat.tproj/CMakeLists.txt"]
        scopes["src/external/system_cmds"] = ["vifs.tproj/CMakeLists.txt", "trace.tproj/CMakeLists.txt"]
        scopes["src/external/passwordserver_sasl"] = ["CMakeLists.txt"]
        scopes["src/external/usertemplate"] = ["CMakeLists.txt", "makefile", "Non_localized"]
        # The cctools fixture retains these actual producer and manual inputs.
        # Tiny host outputs exercise installation, not cctools implementation.
        scopes[CCTOOLS] = ["CMakeLists.txt", "misc/CMakeLists.txt", "otool/CMakeLists.txt",
                           "libmacho/CMakeLists.txt", "man"]
        scopes[NCURSES] = ["CMakeLists.txt", "README.md", "gen/usr/share/terminfo",
                           "ncurses/COPYING", "darling/script/gen_terminfo.sh",
                           "ncurses/misc/terminfo.src", "ncurses/misc/run_tic.sh"]
        # Bind every actual resource producer/input used by the committed
        # inventories. The metadata verifier separately checks their contracts.
        for family, module in (("vim", "vim"), ("zsh-shared", "zsh"),
                               ("libc-locales", "libc"), ("curl-manuals", "curl"),
                               ("groff-static", "groff"), ("file-magic", "file"),
                               ("pcre-manuals", "pcre"), ("system-resources", "files")):
            inventory = json.loads((ROOT / "cmake/resource-source-inventories" / (family + ".json")).read_text())
            scopes["src/external/" + module] = sorted({
                entry["path"] for entry in inventory["trees"] + inventory["inputs"]})
        scopes["src/external/files"] += ["hierarchy", "hierarchy.not_sim", "private"]
    if "exec" in profiles:
        scopes["."] += ["tests/mldr", "src/startup/mldr", "src/include/darling-config.h.in",
                        "src/libsimple/include", "src/libsimple/src/lock.c",
                        "tools/upstream-sudo/credential-saved-ids", "tools/upstream-sudo/credential-pairs",
                        "tools/darwin-credential-contracts", "tools/upstream-sudo/darling-clang",
                        "tools/upstream-sudo/run-privilege-contracts.sh",
                        "tools/upstream-sudo/contracts/run-contract.sh"]
    if "filesystem" in profiles:
        scopes["."] += ["tools/upstream-sudo/managed-volume-backend",
                        ".github/workflows/managed-volume-backend.yaml",
                        ".github/workflows/native-generation-fid.yaml", ".gitmodules"]
    if "packages" in profiles:
        scopes["."].append("src/shellspawn/org.darlinghq.shellspawn.plist")
        scopes["."] += ["tools/upstream-sudo/" + name for name in (
            "CMakeLists.txt", "package_lifecycle.py", "prepare-package-lifecycle.py",
            "tests/package-lifecycle.py", "tests/package-artifacts.py", "tests/package-baseline.py",
            "run-package-artifacts.py", "package_artifacts.py", "package_baseline.py",
            "package_candidate.py", "package_producer.py", "acceptance.py", "sudo_evidence", "manifest.py",
            "delivery.py", "tests/delivery.py", "delivery-transaction.py", "pam_policy.py",
            "package-baseline/official-20260608.json")]
    if "credential-pam" in profiles:
        # Include the actual fixtures, installer, receipt and comparison
        # inputs. This profile needs no native installation or runtime.
        scopes["."] += ["tools/upstream-sudo", "tools/install",
                        "cmake/guest-metadata-payloads.py",
                        "src/frameworks/OpenDirectory/CFOpenDirectory/src/od_account_verify.h"]
        scopes.setdefault("src/external/libc", []).append("string/FreeBSD/timingsafe_bcmp.c")
        scopes[SERVER] = ["include", "internal-include", "src", "tests",
                          "scripts/generate-rpc-wrappers.py", "duct-tape/include",
                          "duct-tape/src/credential-transition.h",
                          "duct-tape/src/task-credentials.c", "duct-tape/src/task-fork-credentials.c"]
    if {"filesystem", "exec"} & set(profiles):
        scopes[SERVER] = ["CMakeLists.txt", "include", "internal-include", "src", "tests",
                          "scripts/generate-rpc-wrappers.py", "duct-tape/include",
                          "duct-tape/src/credential-transition.h", "duct-tape/src/task-credentials.c", "duct-tape/src/task-fork-credentials.c"]
        scopes[XNU] = ["darling/src/libsystem_kernel/emulation/CMakeLists.txt",
                       "darling/src/libsystem_kernel/emulation/include",
                       "darling/src/libsystem_kernel/emulation/src/linux_premigration",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/stat",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/fcntl/openat.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/access.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/faccessat.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/fchmodat.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/chmod.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/chflags.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/fchflags.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/bsd_syscall_table.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/xattr",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/common_at.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/file_metadata.c",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/stat",
                       "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/xattr",
                       "darling/src/libsystem_kernel/emulation/src/conversion/errno.c",
                       "darling/src/libsystem_kernel/emulation/src/conversion/fcntl/open.c",
                       "darling/src/libsystem_kernel/emulation/src/conversion/stat/common.c",
                       "darling/tests/vchroot-object", "darling/tests/ownership-inputs/include",
                       "darling/tests/shared-path-operations", "darling/tests/getattrlist-basic-metadata",
                       "darling/tests/metadata-mutations", "darling/tests/vchroot-ancestors",
                       "darling/tests/credential-client", "bsd/kern/syscalls.master",
                       "gen/bsdsyscalls/___setreuid.S", "gen/bsdsyscalls/___setregid.S",
                       "darling/tests/getattrlist-basic-metadata.c",
                       "bsd/sys/errno.h", "bsd/sys/syslimits.h"]
        if "exec" in profiles:
            scopes[XNU] += ["darling/src/libsystem_kernel/emulation/src/common/user_memory.c",
                            "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/exec_environment.c"]
    if "credential-pam" in profiles:
        scopes[SERVER].extend(["cmake/ProtectedLegacy.cmake", "cmake/protected-legacy.hpp.in"])
        # Bind the actual native stat converter, resolver, adapters and
        # test headers used by the ownership projection control.
        scopes.setdefault(XNU, []).extend([
            "darling/src/libsystem_kernel/emulation/include",
            "darling/src/libsystem_kernel/emulation/src/linux_premigration",
            "darling/src/libsystem_kernel/emulation/src/conversion/errno.c",
            "darling/src/libsystem_kernel/emulation/src/conversion/stat/common.c",
            "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/stat",
            "darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/common_at.c",
            "darling/tests/vchroot-object", "darling/tests/ownership-inputs/include",
            "bsd/sys/errno.h"])
    result = {}
    for relative, selected in scopes.items():
        repository = ROOT / relative
        head = git(repository, "rev-parse", "HEAD").decode().strip()
        tree = git(repository, "rev-parse", "HEAD^{tree}").decode().strip()
        # Do not discard ignored source files: new root tests are ignored by
        # this repository until explicitly staged. Exclude generated Python
        # bytecode, which is not an input to these isolated Python invocations.
        names = git(repository, "ls-files", "-z", "--cached", "--others", "--", *selected)
        files = {}
        for name in sorted(set(os.fsdecode(item) for item in names.split(b"\0") if item)):
            if "__pycache__" in Path(name).parts or name.endswith((".pyc", ".pyo")):
                continue
            path = repository / name
            try:
                observed = path.lstat()
            except FileNotFoundError:
                files[name] = {"kind": "missing"}
                continue
            mode = stat.S_IMODE(observed.st_mode)
            if stat.S_ISLNK(observed.st_mode):
                files[name] = {"kind": "symlink", "mode": mode, "target": os.readlink(path)}
            elif stat.S_ISREG(observed.st_mode):
                files[name] = {"kind": "file", "mode": mode, "sha256": digest(path)}
            else:
                raise ValueError(f"Unexpected source object: {path}")
        result[relative] = {"head": head, "tree": tree, "scopes": selected, "files": files}
    return result


def tool(name, requested, *, version=True):
    executable = shutil.which(requested)
    if not executable:
        raise ValueError(f"{name} executable not found: {requested}")
    path = Path(executable).resolve()
    output = None
    if version:
        output = subprocess.run([str(path), "--version"], check=True, capture_output=True,
                                text=True, timeout=10).stdout.strip()
    return {"path": str(path), "sha256": digest(path), "version": output}


def cases(profiles, tools, sanitize):
    python = tools["python"]["path"]
    shell = tools["sh"]["path"]
    cc = tools.get("cc", {}).get("path", "cc")
    cxx = tools.get("cxx", {}).get("path", "c++")
    cmake = tools.get("cmake", {}).get("path", "cmake")
    clang = tools.get("clang", {}).get("path", "clang")
    selected = []

    def add(name, driver, *arguments, environment=None):
        interpreter = python if driver.endswith(".py") else shell
        command = [interpreter] + (["-I", "-B"] if interpreter == python else [])
        selected.append({"name": name, "driver": driver,
                         "command": command + [str(ROOT / driver), *arguments],
                         "environment": environment or {}})

    if "metadata" in profiles:
        add("guest_metadata_declarations", "tests/guest-metadata-declarations.py")
        add("framework_resource_metadata", "tests/framework-resource-metadata.py")
        add("installed_library_metadata", "tests/installed-library-metadata.py", environment={"CMAKE": cmake})
        add("guest_cctools_metadata", "tests/guest-cctools-metadata.py", environment={"CMAKE": cmake})
        add("guest_runtime_support_metadata", "tests/guest-runtime-support-metadata.py", environment={"CMAKE": cmake, "CLANG": clang})
        add("guest_resource_metadata", "tests/guest-resource-metadata.py", environment={"CMAKE": cmake})
        add("framework_install_ownership", "tests/framework-install-ownership.py", environment={"CMAKE": cmake})
        add("setcap_installation_staging", "tests/setcap-install.py", environment={"CMAKE": cmake})
        add("guest_metadata_payloads", "tests/guest-metadata-payloads.py")
        add("direct_uninstall", "tests/direct-uninstall.py")
        add("package_metadata", "tests/package-metadata.py")
        add("package_metadata_triggers", "tests/package-metadata-triggers.py")
        add("image_generation_publisher", "tests/image-generation.py")
        add("complete_image_envelope", "tests/complete-image-envelope.py")
        add("native_image_publication_control", "tools/upstream-sudo/image-generation-native/tests.py")
    if "filesystem" in profiles:
        add("managed_volume_backend_host_controls", "tools/upstream-sudo/managed-volume-backend/tests.py")
        add("darlingserver_guest_metadata", SERVER + "/tests/run-guest-metadata.sh", cxx)
        add("darlingserver_startup_directories", SERVER + "/tests/run-startup-directories.sh", cxx)
        add("darlingserver_filesystem_object", SERVER + "/tests/run-filesystem-object.sh")
        add("darlingserver_filesystem_authority", SERVER + "/tests/run-filesystem-authority.sh")
        add("darlingserver_filesystem_path", SERVER + "/tests/run-filesystem-path.sh",
            environment={"FILESYSTEM_PATH_SANITIZE": "1" if sanitize else "0"})
        add("darlingserver_filesystem_identity_profile", SERVER + "/tests/run-filesystem-identity-profile.sh",
            environment={"FILESYSTEM_IDENTITY_PROFILE_SANITIZE": "1" if sanitize else "0"})
        add("darlingserver_filesystem_path_mutations", SERVER + "/tests/run-filesystem-path-mutations.sh",
            environment={"FILESYSTEM_PATH_MUTATIONS_SANITIZE": "1" if sanitize else "0"})
        add("darlingserver_process_filesystem", SERVER + "/tests/run-process-filesystem.sh",
            environment={"PROCESS_FILESYSTEM_SANITIZE": "1" if sanitize else "0"})
        add("darlingserver_open_file_description", SERVER + "/tests/run-open-file-description.sh",
            environment={"OPEN_DESCRIPTION_SANITIZE": "1" if sanitize else "0"})
        add("darlingserver_image_generation_authority", "tests/image-generation-authority.py",
            "--server-root", str(ROOT / SERVER),
            environment={"IMAGE_GENERATION_AUTHORITY_SANITIZE": "1" if sanitize else "0"})
        add("xnu_vchroot_object_metadata", XNU + "/darling/tests/vchroot-object/run-host.py",
            "--cc", shlex.quote(cc), *(["--sanitize"] if sanitize else []))
        add("xnu_vchroot_ancestor_resolution", XNU + "/darling/tests/vchroot-ancestors/run-host.py",
            "--cc", shlex.quote(cc), *(["--sanitize"] if sanitize else []))
        add("xnu_shared_path_operations", XNU + "/darling/tests/shared-path-operations/run-host.sh",
            str(ROOT / SERVER), cc)
        add("xnu_getattrlist_basic_metadata", XNU + "/darling/tests/getattrlist-basic-metadata/run-host.sh", cc)
        add("xnu_metadata_mutations", XNU + "/darling/tests/metadata-mutations/run-host.py",
            "--server", str(ROOT / SERVER), "--cc", shlex.quote(cc), *(["--sanitize"] if sanitize else []))
    if "exec" in profiles:
        add("darlingserver_exec_attempts", SERVER + "/tests/run-exec-attempts.sh", cxx)
        add("darlingserver_workqueue_prepared", SERVER + "/tests/run-host.sh", "workqueue_prepared",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_kernel_cleanup", SERVER + "/tests/run-host.sh", "kernel_cleanup",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_kernel_async", SERVER + "/tests/run-host.sh", "kernel_async",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_ordinary_lifetime", SERVER + "/tests/run-host.sh", "ordinary_lifetime",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_ordinary_lifetime_scheduler", SERVER + "/tests/run-host.sh", "ordinary_lifetime_scheduler",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_impersonation_admission", SERVER + "/tests/run-host.sh", "impersonation_admission",
             environment={"SANITIZE": "undefined"})
        add("darlingserver_machport_admission", SERVER + "/tests/run-host.sh", "machport_admission",
             environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_stack_pool", SERVER + "/tests/run-host.sh", "stack_pool",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_logging", SERVER + "/tests/run-host.sh", "logging",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_credential_pairs", SERVER + "/tests/run-host.sh", "credential_pairs",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("xnu_credential_pairs_client", XNU + "/darling/tests/credential-client/run-host.sh",
            str(ROOT / SERVER), cc, "pairs",
            environment={"CREDENTIAL_CLIENT_SANITIZE": "1" if sanitize else "0"})
        add("upstream_sudo_saved_id_decision", "tools/upstream-sudo/credential-saved-ids/test-decision.py")
        add("upstream_sudo_saved_id_fixture", "tools/upstream-sudo/credential-saved-ids/tests.py",
            tools.get("cmake", {}).get("path", "cmake"),
            str(Path(tools.get("cmake", {}).get("path", "cmake")).with_name("ctest")))
        add("darlingserver_process_fork_architecture", SERVER + "/tests/run-host.sh", "process_fork_architecture",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_fork_snapshot", SERVER + "/tests/run-host.sh", "fork_snapshot",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_fork_reservation", SERVER + "/tests/run-host.sh", "fork_reservation",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_fork_completion", SERVER + "/tests/run-host.sh", "fork_completion",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_registry", SERVER + "/tests/run-host.sh", "registry",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_call_fork_checkin", SERVER + "/tests/run-host.sh", "call_fork_checkin",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_thread_registration", SERVER + "/tests/run-host.sh", "thread_registration",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_call_thread_owner", SERVER + "/tests/run-host.sh", "call_thread_owner",
            environment={"SANITIZE": "address,undefined" if sanitize else "undefined"})
        add("darlingserver_exec_protocol_transport", SERVER + "/tests/run-exec-protocol-transport.sh",
            cc, str(ROOT / SERVER), cxx)
        add("mldr_xnu_exec_transition", "tests/mldr/run-xnu-exec-transition.py",
            "--cc", shlex.quote(cc), *(["--sanitize"] if sanitize else []))
        add("mldr_xnu_selected_retry", "tests/mldr/run-xnu-exec-transition.py",
            "--selected-retry", "--cc", shlex.quote(cc), *(["--sanitize"] if sanitize else []),
            environment={"CXX_FOR_BUILD": shlex.quote(cxx)})
        add("mldr_exec_transition", "tests/mldr/run-exec-transition.py",
            "--cc", shlex.quote(cc), *(["--sanitize"] if sanitize else []))
    if "packages" in profiles:
        add("upstream_sudo_package_lifecycle", "tools/upstream-sudo/tests/package-lifecycle.py")
    if "credential-pam" in profiles:
        if not any(case["name"] == "darlingserver_startup_directories" for case in selected):
            add("darlingserver_startup_directories", SERVER + "/tests/run-startup-directories.sh", cxx)
        add("darlingserver_protected_legacy_config", SERVER + "/tests/host/protected-legacy-config.py", cmake)
        if not any(case["name"] == "xnu_vchroot_object_metadata" for case in selected):
            add("xnu_vchroot_object_metadata", XNU + "/darling/tests/vchroot-object/run-host.py",
                "--cc", shlex.quote(cc), *(["--sanitize"] if sanitize else []))
        sanitizer = {"SANITIZE": "address,undefined" if sanitize else "undefined"}
        for topic in ("recorded_stat_projection", "credential_transition", "task_credentials",
                      "credential_operations", "credential_pairs",
                      "credential_token_readers", "credential_taint", "credential_exec_plans",
                      "process_credentials", "legacy_uidgid", "guest_uid",
                      "credential_taint_query", "supplementary_groups", "fork_snapshot"):
            name = "darlingserver_" + topic
            if not any(case["name"] == name for case in selected):
                add(name, SERVER + "/tests/run-host.sh", topic, environment=sanitizer)
        for name, driver, arguments in (
                ("darlingserver_exec_attempts", "run-exec-attempts.sh", (cxx,)),
                ("darlingserver_exec_admission", "run-exec-admission.sh", ()),
                ("darlingserver_executable_preparation", "run-executable-preparation.sh", ()),
                ("darlingserver_process_exec_startup", "run-process-exec-startup.sh", ())):
            if not any(case["name"] == name for case in selected):
                add(name, SERVER + "/tests/" + driver, *arguments)
        recipe = "tools/upstream-sudo/"
        ctest = tools.get("ctest", {}).get("path", str(Path(cmake).with_name("ctest")))
        for name, driver, arguments in (
                ("upstream_sudo_credential_entry_metadata", "tests/credential-entry-metadata.py", ()),
                ("upstream_sudo_pam_runner", "pam-contracts/tests.py", ("--suite-tools", cmake, ctest)),
                ("upstream_sudo_od_account_backend", "pam-contracts/test-backend.py", ()),
                ("upstream_sudo_pam_install", "pam-contracts/test-install.py", ()),
                ("upstream_sudo_pam_inputs", "pam-contracts/test-inputs.py", ()),
                ("upstream_sudo_account_contracts", "account-contracts/tests.py", (cmake, ctest)),
                ("upstream_sudo_direct_runner", "tests/direct-runner.py", ()),
                ("upstream_sudo_ownership_observations", "tests/ownership-observations.py", ()),
                ("upstream_sudo_acceptance_ledger", "tests/acceptance.py", ()),
                ("upstream_sudo_saved_id_fixture", "credential-saved-ids/tests.py", (cmake, ctest))):
            if not any(case["name"] == name for case in selected):
                add(name, recipe + driver, *arguments)
    return selected


def run_case(case, environment, output, timeout):
    environment = dict(environment, **case.get("environment", {}))
    started = time.monotonic()
    result = dict(case, status="not_run", exit_code=None)
    log = output / (case["name"] + ".log")
    result["log"] = log.name
    with log.open("wb") as stream:
        if not (ROOT / case["driver"]).is_file():
            stream.write(("Missing test driver: " + case["driver"] + "\n").encode())
        else:
            try:
                process = subprocess.Popen(case["command"], cwd=ROOT, env=environment,
                                           stdin=subprocess.DEVNULL, stdout=stream,
                                           stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    result["exit_code"] = process.wait(timeout=timeout)
                    result["status"] = "passed" if result["exit_code"] == 0 else "failed"
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                    result.update(status="timed_out", exit_code=process.returncode)
                    stream.write(b"\nLocal driver exceeded its wall-clock limit.\n")
            except OSError as error:
                stream.write(("Cannot start driver: " + str(error) + "\n").encode())
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    result["log_sha256"] = digest(log)
    print(f"{result['status'].upper():9} {case['name']} ({result['duration_seconds']:.3f}s)", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", action="append", choices=PROFILES,
                        help="repeat to combine profiles; default: metadata, filesystem, exec, packages")
    parser.add_argument("--output", type=Path, help="new directory for report and logs")
    parser.add_argument("--cc", default=os.environ.get("CC_FOR_BUILD", os.environ.get("CC", "cc")))
    parser.add_argument("--cxx", default=os.environ.get("CXX_FOR_BUILD", os.environ.get("CXX", "c++")))
    parser.add_argument("--cmake", default=os.environ.get("CMAKE", "cmake"))
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"),
                        help="native Clang used by the actual MIG installation fixture")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--timeout", type=int, default=60, help="maximum seconds per driver (10–120)")
    parser.add_argument("--sanitize", action="store_true", help="enable the existing native sanitizer modes")
    args = parser.parse_args()
    if not 10 <= args.timeout <= 120:
        parser.error("--timeout must be between 10 and 120 seconds")
    profiles = [name for name in PROFILES if name in (args.profile or DEFAULT_PROFILES)]
    if args.output:
        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=False)
    else:
        output = Path(tempfile.mkdtemp(prefix="darling-local-checks-"))
    report = {"format": 1, "kind": "darling-focused-host-checks", "profiles": profiles,
              "started_utc": datetime.now(timezone.utc).isoformat(), "source_root": str(ROOT),
              "full_build_executed": False, "guest_executed": False,
              "runtime_qualified": False, "source_stable": False, "sanitizers": args.sanitize,
              "jobs": args.jobs, "timeout_seconds": args.timeout, "tests": [], "tools": {},
              "requested_tools": {"cc": args.cc, "cxx": args.cxx, "cmake": args.cmake, "clang": args.clang}}
    provisional = {"python": {"path": sys.executable}, "sh": {"path": "sh"}}
    report["tests"] = [dict(case, status="not_run", exit_code=None)
                       for case in cases(profiles, provisional, args.sanitize)]
    print(f"Focused host checks; report and logs: {output}", flush=True)
    try:
        report["tools"]["python"] = tool("Python", sys.executable)
        # POSIX sh has no portable version switch; its executable hash and
        # resolved path identify the interpreter without executing a probe.
        report["tools"]["sh"] = tool("shell", "sh", version=False)
        # The metadata fixtures also compile tiny native target stand-ins
        # through the actual CMake installation graph.
        report["tools"]["cc"] = tool("C compiler", args.cc)
        report["tools"]["cxx"] = tool("C++ compiler", args.cxx)
        if {"metadata", "filesystem", "exec", "credential-pam"} & set(profiles):
            report["tools"]["cmake"] = tool("CMake", args.cmake)
        if "credential-pam" in profiles:
            report["tools"]["ctest"] = tool("CTest",
                str(Path(report["tools"]["cmake"]["path"]).with_name("ctest")))
        if "metadata" in profiles:
            report["tools"]["clang"] = tool("native Clang", args.clang)
        if "packages" in profiles:
            report["tools"]["dpkg"] = tool("Debian package manager", "/usr/bin/dpkg")
            report["tools"]["dpkg-deb"] = tool("Debian archive inspector", "/usr/bin/dpkg-deb")
        before = source_state(profiles)
        (output / "sources-before.json").write_text(json.dumps(before, indent=2, sort_keys=True) + "\n")
        environment = dict(os.environ)
        for name in ("STARTUP_MOUNT_ONLY", "GUEST_METADATA_SANITIZE", "EXEC_ATTEMPTS_SANITIZE",
                      "EXEC_PROTOCOL_SANITIZE", "STARTUP_DIRECTORIES_SANITIZE", "FILESYSTEM_OBJECT_SANITIZE", "FILESYSTEM_AUTHORITY_SANITIZE",
                     "SHARED_PATH_SANITIZE", "GETATTRLIST_METADATA_SANITIZE", "CREDENTIAL_CLIENT_SANITIZE",
                     "IMAGE_GENERATION_AUTHORITY_SANITIZE", "PROCESS_FILESYSTEM_SANITIZE", "OPEN_DESCRIPTION_SANITIZE", "SANITIZE",
                     "DARLING_CCTOOLS_POLICY_SOURCE_ROOT", "DARLING_RUNTIME_SUPPORT_POLICY_SOURCE_ROOT",
                     "DARLING_TERMINFO_SOURCE_ROOT", "DARLING_RUNTIME_METADATA_EVIDENCE",
                     "DARLING_RESOURCE_POLICY_SOURCE_ROOT", "DARLING_RESOURCE_SOURCE_ROOT",
                     "DARLING_RESOURCE_METADATA_EVIDENCE",
                     "DSERVER_IMAGE_PUBLISHER_ROOT"):
            environment.pop(name, None)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        for key, variable in (("cc", "CC"), ("cxx", "CXX"), ("cmake", "CMAKE")):
            if key in report["tools"]:
                environment[variable] = report["tools"][key]["path"]
                if key != "cmake":
                    environment[variable + "_FOR_BUILD"] = report["tools"][key]["path"]
        if args.sanitize:
            for name in ("GUEST_METADATA_SANITIZE", "EXEC_ATTEMPTS_SANITIZE", "EXEC_PROTOCOL_SANITIZE",
                          "STARTUP_DIRECTORIES_SANITIZE", "FILESYSTEM_OBJECT_SANITIZE", "FILESYSTEM_AUTHORITY_SANITIZE",
                         "SHARED_PATH_SANITIZE", "GETATTRLIST_METADATA_SANITIZE"):
                environment[name] = "1"
        selected = cases(profiles, report["tools"], args.sanitize)
        with ThreadPoolExecutor(max_workers=args.jobs) as executor:
            futures = [executor.submit(run_case, case, environment, output, args.timeout) for case in selected]
            report["tests"] = [future.result() for future in futures]
        after = source_state(profiles)
        (output / "sources-after.json").write_text(json.dumps(after, indent=2, sort_keys=True) + "\n")
        report["source_stable"] = before == after
        for name in ("before", "after"):
            path = output / ("sources-" + name + ".json")
            report["sources_" + name] = {"file": path.name, "sha256": digest(path)}
        if not report["source_stable"]:
            report["error"] = "Selected source bytes or repository heads changed while checks ran."
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
    report["passed"] = (bool(report["tests"]) and report["source_stable"] and
                        all(case["status"] == "passed" for case in report["tests"]) and
                        "error" not in report)
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if "error" in report:
        print("ERROR: " + report["error"], file=sys.stderr)
    passed = sum(case["status"] == "passed" for case in report["tests"])
    print(f"LOCAL_CHECKS passed={passed}/{len(report['tests'])} source_stable={report['source_stable']} "
          "runtime_qualified=false", flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
