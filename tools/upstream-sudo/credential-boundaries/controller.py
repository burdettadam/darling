"""Linux event controller for one intentionally identified fixture fork.

The public CLI is run.py. Native controls use this module with an explicit ELF
fixture; that exercises the mechanism and supplies no guest qualification.
No tracee memory, registers, instructions or private RPC state are inspected.
"""
import ctypes
import hashlib
import os
from pathlib import Path
import select
import signal
import socket
import stat
import struct
import time

MAGIC = 0x44434231
VERSION = 1
GROUPS = 32
WORDS = 12 + GROUPS
NONCE = 64
SIZE = WORDS * 4 + NONCE
MAIN, CHILD_CHANNEL, WORKER, CHANGED, CHILD, PARENT, ERROR = range(1, 8)
# Match enum cb_error_stage in protocol.h. A fixture-level rejection is not
# a transport failure or successful observation of a credential transition.
ENTRY, GROUP_SETUP, THREAD, PROTOCOL, FORK, MUTATION, WAIT, FINAL = range(1, 9)
ERROR_STAGES = {
    ENTRY: "entry", GROUP_SETUP: "group-setup", THREAD: "thread",
    PROTOCOL: "protocol", FORK: "fork", MUTATION: "mutation",
    WAIT: "wait", FINAL: "final",
}
PTRACE_CONT = 7
PTRACE_SETOPTIONS = 0x4200
PTRACE_GETEVENTMSG = 0x4201
PTRACE_SEIZE = 0x4206
TRACEFORK = 1 << 1
EXITKILL = 1 << 20
EVENT_FORK = 1
EVENT_STOP = 128
WALL = 0x40000000

_libc = ctypes.CDLL(None, use_errno=True)
_ptrace = _libc.ptrace
_ptrace.restype = ctypes.c_long
_ptrace.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]


class Failure(RuntimeError):
    def __init__(self, message, status="failed"):
        super().__init__(message)
        self.status = status


def trace(request, pid, data=0):
    pointer = ctypes.c_void_p(data) if isinstance(data, int) else data
    ctypes.set_errno(0)
    if _ptrace(request, pid, None, pointer) == -1:
        error = ctypes.get_errno()
        raise OSError(error, f"ptrace request {request:#x} for bound pid {pid}: {os.strerror(error)}")


def checked_newborn(value, parent):
    if value <= 1 or value > 0x7fffffff or value in (parent, os.getpid()):
        raise Failure("Kernel event did not identify a distinct positive newborn PID")
    return value


def bounded_read(path, maximum=4 * 1024 * 1024):
    with open(path, "rb") as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise Failure(f"Metadata exceeds the bound: {path}")
    return data


def file_identity(path):
    """Hash a public file object, checking that it did not change while read."""
    with open(path, "rb", buffering=0) as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > 128 * 1024 * 1024:
            raise Failure(f"Expected a regular image: {path}")
        digest = hashlib.sha256()
        header = stream.read(32)
        digest.update(header)
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, key) != getattr(after, key) for key in fields):
        raise Failure(f"Image changed while hashing: {path}")
    return {"device": before.st_dev, "inode": before.st_ino,
            "mode": before.st_mode, "size": before.st_size,
            "sha256": digest.hexdigest(), "header": header.hex()}


def process(pid, tid=None):
    tid = pid if tid is None else tid
    root = Path(f"/proc/{pid}/task/{tid}")
    values = {}
    for line in bounded_read(root / "status", 65536).decode().splitlines():
        key, sep, value = line.partition(":")
        if sep:
            values[key] = value.strip()
    raw_stat = bounded_read(root / "stat", 65536).decode()
    end = raw_stat.rfind(") ")
    fields = raw_stat[end + 2:].split()
    if end < 0 or int(raw_stat.split("(", 1)[0]) != tid or len(fields) < 20:
        raise Failure("Malformed native process identity")
    ns = {name: os.stat(root / "ns" / name).st_ino for name in ("pid", "mnt", "user")}
    out = {"pid": int(values["Pid"]), "tgid": int(values["Tgid"]),
           "parent_pid": int(values["PPid"]), "starttime": int(fields[19]),
           "nspid": [int(x) for x in values["NSpid"].split()],
           "nstgid": [int(x) for x in values["NStgid"].split()],
           "uid": [int(x) for x in values["Uid"].split()],
           "gid": [int(x) for x in values["Gid"].split()],
           "groups": sorted(int(x) for x in values["Groups"].split()),
           "tracer_pid": int(values["TracerPid"]), "namespaces": ns,
           "capabilities": {key: values[key] for key in ("CapInh", "CapPrm", "CapEff", "CapAmb")}}
    if (out["pid"] != tid or out["tgid"] != pid or not out["nspid"] or
            len(out["nspid"]) != len(out["nstgid"]) or any(x <= 0 for x in out["nspid"])):
        raise Failure("Native PID/TID namespace identity does not match")
    return out


