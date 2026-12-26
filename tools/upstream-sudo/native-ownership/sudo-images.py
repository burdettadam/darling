"""Include the isolated build's signed images in a private CLI installation before publication.

The build owner streams regular-file bytes. The installer never opens a stage
path or imports stage code. This component provides no set-ID authority.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import sys

here = Path(__file__).resolve().parent
recipe = here.parent if here.name == "native-ownership" else here / "tools/upstream-sudo"
profile = runpy.run_path(str(recipe / "isolated_policy.py"))
POLICY, INCLUDES, SAMPLE = (profile[key] for key in ("POLICY", "INCLUDES", "SAMPLE"))
LINKS = profile["LINKS"]
COMPONENT = "sudo-images"
CONFIG = "opt/sudo-upstream/etc/sudo.conf"
SERVICE = "private/etc/pam.d/sudo"
MAX_BYTES = 128 * 1024 * 1024
REQUIRED = {"opt/sudo-upstream/" + name for name in ("bin/sudo", "sbin/visudo", "libexec/sudo/sudoers.so")}
REQUIRED.update(str(PurePosixPath(name).with_name(target)) for name, target in LINKS.items())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def send(work, source, stream):
    api = runpy.run_path(str(Path(__file__).resolve().parents[1] / "pam-contracts/inputs.py"))
    stage = work / "sudo-stage"
    receipt = api["acceptance"].source_receipt(work, source)
    if receipt["status"] != "passed":
        raise ValueError(receipt["reason"])
    _, signed, configuration = api["signed_sudo_inputs"](work / "sudo-build", receipt["sha256"], [("stage", stage)])
    api["check_install_links"](stage, signed)
    if "/" + CONFIG in signed:
        raise ValueError("sudo.conf is not an executable image")
    for name, expected in sorted({**signed, "/" + CONFIG: configuration["sha256"],
                                  "/" + SAMPLE: profile["SAMPLE_SHA256"]}.items()):
        path = api["pam_policy"].plain_path(stage, name[1:])
        with path.open("rb") as file:
            data = file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or digest(data) != expected:
            raise ValueError("changed or oversized signed image")
        stream.write(f"{name[1:]} {len(data)} {expected}\n".encode("ascii"))
        stream.write(data)
    stream.write(b"END\n")


def receive(stream):
    images = {}
    remaining = MAX_BYTES
    while True:
        line = stream.readline(512)
        if line == b"END\n":
            break
        match = re.fullmatch(rb"(opt/sudo-upstream/[A-Za-z0-9_+./-]+) ([1-9][0-9]{0,8}) ([a-f0-9]{64})\n", line)
        if not match:
            raise ValueError("invalid image record")
        name, size, expected = (part.decode("ascii") for part in match.groups())
        path = PurePosixPath(name)
        if str(path) != name or ".." in path.parts or len(path.parts) > 8 or name in images:
            raise ValueError("invalid image path")
        if any(path.is_relative_to(item) for item in (POLICY, INCLUDES)):
            raise ValueError("reserved policy path")
        if any(path.is_relative_to(item) for item in LINKS):
            raise ValueError("reserved installation link")
        remaining -= int(size)
        if remaining < 0 or len(images) >= 64:
            raise ValueError("image budget exceeded")
        data = stream.read(int(size))
        if name == SAMPLE and expected != profile["SAMPLE_SHA256"]:
            raise ValueError("unexpected distribution sample")
        if len(data) != int(size) or digest(data) != expected or (
                name not in (CONFIG, SAMPLE) and not data.startswith(b"\xcf\xfa\xed\xfe")):
            raise ValueError("invalid image payload")
        images[name] = data
    if stream.read(1) or not (REQUIRED | {CONFIG, SAMPLE}).issubset(images):
        raise ValueError("invalid or incomplete image stream")
    return images


def install(base, images, parser):
    prefix = base / "installed/usr"
    tree = prefix / "libexec/darling"
    metadata = prefix / "share/darling/guest-metadata"
    plan = json.loads((base / "plan.json").read_bytes())
    generation = metadata / "generation.manifest"
    original = generation.read_bytes()
    catalogs = parser["manifest_entries"](original)
    if (digest(original) != plan["declarations_sha256"] or COMPONENT in plan["components"] or
            sorted(catalogs) != sorted(c + ".json" for c in plan["components"])):
        raise ValueError("unexpected base declarations")
    with parser["opened"](metadata, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW) as fd:
        existing = parser["declarations"](catalogs, fd)
    old_files = json.loads((metadata / "payloads.manifest").read_bytes())["files"]
    if os.path.lexists(tree / "opt/sudo-upstream") or (tree / "opt").is_symlink():
        raise ValueError("unexpected sudo installation or opt link")
    images = images.copy()
    images[POLICY] = images.pop(SAMPLE)
    directories = {str(d) for name in images for d in PurePosixPath(name).parents if str(d) != "."}
    directories.add(INCLUDES)
    if directories.intersection(images):
        raise ValueError("image directory conflict")
    # The service comes only from the commit-checked installer, never the
    # ordinary build stream. Do not override a preinstalled service.
    policy = runpy.run_path(str(base / "program/tools/upstream-sudo/pam_policy.py"))
    service = policy["plain_path"](tree, SERVICE)
    if SERVICE in existing or os.path.lexists(service):
        raise ValueError("unexpected existing sudo PAM service")
    for parent in PurePosixPath(SERVICE).parents:
        if str(parent) == ".":
            break
        entry = existing.get(str(parent))
        if not entry or entry["type"] != "directory" or not (tree / parent).is_dir():
            raise ValueError("missing declared PAM service directory")
    images = {**images, SERVICE: policy["policy_bytes"]()}
    if "opt" in existing:
        if existing["opt"]["type"] != "directory" or not (tree / "opt").is_dir():
            raise ValueError("unexpected opt entry")
        directories.remove("opt")
    entries = []
    modes = {CONFIG: 0o644, SERVICE: 0o644, POLICY: 0o440, INCLUDES: 0o750}
    for name in sorted(directories | set(images)):
        path = tree / name
        if name in directories:
            path.mkdir()
            kind = "directory"
        else:
            with path.open("xb") as out:
                out.write(images[name])
            kind = "file"
        # The fixed upstream recipe declares guest mode separately from
        # native backing. No mode or owner is accepted from the stream.
        native = modes.get(name, 0o755 if kind == "directory" else 0o555)
        path.chmod(native)
        mode = "4755" if name == "opt/sudo-upstream/bin/sudo" else f"{native:04o}"
        entries.append(dict(path=name, type=kind, uid=0, gid=0, mode=mode))
    # Both targets are required signed files. Only the fixed recipe supplies
    # link destinations. Create links last, outside all chmod operations.
    for name, target in LINKS.items():
        (tree / name).symlink_to(target)
        entries.append(dict(path=name, type="symlink", uid=0, gid=0, mode="0777", target=target))
    entries.sort(key=lambda entry: entry["path"])
    catalog = dict(format=1, kind="darling-guest-metadata-declarations", component=COMPONENT,
                   coverage="partial", runtime_admitted=False, entries=entries)
    data = (json.dumps(catalog, separators=(",", ":")) + "\n").encode("ascii")
    filename = COMPONENT + ".json"
    with (metadata / filename).open("xb") as out:
        out.write(data)
    catalogs[filename] = digest(data)
    generation.write_bytes(original.splitlines(keepends=True)[0] + b"".join(
        f"{catalogs[name]} {name}\n".encode("ascii") for name in sorted(catalogs)))
    plan["components"] = sorted([*plan["components"], COMPONENT])
    plan["declarations_sha256"] = digest(generation.read_bytes())
    _, payloads = parser["produce"](tree, metadata, plan["declarations_sha256"])
    new_files = json.loads((metadata / "payloads.manifest").read_bytes())["files"]
    if [row for row in new_files if row["path"] not in images] != old_files:
        raise ValueError("base payload changed during composition")
    with (base / "combined.json").open("x") as out:
        json.dump(plan, out)
    return len(existing) + len(entries), plan["declarations_sha256"], payloads


if __name__ == "__main__":
    if sys.argv[1:] == ["send"] and os.geteuid() != 0:
        send(Path(os.environ["SUDO_DARLING_EXPERIMENT"]), os.environ["GITHUB_SHA"], sys.stdout.buffer)
    elif sys.argv[1:] == ["install"] and os.geteuid() == 0:
        base = Path(__file__).resolve().parents[1]
        if not re.fullmatch(r"/root/darling-native-cli\.[a-zA-Z0-9]{8}", str(base)):
            raise SystemExit("expected private CLI installation")
        print(*install(base, receive(sys.stdin.buffer), runpy.run_path(str(base / "program/cmake/guest-metadata-payloads.py"))))
    else:
        raise SystemExit("invalid image composition invocation")
