#!/usr/bin/env python3
"""Build the actual XNU exec caller with controlled host boundaries."""
import argparse
import errno
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shlex
import socket
import struct
import subprocess
import tempfile


def extract(text, path, names):
    lines = text.splitlines(keepends=True)
    output = []
    for name in names:
        starts = [index for index, line in enumerate(lines)
                  if re.match(r"^[^\s#].*\b" + re.escape(name) + r"\(", line)]
        if len(starts) != 1:
            raise RuntimeError(f"expected one top-level definition of {name}")
        first = starts[0]
        last = next((index for index in range(first + 1, len(lines))
                     if re.fullmatch(r"};?\s*", lines[index])), None)
        if last is None:
            raise RuntimeError(f"missing top-level closing brace for {name}")
        # Bodies are copied byte-for-byte. Only include/ABI adapters live in
        # the fixture; a changed definition format fails extraction explicitly.
        output.append(f'#line {first + 1} "{path}"\n')
        output.extend(lines[first:last + 1])
        output.append("\n")
    return "".join(output)


def retirement_objects(root, work, sanitize):
    """Use the pinned Server's existing host Process fixture and extractor."""
    server = root / "src/external/darlingserver"
    host = server / "tests/host"
    subprocess.run(["python3", "-I", "-B", server / "scripts/generate-rpc-wrappers.py",
                    work / "generated/darlingserver/rpc.h", work / "rpc.internal.h", work / "rpc.c",
                    "darlingserver/rpc.h"], check=True, timeout=30)
    with (work / "declarations.inc").open("wb") as output:
        subprocess.run(["python3", "-I", "-B", host / "process-filesystem-declarations.py",
                        server / "internal-include/darlingserver/process.hpp"], stdout=output, check=True, timeout=5)
    # The two production methods now share a template in the completion
    # implementation. Extract its declaration with its body before both callers.
    completion = server / "src/process-completion.inc"
    source = completion.read_text()
    helper = re.findall(r"^template<[^\n]+>\nstatic void retirePendingExecLocked\(.*?^}\n",
                        source, re.M | re.S)
    if len(helper) != 1:
        raise RuntimeError("expected one pending exec retirement helper")
    with (work / "retirement.inc").open("wb") as output:
        output.write(helper[0].encode())
        output.flush()
        subprocess.run(["sh", host / "extract-static.sh", server / "src/process.cpp",
                        "DarlingServer::Process::cancelExecCheckout", "DarlingServer::Process::noteExecFailed"],
                       stdout=output, check=True, timeout=5)
    sources = [root / "tests/mldr/xnu_exec_retirement.cpp"]
    sources += [server / "src" / name for name in ("readable-object.cpp", "filesystem-object.cpp", "utility.cpp")]
    compiler = shlex.split(os.environ.get("CXX_FOR_BUILD", "c++"))
    subprocess.run(compiler + ["-std=c++17", "-g", "-O1", "-Wall", "-Wextra", "-Werror",
        "-Wno-attributes", "-Wno-missing-field-initializers", "-pthread", "-I.", "-isystem", "generated",
        "-I", host / "process-filesystem-stubs", "-I", host / "credentials-stubs",
        "-I", server / "duct-tape/include", "-I", server / "include", "-I", server / "internal-include",
        '-DPROCESS_FILESYSTEM_DECLARATIONS="declarations.inc"', "-c"] + sanitize + sources,
        cwd=work, check=True, timeout=30)
    return [str(work / (src.stem + ".o")) for src in sources]