def mapped_image(pid, expected):
    """Bind the actual mapped object by full hash, not a lower inode/basename.

    Overlay inodes may differ from the staged lower. Opening map_files refers to
    the mapped file, including sealed memfd images. If access is restricted, an
    absolute path through the process root is accepted only after its device and
    inode exactly match the map entry. No process memory is read.
    """
    matches = {}
    examined = set()
    for line in bounded_read(f"/proc/{pid}/maps").decode().splitlines():
        fields = line.split(None, 5)
        if len(fields) != 6 or "x" not in fields[1]:
            continue
        address, _, _, device, inode, pathname = fields
        major, minor = (int(x, 16) for x in device.split(":"))
        key = (os.makedev(major, minor), int(inode))
        if key[1] == 0 or key in examined:
            continue
        examined.add(key)
        candidates = [(f"/proc/{pid}/map_files/{address}", "map_files")]
        if pathname.startswith("/") and not pathname.endswith(" (deleted)"):
            candidates.append((f"/proc/{pid}/root{pathname}", "process_root"))
        for path, route in candidates:
            try:
                with open(path, "rb", buffering=0) as stream:
                    native = os.fstat(stream.fileno())
                    header = stream.read(32)
                if (native.st_dev, native.st_ino) != key:
                    continue
                if header.hex() != expected["header"]:
                    continue
                item = file_identity(path)
                if (item["device"], item["inode"]) != key:
                    raise Failure("Mapped image changed while binding its file")
                if item["sha256"] == expected["sha256"]:
                    item.update({"path": pathname, "read_route": route})
                    matches[key] = item
                break
            except (OSError, ValueError):
                continue
    if len(matches) != 1:
        raise Failure("Expected exactly one mapped file object with the complete fixture image hash")
    return next(iter(matches.values()))


def decode(data, nonce):
    if len(data) != SIZE or data[WORDS * 4:] != nonce.encode("ascii"):
        raise Failure("Fixture record length or exclusive nonce mismatch")
    values = struct.unpack(f"!{WORDS}I", data[:WORDS * 4])
    if values[:2] != (MAGIC, VERSION) or values[2] not in range(MAIN, ERROR + 1):
        raise Failure("Unrecognized fixture record")
    if values[2] == ERROR and (values[11] not in ERROR_STAGES or not values[3]):
        raise Failure("Invalid fixture rejection stage or error")
    count = values[10]
    if count > GROUPS:
        if values[2] != ERROR or count != 0xffffffff:
            raise Failure("Fixture group count exceeds the fixed record")
        groups = []
    else:
        groups = list(values[12:12 + count])
        if any(values[12 + count:]):
            raise Failure("Fixture record has nonzero unused group fields")
    return {"kind": values[2], "error": values[3], "pid": values[4], "tid": values[5],
            "ruid": values[6], "euid": values[7], "rgid": values[8], "egid": values[9],
            "count": count, "detail": values[11], "groups": groups}


def expect_state(record, uid, gid, changed):
    wanted = (uid, uid if changed else 0, gid, gid if changed else 0)
    actual = tuple(record[x] for x in ("ruid", "euid", "rgid", "egid"))
    groups = [gid] if changed else [0, gid]
    if record["error"] or actual != wanted or sorted(record["groups"]) != sorted(groups):
        raise Failure(f"Credential observation differs from the {'changed' if changed else 'pre-fork'} state")