def error_socket_retry(command):
    """Keep the replacement alive until the parent sees close-on-exec EOF."""
    monitor, child = socket.socketpair()
    with monitor, child, subprocess.Popen(command, stdin=subprocess.PIPE,
                                          pass_fds=(child.fileno(),)) as proc:
        try:
            monitor.settimeout(5)
            proc.stdin.write(struct.pack("@i", child.fileno()))
            proc.stdin.flush()
            child.close()
            monitor.sendall(b"\0")
            expected = struct.pack("@i", errno.E2BIG)
            with monitor.makefile("rb") as errors:
                if errors.read(len(expected)) != expected:
                    raise RuntimeError("missing or incorrect exec errno before retry")
                monitor.sendall(b"R")
                try:
                    extra = errors.read(1)
                except socket.timeout as exc:
                    raise RuntimeError("error socket remained open during retry") from exc
                if extra or proc.poll() is not None:
                    raise RuntimeError("expected error socket EOF before replacement exit")
            proc.stdin.write(b"Q")
            proc.stdin.flush()
            if proc.wait(timeout=5):
                raise RuntimeError("replacement failed after error socket EOF")
        except BaseException:
            proc.kill()
            raise
    print("PASS: error socket survived E2BIG and closed on successful retry")


def monitor_wait_objects(root, work, cc, sanitize):
    """Compile the pinned wait path with Darwin constants, separate from host libc."""
    xnu = root / "src/external/xnu"
    src = xnu / "darling/src/libsystem_kernel/emulation/src"
    shim = work / "wait-include"
    headers = shim / "darling/emulation"
    for name in ("linux_premigration/signal/sigexc.h", "other/mach/lkm.h"):
        (headers / name).parent.mkdir(parents=True, exist_ok=True)
        (headers / name).touch()
    (shim / "darlingserver").mkdir()
    (shim / "darlingserver/rpc.h").write_text(
        "#include <stdbool.h>\nint dserver_rpc_stopped_at_start(int, bool *);\n")
    (shim / "sys").mkdir()
    signals = (xnu / "bsd/sys/signal.h").read_text()
    constants = re.findall(r"^#define\s+SIG[A-Z0-9]+\s+[0-9]+\b", signals, re.M)
    (shim / "sys/signal.h").write_text("typedef unsigned int sigset_t;\n" +
        "\n".join(constants) + "\n#define SIGIOT SIGABRT\n")
    (shim / "sys/errno.h").symlink_to(xnu / "bsd/sys/errno.h")
    objects = []
    for unit in ("conversion/process/wait4", "conversion/signal/duct_signals",
                 "conversion/errno", "xnu_syscall/bsd/impl/process/wait4",
                 "linux_premigration/misc/ioctl", "xnu_syscall/bsd/impl/select/pselect"):
        output = work / (unit.replace("/", "_") + ".o")
        subprocess.run(shlex.split(cc) + sanitize + [
            "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-Wno-override-init",
            "-Wno-sign-compare", "-Wno-attributes", "-Ulinux", "-D__DARWIN_UNIX03=1",
            "-D__DARWIN_C_LEVEL=200809L", f"-I{shim}", f"-I{work}",
            "-c", str(src / (unit + ".c")), "-o", str(output),
        ], check=True, timeout=15)
        objects.append(str(output))
    return objects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    parser.add_argument("--execve-source", type=Path)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--xnu-wait", action="store_true",
                        help="use XNU wait4 and pselect for child and event waits under sudo's monitor")
    parser.add_argument("--selected-retry", action="store_true",
                        help="exercise the selected ordinary caller and real environment capture")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sudo-monitor", action="store_true",
                      help="check terminal exec failure and a separate retry under sudo monitor callbacks")
    mode.add_argument("--error-socket", action="store_true",
                      help="check exec errno delivery and close-on-exec during selected retry")
    mode.add_argument("--observe-retry", action="store_true",
                      help="require an independent Linux x86_64 exec return on the selected retry")
    args = parser.parse_args()
    if args.xnu_wait and not args.sudo_monitor:
        parser.error("--xnu-wait requires --sudo-monitor")
    if args.sudo_monitor:
        if not os.environ.get("SUDO_SRC") or not os.environ.get("SUDO_HOST_BUILD"):
            parser.error("--sudo-monitor requires SUDO_SRC and SUDO_HOST_BUILD")
    if args.observe_retry and not args.selected_retry:
        parser.error("--observe-retry requires --selected-retry")
    if args.error_socket and not args.selected_retry:
        parser.error("--error-socket requires --selected-retry")
    root = (args.source_root or Path(__file__).resolve().parents[2]).resolve()
    xnu_include = root / "src/external/xnu/darling/src/libsystem_kernel/emulation/include"
    source = (args.execve_source or root /
              "src/external/xnu/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c").resolve()
    data = source.read_bytes()
    text = data.decode("utf-8")
    # This selects only the fixture's old/new RPC signatures for a historical
    # comparison. The selected sys_execve and helper bodies remain unchanged.
    protocol = int("#include <darlingserver/exec-transition.h>" in text)
    if "dserver_exec_image_format(" in text:
        protocol = 2
    names = ("istext", "env_has_name", "env_value", "env_append",
             "android_ld_library_path", "sys_execve")
    if "dserver_rpc_exec_cancel(" in text:
        protocol = 3
        names = names[:-1] + ("retire_exec_checkout", "sys_execve")
    if "static int capture_standard_descriptors(" in text:
        names = names[:-1] + ("capture_standard_descriptors", names[-1])
    if "static int relocate_exec_descriptor(" in text:
        names = names[:-1] + ("relocate_exec_descriptor", names[-1])
    if "static void notify_exec_failure(" in text:
        names = names[:-1] + ("notify_exec_failure", names[-1])
    if "static long execve_impl(" in text:
        names = names[:-1] + ("execve_impl", names[-1])
    if "long sys_execve_with_spawn_options(" in text:
        names = names[:-1] + ("sys_execve_with_spawn_options", names[-1])
    checkout_disclaim = re.search(r"\bdserver_rpc_spawn_exec_checkout\([^;]*\bdisclaim\s*,", text)
    extracted = extract(text, source, names)
    print(f"SOURCE {source} sha256={hashlib.sha256(data).hexdigest()} protocol_adapter={protocol}", flush=True)
    with tempfile.TemporaryDirectory(prefix="darling-xnu-exec-") as directory:
        work = Path(directory)
        (work / "darling").mkdir()
        (work / "darling/emulation").symlink_to(xnu_include, target_is_directory=True)
        # The actual bin-preference header needs only cpu_type_t from the
        # guest SDK here. This host fixture does not compile a guest ABI.
        (work / "mach").mkdir()
        (work / "mach/machine.h").write_text("#include <stdint.h>\ntypedef int32_t cpu_type_t;\n")
        body = work / "execve.inc"
        body.write_text(extracted)
        binary = work / "test"
        command = shlex.split(args.cc) + [
            "-std=gnu11", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-Wno-unused-function", "-Wno-unused-parameter",
            f'-DXNU_EXECVE_INC="{body}"', f"-DXNU_EXEC_PROTOCOL={protocol}",
            f'-DXNU_EXEC_STANDARD_PLAN={int("dserver_exec_standard_plan_none" in text)}',
            f'-DXNU_EXEC_DISCLAIM={int(bool(checkout_disclaim))}',
            f'-DXNU_EXEC_CLASSIC={int("execve_classic_candidate(" in text)}',
            f'-DXNU_EXEC_AFFINITY={int("exec_affinity_prefs(" in text)}',
        ]
        sanitize = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"] if args.sanitize else []
        command += sanitize
        if args.observe_retry:
            command.append("-DDARLING_TEST_OBSERVED_RETRY=1")
        if args.error_socket:
            command.append("-DDARLING_TEST_EXEC_ERROR_SOCKET=1")
        if args.selected_retry:
            if "darling_readonly_prepare_exec(" not in text or "dserver_exec_standard_plan_none" not in text:
                parser.error("selected retry requires the current caller and Bind contract")
            loader = root / "src/startup/mldr"
            mldr = loader / "mldr.c"
            (work / "selected_environment.inc").write_text(
                extract(mldr.read_text(), mldr, ("read_selected_environment",)))
            config = (root / "src/include/darling-config.h.in").read_text()
            system_root = re.search(r"(?m)^#define SYSTEM_ROOT .+$", config)
            if not system_root:
                raise ValueError("missing source-tree SYSTEM_ROOT declaration")
            (work / "darling-config.h").write_text(system_root[0] + "\n")
            command += ["-iquote", str(loader), str(loader / "initial_image.c"), str(loader / "exec_target.c"),
                        str(root / "tests/mldr/stack_metadata.c")]
            # Only sysconf is needed from the guest's native library interface.
            override = work / "override/darling/emulation/linux_premigration"
            override.mkdir(parents=True)
            (override / "elfcalls_wrapper.h").write_text("long native_sysconf(int);\n")
            src = xnu_include.parent / "src"
            command += ["-DDARLING_TEST_PUBLIC_PATH_QUERIES=1", "-D__simple_snprintf=snprintf",
                        "-I" + str(work / "override"), str(src / "common/user_memory.c"),
                        str(src / "xnu_syscall/bsd/helper/misc/exec_environment.c")]
            command += retirement_objects(root, work, sanitize) + ["-Wl,--wrap=close", "-pthread", "-lstdc++"]
        command += [f"-I{work}", f"-I{xnu_include}", f"-I{root / 'src/external/darlingserver/include'}"]
        command.append(str(root / "tests/mldr/xnu_exec_transition.c"))
        if args.sudo_monitor:
            sudo = Path(os.environ["SUDO_SRC"]).resolve()
            build = Path(os.environ["SUDO_HOST_BUILD"]).resolve()
            monitor = work / "monitor.o"
            define = "-DDARLING_TEST_SUDO_MONITOR=1"
            wait_flags = []
            if args.xnu_wait:
                wait_flags = ["-Dwaitpid=monitor_waitpid", "-DDARLING_TEST_XNU_WAIT=1"]
                command += monitor_wait_objects(root, work, args.cc, sanitize)
                if not args.selected_retry:
                    command.append(str(xnu_include.parent / "src/common/user_memory.c"))
                command += [str(root / "tests/mldr/xnu_monitor_wait.c"), "-Wl,--wrap=pselect"]
            subprocess.run(shlex.split(args.cc) + sanitize + [
                *wait_flags, "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
                "-Wno-attributes", "-ffunction-sections", "-fdata-sections", define,
                f"-I{sudo / 'include'}", f"-I{build}", f"-I{build / 'src'}",
                f"-I{sudo / 'src'}", f"-I{sudo / 'lib/util'}",
                "-c", str(root / "tools/upstream-sudo/event-monitor.c"), "-o", str(monitor),
            ], check=True, timeout=30)
            command += [define, str(monitor), "-Wl,--gc-sections",
                        str(build / "lib/util/.libs/libsudo_util.a"), "-lutil", "-ldl", "-lcrypto"]
        command += ["-o", str(binary)]
        subprocess.run(command, check=True, timeout=30)
        schedules = ((), ("--reverse-retirement",)) if args.selected_retry else ((),)
        if args.observe_retry:
            controls = root / "tools/upstream-sudo/composefs-backing/test-native-exec-observer.py"
            spec = importlib.util.spec_from_file_location("selected_retry_controls", controls)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            for flags in schedules:
                module.observe_selected_retry(binary, *flags)
            return 0
        if not args.selected_retry and not args.sudo_monitor:
            result = subprocess.run([str(binary), str(work)], timeout=15)
            if result.returncode:
                return result.returncode
        for flags in schedules:
            retry = [str(binary), str(work), "--kernel-retry", *flags]
            if args.error_socket:
                error_socket_retry(retry)
                continue
            result = subprocess.run(retry, timeout=10)
            if result.returncode:
                return result.returncode
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