class Controller:
    def __init__(self, listener, nonce, expected_native, image, loader, argv,
                 timeout=40, change_timeout=5):
        self.listener = listener
        self.listener.setblocking(False)
        self.nonce = nonce
        self.native = expected_native
        self.image = image
        self.loader = loader
        self.argv = argv
        self.deadline = time.monotonic() + timeout
        self.change_timeout = change_timeout
        self.started_ns = time.monotonic_ns()
        self.launcher = None
        self.channels = {}
        self.bound = {}
        self.traced = set()
        self.stopped = set()
        self.exits = {}
        self.main_pid = None
        self.child_pid = None
        self.child_released = False
        self.report = {"status": "failed", "stage": "connect", "events": [],
                       "native_expected": expected_native, "observations": {},
                       "cleanup": {"completed": False}}

    def event(self, name, **values):
        self.report["stage"] = name
        self.report["events"].append({"event": name,
            "elapsed_ns": time.monotonic_ns() - self.started_ns, **values})

    def native_state(self, item):
        if (item["uid"] != [self.native["uid"]] * 4 or
                item["gid"] != [self.native["gid"]] * 4 or
                item["groups"] != self.native["groups"] or
                any(int(item["capabilities"][k], 16) for k in ("CapPrm", "CapEff", "CapAmb"))):
            raise Failure("Fixture crossed the ordinary native credential boundary")

    def bind(self, pid, record, tracer=0, parent=None):
        if pid <= 1 or pid == os.getpid() or pid in self.bound:
            raise Failure("Invalid or duplicate fixture process identity")
        pidfd = os.pidfd_open(pid, 0)
        # A kernel-observed fork child is already an authorized fixture target.
        # An endpoint peer is not: never signal it if its complete binding fails.
        if parent is not None:
            self.bound[pid] = {"pidfd": pidfd, "identity": None}
        try:
            item = self._bind_identity(pid, record, tracer, parent)
        except BaseException:
            if parent is None:
                os.close(pidfd)
            raise
        self.bound[pid] = {"pidfd": pidfd, "identity": item}
        return item

    def _bind_identity(self, pid, record, tracer, parent):
        item = process(pid)
        self.native_state(item)
        if item["tracer_pid"] != tracer or item["nspid"] != item["nstgid"]:
            raise Failure("Fixture leader is already traced or has a mismatched namespace identity")
        if record is not None and (item["nspid"][-1] != record["pid"] or record["tid"] != record["pid"]):
            raise Failure("Public main-thread identity does not map to the exact native leader TID")
        if parent is not None:
            original = self.bound[parent]["identity"]
            if (item["parent_pid"] != parent or item["namespaces"] != original["namespaces"] or
                    len(item["nspid"]) != len(original["nspid"]) or item["starttime"] < original["starttime"]):
                raise Failure("Kernel-observed newborn does not belong to the bound fixture namespace")
        command = bounded_read(f"/proc/{pid}/cmdline", 65536).split(b"\0")
        while command and command[-1] == b"":
            command.pop()
        if command != [os.fsencode(x) for x in self.argv]:
            raise Failure("Fixture executable arguments do not match the exclusive invocation")
        actual_loader = file_identity(f"/proc/{pid}/exe")
        if actual_loader["sha256"] != self.loader["sha256"] or actual_loader["mode"] & 0o6000:
            raise Failure("Native executable differs from the checked non-set-ID loader")
        item["loader"] = actual_loader
        item["mapped_image"] = mapped_image(pid, self.image)
        item["argv_sha256"] = hashlib.sha256(b"\0".join(command)).hexdigest()
        return item

    def recheck(self, pid, tracer):
        before = self.bound[pid]["identity"]
        if before is None:
            raise Failure("Process was never fully bound")
        if select.select([self.bound[pid]["pidfd"]], [], [], 0)[0]:
            raise Failure("Bound fixture exited before the ordered observation")
        after = process(pid)
        self.native_state(after)
        for field in ("pid", "tgid", "starttime", "nspid", "nstgid", "namespaces", "uid", "gid", "groups", "capabilities"):
            if after[field] != before[field]:
                raise Failure(f"Bound fixture identity changed: {field}")
        if after["tracer_pid"] != tracer:
            raise Failure("Bound fixture tracer identity changed")
        if file_identity(f"/proc/{pid}/exe") != before["loader"]:
            raise Failure("Bound native executable changed")
        if mapped_image(pid, self.image) != before["mapped_image"]:
            raise Failure("Bound mapped fixture changed")
        return after

    def worker_identity(self, record):
        if record["pid"] != self.bound[self.main_pid]["identity"]["nspid"][-1] or record["tid"] == record["pid"]:
            raise Failure("Credential changer is not a distinct existing fixture thread")
        matches = []
        for path in Path(f"/proc/{self.main_pid}/task").iterdir():
            try:
                item = process(self.main_pid, int(path.name))
            except FileNotFoundError:
                continue
            if item["nspid"][-1] == record["tid"]:
                matches.append(item)
        if len(matches) != 1:
            raise Failure("Changer thread does not have one exact native TID mapping")
        item = matches[0]
        self.native_state(item)
        main = self.bound[self.main_pid]["identity"]
        if (item["namespaces"] != main["namespaces"] or item["nstgid"] != main["nstgid"] or
                len(item["nspid"]) != len(main["nspid"]) or item["tracer_pid"]):
            raise Failure("Changer thread namespace or tracer mismatch")
        return item

    def exited(self, pid, status):
        code = os.waitstatus_to_exitcode(status)
        self.exits[pid] = code
        self.traced.discard(pid)
        self.stopped.discard(pid)
        if self.launcher is not None and self.launcher.pid == pid:
            self.launcher.returncode = code
        self.event("native-exit", pid=pid, status=code)

    def poll_exits(self):
        for pid in list(self.traced - self.stopped):
            waited, status = os.waitpid(pid, os.WNOHANG | WALL)
            if not waited:
                continue
            if os.WIFEXITED(status) or os.WIFSIGNALED(status):
                self.exited(pid, status)
            elif os.WIFSTOPPED(status) and status >> 16 == 0 and os.WSTOPSIG(status) not in (signal.SIGSTOP, signal.SIGTRAP):
                delivered = os.WSTOPSIG(status)
                self.event("forward-native-signal", pid=pid, signal=delivered)
                trace(PTRACE_CONT, pid, delivered)
            else:
                self.stopped.add(pid)
                raise Failure("Unexpected native trace stop outside the selected fork event")

    def check_deadline(self, deadline, status="failed"):
        if time.monotonic() >= min(deadline, self.deadline):
            raise Failure("Bounded event deadline expired; ordering was not established", status)
        self.poll_exits()

    def launcher_ended(self):
        if self.launcher is None or self.launcher.pid in self.traced:
            return False
        return self.launcher.poll() is not None

    def receive(self, channel, deadline=None, timeout_status="failed"):
        limit = self.deadline if deadline is None else deadline
        data = bytearray()
        while len(data) != SIZE:
            if select.select([channel], [], [], 0)[0]:
                chunk = channel.recv(SIZE - len(data))
                if not chunk:
                    raise Failure("Fixture channel closed before a complete record")
                data.extend(chunk)
                continue
            self.check_deadline(limit, timeout_status)
            if self.launcher_ended():
                raise Failure("Guest command exited before the required fixture record", "not_reached" if not self.traced else "failed")
            time.sleep(0.005)
        result = decode(bytes(data), self.nonce)
        if result["kind"] == ERROR:
            self.report["observations"]["fixture_error"] = result
            stage = ERROR_STAGES[result["detail"]]
            self.event(f"fixture-{stage}-rejected")
            raise Failure(f"Guest fixture rejected {stage} (stage {result['detail']}, errno {result['error']})",
                          "not_reached" if result["detail"] in (ENTRY, GROUP_SETUP, THREAD)
                          and not self.traced else "failed")
        return result

    def accept(self):
        while not select.select([self.listener], [], [], 0)[0]:
            self.check_deadline(self.deadline)
            if self.launcher_ended():
                raise Failure("Guest command exited before its identified endpoint", "not_reached")
            time.sleep(0.005)
        channel, _ = self.listener.accept()
        channel.setblocking(False)
        pid, uid, gid = struct.unpack("3i", channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if uid != self.native["uid"] or gid != self.native["gid"]:
            channel.close()
            raise Failure("Endpoint native peer credentials differ from the ordinary caller")
        try:
            item = self.receive(channel)
        except BaseException:
            channel.close()
            raise
        role = item["kind"]
        if role not in (MAIN, CHILD_CHANNEL, WORKER) or role in self.channels:
            channel.close()
            raise Failure("Unexpected or duplicate fixture endpoint role")
        self.channels[role] = channel
        if role == MAIN:
            if self.main_pid is not None or self.channels.keys() != {MAIN}:
                raise Failure("Main thread must establish the first endpoint")
            expect_state(item, self.native["uid"], self.native["gid"], False)
            if item["detail"] != stat.S_IFREG | 0o6755:
                raise Failure("Guest did not validate the root-owned set-ID fixture metadata", "not_reached")
            self.main_pid = pid
            self.report["parent_identity"] = self.bind(pid, item)
        else:
            if pid != self.main_pid:
                raise Failure("Fixture role connected from a different native process")
            expect_state(item, self.native["uid"], self.native["gid"], False)
            if role == WORKER:
                self.report["worker_identity"] = self.worker_identity(item)
            elif item["pid"] != self.bound[pid]["identity"]["nspid"][-1] or item["tid"] != item["pid"]:
                raise Failure("Pre-fork child channel was not opened by the bound main thread")
        self.report["observations"][str(role)] = item
        self.event("endpoint-bound", role=role, pid=pid)

    def wait_stop(self, pid, event, deadline=None):
        deadline = self.deadline if deadline is None else deadline
        while True:
            waited, status = os.waitpid(pid, os.WNOHANG | WALL)
            if waited:
                if os.WIFEXITED(status) or os.WIFSIGNALED(status):
                    self.exited(pid, status)
                    raise Failure("Fixture exited before the required native stop")
                self.stopped.add(pid)
                if not os.WIFSTOPPED(status) or os.WSTOPSIG(status) != signal.SIGTRAP or status >> 16 != event:
                    raise Failure("Required kernel fork/newborn stop was not observed")
                return
            if time.monotonic() >= deadline:
                raise Failure("Native fork stop was not reached before the deadline")
            if self.launcher_ended():
                raise Failure("Guest command ended before the native fork stop")
            time.sleep(0.005)

    def execute(self, launcher):
        self.launcher = launcher
        try:
            for _ in range(3):
                self.accept()
            self.recheck(self.main_pid, 0)
            trace(PTRACE_SEIZE, self.main_pid, TRACEFORK | EXITKILL)
            self.traced.add(self.main_pid)
            self.recheck(self.main_pid, os.getpid())
            self.event("forker-seized", pid=self.main_pid)
            self.channels[MAIN].sendall(b"F")
            self.wait_stop(self.main_pid, EVENT_FORK)
            message = ctypes.c_ulong()
            trace(PTRACE_GETEVENTMSG, self.main_pid, ctypes.byref(message))
            self.child_pid = checked_newborn(int(message.value), self.main_pid)
            self.traced.add(self.child_pid)
            # The kernel event is the authority for this newborn's identity.
            self.report["child_identity"] = self.bind(self.child_pid, None, os.getpid(), self.main_pid)
            self.wait_stop(self.child_pid, EVENT_STOP)
            self.recheck(self.child_pid, os.getpid())
            self.event("newborn-held", pid=self.child_pid)
            trace(PTRACE_SETOPTIONS, self.child_pid, EXITKILL)
            trace(PTRACE_SETOPTIONS, self.main_pid, EXITKILL)
            trace(PTRACE_CONT, self.main_pid)
            self.stopped.remove(self.main_pid)
            self.event("native-parent-resumed")
            self.channels[WORKER].sendall(b"M")
            self.event("parent-change-requested")
            changed = self.receive(self.channels[WORKER], time.monotonic() + self.change_timeout, "inconclusive")
            if changed["kind"] != CHANGED or changed["pid"] != self.report["parent_identity"]["nspid"][-1]:
                raise Failure("Parent mutation result belongs to a different process")
            if changed["tid"] != self.report["worker_identity"]["nspid"][-1]:
                raise Failure("Parent mutation result belongs to a different thread")
            expect_state(changed, self.native["uid"], self.native["gid"], True)
            self.report["observations"]["changed"] = changed
            self.recheck(self.main_pid, os.getpid())
            self.recheck(self.child_pid, os.getpid())
            self.event("parent-change-completed-while-child-held")
            trace(PTRACE_CONT, self.child_pid)
            self.stopped.remove(self.child_pid)
            self.child_released = True
            self.event("newborn-released")
            child = self.receive(self.channels[CHILD_CHANNEL])
            if child["kind"] != CHILD or child["pid"] != self.report["child_identity"]["nspid"][-1] or child["tid"] != child["pid"]:
                raise Failure("Child observation is not from the kernel-observed newborn")
            expect_state(child, self.native["uid"], self.native["gid"], False)
            self.report["observations"]["child"] = child
            self.event("child-inherited-prefork-state")
            parent = self.receive(self.channels[MAIN])
            if (parent["kind"] != PARENT or parent["pid"] != self.report["parent_identity"]["nspid"][-1] or
                    parent["tid"] != parent["pid"] or parent["detail"] != child["pid"]):
                raise Failure("Parent did not reap the exact observed child")
            expect_state(parent, self.native["uid"], self.native["gid"], True)
            self.report["observations"]["parent_final"] = parent
            self.event("parent-state-independent-and-child-reaped")
            while self.traced:
                self.check_deadline(self.deadline)
                time.sleep(0.005)
            if self.exits != {self.main_pid: 0, self.child_pid: 0}:
                raise Failure("A bound fixture process exited unsuccessfully")
            while not self.launcher_ended():
                self.check_deadline(self.deadline)
                time.sleep(0.005)
            if self.launcher.returncode != 0:
                raise Failure("The ordinary guest launcher or wrapper failed")
            self.report["status"] = "passed"
            self.event("completed")
        except (Failure, OSError, ValueError, KeyError) as error:
            self.report["status"] = error.status if isinstance(error, Failure) else "failed"
            self.report["error"] = str(error)
        finally:
            # Cleanup records exits but must not obscure the execution stage
            # that determined the result. Cleanup failure is reported separately.
            execution_stage = self.report["stage"]
            self.cleanup()
            self.report["stage"] = execution_stage
        return self.report

    def cleanup(self):
        problems = []
        successful = self.report["status"] == "passed"
        if not successful:
            for binding in self.bound.values():
                try:
                    signal.pidfd_send_signal(binding["pidfd"], signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError as error:
                    problems.append(str(error))
            for pid in self.traced - self.bound.keys():
                # This can only be the child returned by our bound parent's
                # kernel fork event if pidfd_open failed. Its trace exit has not
                # been consumed, so the owned tracee PID cannot be reused. Send
                # a real signal; a ptrace restart's signal argument is not a
                # delivery guarantee from an event-stop.
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError as error:
                    problems.append(str(error))
        deadline = time.monotonic() + 5
        def live_bound():
            return any(not select.select([item["pidfd"]], [], [], 0)[0] for item in self.bound.values())
        while (self.traced or live_bound()) and time.monotonic() < deadline:
            for pid in list(self.traced):
                try:
                    waited, status = os.waitpid(pid, os.WNOHANG | WALL)
                    if waited and (os.WIFEXITED(status) or os.WIFSIGNALED(status)):
                        self.exited(pid, status)
                    elif waited and os.WIFSTOPPED(status):
                        self.stopped.add(pid)
                        os.kill(pid, signal.SIGKILL)
                        trace(PTRACE_CONT, pid)
                        self.stopped.discard(pid)
                except ChildProcessError:
                    self.traced.discard(pid)
                except OSError as error:
                    problems.append(str(error))
            if self.traced or live_bound():
                time.sleep(0.005)
        for pid in list(self.traced):
            # Do not detach a still-live event-stopped tracee and lose EXITKILL.
            # An unconsumed exit is a failed cleanup, never a passing result.
            problems.append(f"Tracee {pid} was not reaped within the cleanup bound")
        for channel in self.channels.values():
            channel.close()
        self.listener.close()
        for pid, binding in self.bound.items():
            try:
                if not select.select([binding["pidfd"]], [], [], 0)[0]:
                    problems.append(f"Bound fixture {pid} is still alive")
            finally:
                os.close(binding["pidfd"])
        self.report["native_exits"] = {str(pid): code for pid, code in self.exits.items()}
        self.report["cleanup"] = {"completed": not problems and not self.traced,
                                  "problems": problems}
        if problems or self.traced:
            self.report["status"] = "failed"
