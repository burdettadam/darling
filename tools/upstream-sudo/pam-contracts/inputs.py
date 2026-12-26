#!/usr/bin/env python3
"""Snapshot or verify the installed inputs of the disposable real PAM fixture.

Call only while the owner has stopped the runtime, before startup and again
before account restoration. Private account/password hashes are compared in
memory; public output contains their aggregate stage-manifest digest only.
This receipt records inputs, not guest ownership or successful authentication.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import shutil
import sys

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import acceptance
import delivery
import isolated_policy
import pam_fixture_metadata
import pam_policy


SERVICE = "darling-sudo-test"
MODULES = pam_policy.required_modules()
SUDO_IMAGES = ("/opt/sudo-upstream/bin/sudo", "/opt/sudo-upstream/sbin/visudo",
    "/opt/sudo-upstream/libexec/sudo/sudoers.so")
SUDO_CONFIGURATION = "/opt/sudo-upstream/etc/sudo.conf"
PROJECTED_SERVICE = "/private/etc/pam.d/sudo"


def json_input(path, private=False):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if (not stat.S_ISREG(metadata.st_mode) or
                (private and stat.S_IMODE(metadata.st_mode) != 0o600)):
            raise ValueError("Expected a regular receipt with the required private mode")
        data = stream.read(16 * 1024 * 1024 + 1)
    if len(data) > 16 * 1024 * 1024:
        raise ValueError("Input receipt exceeds the size bound")
    return json.loads(data), hashlib.sha256(data).hexdigest()


def visible_file(roots, name):
    """Resolve the merged guest namespace without following native symlinks."""
    relative = PurePosixPath(name)
    if not relative.is_absolute() or ".." in relative.parts or str(relative) != name:
        raise ValueError("Expected a normalized absolute guest input path")
    pending, resolved, links = list(relative.parts[1:]), [], 0
    directories = [list(roots)]
    while pending:
        part = pending.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            if not resolved:
                raise ValueError("Guest input alias escapes its root: " + name)
            resolved.pop()
            directories.pop()
            continue
        candidates = []
        for label, directory in directories[-1]:
            path = directory / part
            try:
                metadata = path.lstat()
            except FileNotFoundError:
                continue
            candidates.append((label, path, metadata.st_mode))
        if not candidates:
            if links:
                raise ValueError("A guest input alias cannot be resolved completely: " + name)
            raise FileNotFoundError("Missing guest dependency: " + name)
        label, path, mode = candidates[0]
        if stat.S_ISLNK(mode):
            links += 1
            if links > 40:
                raise ValueError("Guest input symlink loop: " + name)
            target = os.readlink(path)
            if target.startswith("/"):
                resolved, directories = [], [list(roots)]
            pending = target.split("/") + pending
            continue
        resolved.append(part)
        if not pending:
            if not stat.S_ISREG(mode):
                raise ValueError("Guest dependency is not a regular file: " + name)
            return label, path, "/" + "/".join(resolved)
        if not stat.S_ISDIR(mode):
            raise ValueError("Non-directory in guest input path: " + name)
        # Merge real directories only. A lower layer's hidden symlink must
        # never become a native ancestor when the upper layer is a directory.
        directories.append([(label, path) for label, path, mode in candidates
                            if stat.S_ISDIR(mode)])
    raise ValueError("Guest dependency is not a regular file: " + name)


def public_file(roots, name):
    source, path, resolved = visible_file(roots, name)
    return path, {"source": source, "path": resolved, "sha256": delivery.digest(path)}


def installed_fixture(stage, prefix, roots):
    manifest_path = pam_policy.plain_path(stage, "manifest.json")
    manifest, checksum = json_input(manifest_path, private=True)
    if (not isinstance(manifest, dict) or type(manifest.get("format")) is not int or
            manifest["format"] != 1 or manifest.get("installed") is not False or
            manifest.get("authentication_qualified") is not False or
            manifest.get("prefix") != str(prefix) or manifest.get("service") != SERVICE or
            manifest.get("include_sudo_service") is not True):
        raise ValueError("Expected this prefix's unqualified account stage with both PAM profiles")
    accounts = manifest.get("accounts")
    name = accounts.get("valid") if isinstance(accounts, dict) else None
    if (not isinstance(name, str) or len(name) > 24 or
            not re.fullmatch(r"darling-sudo-test-[a-z0-9-]+", name) or
            accounts != {"valid": name, "locked": name + "-locked",
                "denied_shell": name + "-shell", "unknown": name + "-unknown"}):
        raise ValueError("Expected the reserved disposable account names")
    if not isinstance(manifest.get("modules"), list) or sorted(manifest["modules"]) != sorted(MODULES):
        raise ValueError("The account stage omits or changes a required real PAM module")
    source_names = {"private/etc/" + name for name in ("passwd", "master.passwd", "group")}
    expected = pam_fixture_metadata.expectations(manifest, source_names, "private/etc/pam.d/" + SERVICE)
    files = manifest.get("files")
    if not isinstance(files, list) or len(files) != len(expected):
        raise ValueError("The account manifest omits or adds a fixture payload")
    seen, services = set(), {}
    payload = pam_policy.plain_path(stage, "stage")
    for item in files:
        name = item["path"]
        if name in seen or name not in expected:
            raise ValueError("The account manifest duplicates or changes a fixture path")
        seen.add(name)
        kind, mode = pam_fixture_metadata.check_entry(item, name, expected)
        wanted = {"kind": kind, "mode": mode}
        if kind == "file":
            if not isinstance(item.get("sha256"), str) or not re.fullmatch("[a-f0-9]{64}", item["sha256"]):
                raise ValueError("The account manifest contains an invalid private file digest")
            wanted["sha256"] = item["sha256"]
        for root in (payload, prefix):
            if delivery.entry(pam_policy.plain_path(root, name)) != wanted:
                raise ValueError("Staged or installed fixture differs: " + name)
        if kind == "file":
            guest = "/" + (name[len("private/"):] if name.startswith("private/etc/") else name)
            path, record = public_file(roots, guest)
            if delivery.entry(path) != wanted:
                raise ValueError("The guest-visible fixture differs: " + guest)
            if name.startswith("private/etc/pam.d/"):
                services[guest] = record
    return checksum, services


def service_modules(roots, name):
    unused, path, unused_resolved = visible_file(roots, name)
    kinds, modules = set(), []
    for line in path.read_text().splitlines():
        fields = line.split("#", 1)[0].split()
        if not fields:
            continue
        if (len(fields) < 3 or fields[0] not in ("auth", "account", "password", "session") or
                fields[1] not in ("required", "requisite", "sufficient", "optional", "binding")):
            raise ValueError("PAM include or extended control needs a reviewed dependency closure: " + name)
        kinds.add(fields[0])
        module = fields[2]
        if module.startswith("/"):
            visible_file(roots, module)
        else:
            for candidate in ("/usr/lib/pam/" + module, "/usr/lib/pam/" + module + ".2"):
                try:
                    visible_file(roots, candidate)
                    module = candidate
                    break
                except FileNotFoundError:
                    continue
            else:
                raise ValueError("An installed PAM profile has a missing module: " + name)
        modules.append(module)
    if not {"auth", "account", "session"}.issubset(kinds):
        raise ValueError("An installed PAM profile lacks auth/account/session entries: " + name)
    return modules


def signed_sudo_inputs(build, runtime_digest, roots, *, projected=False):
    configuration, checksum = json_input(pam_policy.plain_path(build, "build-configuration.json"))
    if (not isinstance(configuration, dict) or configuration.get("format") != 1 or
            configuration.get("layout") != "isolated"):
        raise ValueError("The direct PAM receipt requires the isolated sudo build")
    for key, name in (("inputs_sha256", "input-manifest.json"),
            ("config_sha256", "config.h"), ("signing_sha256", "signing-manifest.json")):
        if configuration.get(key) != delivery.digest(pam_policy.plain_path(build, name)):
            raise ValueError("The sudo build receipt no longer matches " + name)
    if configuration["inputs_sha256"] != runtime_digest:
        raise ValueError("The sudo build belongs to a different source/runtime receipt")
    config = pam_policy.plain_path(build, "config.h").read_text()
    if "#define HAVE_PAM 1" not in config or "#define NO_PAM_SESSION 1" in config:
        raise ValueError("The sudo build must enable real PAM authentication and sessions")
    expected = configuration.get("sudo_configuration")
    if (not isinstance(expected, dict) or set(expected) != {"path", "mode", "sha256"} or
            expected.get("path") != SUDO_CONFIGURATION or type(expected.get("mode")) is not int or
            expected["mode"] != 0o644 or not isinstance(expected.get("sha256"), str) or
            not re.fullmatch("[a-f0-9]{64}", expected["sha256"])):
        raise ValueError("The isolated build receipt must bind its produced sudo.conf bytes and mode")
    path, sudo_configuration = public_file(roots, SUDO_CONFIGURATION)
    if projected and sudo_configuration["source"] != "runtime":
        raise ValueError("Writable overlay shadows the published sudo.conf")
    native_mode = 0o444 if projected else expected["mode"]
    if delivery.entry(path) != {"kind": "file", "mode": native_mode, "sha256": expected["sha256"]}:
        raise ValueError("The guest-visible sudo.conf differs from the isolated build's plugin configuration")
    sudo_configuration["mode"] = expected["mode"]
    signed, unused_digest = json_input(pam_policy.plain_path(build, "signing-manifest.json"))
    images = signed.get("images") if isinstance(signed, dict) else None
    if not isinstance(images, list) or not images:
        raise ValueError("The sudo build has no signed image receipt")
    result = {}
    for item in images:
        name = item["path"]
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or str(relative) != name or
                not name.startswith("opt/sudo-upstream/") or "/" + name in result):
            raise ValueError("The signing receipt contains an unexpected or repeated isolated image path")
        if not isinstance(item.get("sha256"), str) or not re.fullmatch("[a-f0-9]{64}", item["sha256"]):
            raise ValueError("The signing receipt contains an invalid image digest")
        unused_path, record = public_file(roots, "/" + name)
        if record["sha256"] != item["sha256"]:
            raise ValueError("An installed sudo image differs from the signed build: /" + name)
        result["/" + name] = item["sha256"]
    # This fixed isolated recipe uses upstream's default dynamic policy plugin.
    # Requiring it explicitly prevents a self-consistent but incomplete signing
    # receipt from dropping a plugin that is not an LC_LOAD dependency of sudo.
    if not set(SUDO_IMAGES).issubset(result):
        raise ValueError("The signing receipt must include sudo, visudo and the sudoers policy plugin")
    return checksum, result, sudo_configuration


def check_install_links(root, signed, prefix=None):
    observed = {}
    for name, target in isolated_policy.LINKS.items():
        relative = PurePosixPath(name)
        path = pam_policy.plain_path(root, str(relative.parent)) / relative.name
        destination = "/" + str(relative.with_name(target))
        before = path.lstat()
        if (destination not in signed or not stat.S_ISLNK(before.st_mode) or
                delivery.entry(path) != {"kind": "symlink", "mode": 0o777, "target": target}):
            raise ValueError("Unexpected sudo installation link: " + name)
        if prefix is not None:
            upper = pam_policy.plain_path(prefix, str(relative.parent)) / relative.name
            roots = [("prefix", prefix), ("runtime", root)]
            if os.path.lexists(upper) or visible_file(roots, "/" + name) != (
                    "runtime", root / destination[1:], destination):
                raise ValueError("Installation link shadowed by writable prefix: " + name)
        info = path.lstat()
        if not os.path.samestat(before, info) or before.st_ctime_ns != info.st_ctime_ns:
            raise ValueError("Installation link changed during observation: " + name)
        observed[name] = [target, info.st_dev, info.st_ino, info.st_ctime_ns]
    return observed


def stage_overlay(work, prefix, source_sha):
    """Only supporting files belong in the private writable upper."""
    if prefix != work / "guest" or prefix.is_symlink() or not prefix.is_dir():
        raise ValueError("Expected a fresh guest prefix")
    stage = work / "sudo-stage"
    baseline = acceptance.source_receipt(work, source_sha)
    if baseline["status"] != "passed":
        raise ValueError(baseline["reason"])
    _, signed, _ = signed_sudo_inputs(work / "sudo-build", baseline["sha256"], [("stage", stage)])
    check_install_links(stage, signed)
    directory = "opt/sudo-upstream"
    source = pam_policy.plain_path(stage, directory)
    target = pam_policy.plain_path(prefix, directory)
    protected = {name[1:] for name in signed}
    protected.update((SUDO_CONFIGURATION[1:], isolated_policy.POLICY, isolated_policy.INCLUDES))
    protected.update(isolated_policy.LINKS)

    def omit_images(parent, names):
        relative = Path(parent).relative_to(stage)
        return [name for name in names if str(relative / name) in protected]

    shutil.copytree(source, target, symlinks=True, ignore=omit_images)


def generation_images(work, runtime_root, source_sha, generation, prefix=None):
    """Observe installed files while stopped. This never grants execution rights."""
    if not re.fullmatch("[0-9a-f]{32}", generation):
        raise ValueError("Invalid generation identity")
    baseline = acceptance.source_receipt(work, source_sha)
    if baseline["status"] != "passed":
        raise ValueError(baseline["reason"])
    roots = [("runtime", runtime_root)]
    if prefix is not None:
        if prefix != work / "guest" or prefix.is_symlink() or not prefix.is_dir():
            raise ValueError("Unexpected guest prefix")
        roots.insert(0, ("prefix", prefix))
    config, signed, policy = signed_sudo_inputs(work / "sudo-build", baseline["sha256"], roots, projected=prefix is not None)

    def observe(name, digest):
        if prefix is not None:
            upper = pam_policy.plain_path(prefix, name[1:])
            if os.path.lexists(upper) or visible_file(roots, name)[0] != "runtime":
                raise ValueError("Signed image shadowed by writable prefix: " + name)
        path = pam_policy.plain_path(runtime_root, name[1:])
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_mode & 0o022:
                raise ValueError("Invalid installed image type or mode: " + name)
            if name == PROJECTED_SERVICE and stat.S_IMODE(before.st_mode) != 0o444:
                raise ValueError("Unexpected projected PAM service mode")
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("Installed image bytes changed: " + name)
            def identity(info):
                return [info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode,
                        info.st_size, info.st_nlink, info.st_ctime_ns]
            held = identity(before)
            if held != identity(os.fstat(fd)) or held != identity(path.lstat()):
                raise ValueError("Installed image changed during observation: " + name)
            return {"object": held, "sha256": digest}

    result = {"generation": generation, "source": source_sha, "build": config,
              "sudo_configuration": policy,
              "images": {name: observe(name, digest) for name, digest in sorted(signed.items())}}
    # The protected generation supplies the service independently of the
    # signed Mach-O files. Direct account fixtures use their own profiles.
    if prefix is not None:
        result["install_links"] = check_install_links(runtime_root, signed, prefix)
        source, _, resolved = visible_file(roots, "/etc/pam.d/sudo")
        if source != "runtime" or resolved != PROJECTED_SERVICE:
            raise ValueError("Published PAM service shadowed at /etc/pam.d/sudo")
        result["pam_service"] = observe(PROJECTED_SERVICE, pam_policy.checksum(pam_policy.policy_bytes()))
        # Neither layer may supply private policy to the public projection.
        for name in (isolated_policy.POLICY, isolated_policy.INCLUDES):
            for label, root in roots:
                if os.path.lexists(pam_policy.plain_path(root, name)):
                    raise ValueError(f"Restricted policy present in {label}: {name}")
    return result


def check_generation_images(command, work, runtime_root, source_sha, generation, prefix=None):
    if command == "stage-overlay":
        stage_overlay(work, prefix, source_sha)
    current = generation_images(work, runtime_root, source_sha, generation, prefix)
    receipt = work / "results" / ("protected-sudo-images.json" if prefix else "installed-sudo-images.json")
    if command in ("record-images", "stage-overlay"):
        with receipt.open("x") as output:
            json.dump(current, output, sort_keys=True)
    elif command != "verify-images" or json_input(receipt)[0] != current:
        raise ValueError("Installed sudo images changed since first guest startup")
    print(f"{command}: {len(current['images'])} signed sudo images on generation {generation}")


def snapshot(work, stage, prefix, runtime_root, source_sha, sudo_build, images=()):
    for path in (work, stage, prefix, runtime_root, sudo_build):
        if not path.is_absolute() or path.resolve() != path or not path.is_dir():
            raise ValueError("Input roots must be existing canonical absolute directories")
    if (work not in stage.parents or work not in prefix.parents or work not in sudo_build.parents or
            stage == prefix):
        raise ValueError("Stage, prefix and sudo build must belong to the recorded experiment")
    baseline = acceptance.source_receipt(work, source_sha)
    if baseline["status"] != "passed":
        raise ValueError("The source/runtime receipt cannot bind these PAM inputs: " + baseline["reason"])
    runtime, runtime_digest = json_input(work / "runtime-inputs.json")
    if runtime_digest != baseline["sha256"]:
        raise ValueError("The source/runtime receipt changed during the snapshot")
    roots = [("prefix", prefix), ("runtime", runtime_root)]
    account_digest, services = installed_fixture(stage, prefix, roots)
    build_digest, signed_images, sudo_configuration = signed_sudo_inputs(sudo_build, runtime_digest, roots)
    entry_images = sorted(set(images))
    pending = ["/usr/lib/libpam.2.dylib", *MODULES, *signed_images, *entry_images]
    for name in sorted(services):
        pending.extend(service_modules(roots, name))
    modules = {}
    while pending:
        name = pending.pop(0)
        if name in modules:
            continue
        if len(modules) >= 4096:
            raise ValueError("PAM dependency closure exceeds the input bound")
        path, record = public_file(roots, name)
        for guest_name in (name, record["path"]):
            recorded = runtime["runtime"]["files"].get("libexec/darling" + guest_name)
            if recorded is not None and recorded != record["sha256"]:
                raise ValueError("A guest-visible PAM dependency differs from the runtime receipt: " + guest_name)
        loads = delivery.linked_images(path)
        record["loads"] = loads
        modules[name] = record
        for dependency in loads:
            if dependency.startswith("@loader_path/"):
                dependency = posixpath.normpath(posixpath.dirname(record["path"]) + "/" + dependency[13:])
            elif dependency.startswith("@"):
                raise ValueError("Unresolved contextual PAM dependency in " + name)
            pending.append(dependency)
    if (json_input(stage / "manifest.json", private=True)[1] != account_digest or
            acceptance.source_receipt(work, source_sha) != baseline or
            signed_sudo_inputs(sudo_build, runtime_digest, roots) !=
            (build_digest, signed_images, sudo_configuration)):
        raise ValueError("An input manifest changed during the snapshot")
    return {"format": 1, "kind": "installed-pam-inputs", "source_sha": source_sha,
        "runtime_inputs_sha256": runtime_digest, "account_stage_manifest_sha256": account_digest,
        "sudo_build_configuration_sha256": build_digest, "signed_images": signed_images,
        "sudo_configuration": sudo_configuration,
        "entry_images": entry_images, "services": services, "modules": modules,
        "guest_ownership_qualified": False, "authentication_qualified": False}


def verify(work, stage, prefix, runtime_root, source_sha, sudo_build, receipt, images=()):
    expected, unused_digest = json_input(receipt)
    actual = snapshot(work, stage, prefix, runtime_root, source_sha, sudo_build, images)
    if actual != expected:
        raise ValueError("Installed PAM inputs differ from the recorded before-startup receipt")
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if sys.argv[1:2] in (["record-images"], ["verify-images"], ["stage-overlay"]):
        parser.add_argument("command")
        parser.add_argument("--work", type=Path, required=True)
        parser.add_argument("--runtime-root", type=Path, required=True)
        parser.add_argument("--source-sha", required=True)
        parser.add_argument("--generation", required=True)
        parser.add_argument("--prefix", type=Path)
        check_generation_images(**vars(parser.parse_args()))
        return
    parser.add_argument("command", choices=("snapshot", "verify"))
    for name in ("work", "stage", "prefix", "runtime-root", "sudo-build"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--image", action="append", default=[],
        help="Additional installed guest image that must remain identical before/after the phase")
    args = parser.parse_args()
    values = (args.work, args.stage, args.prefix, args.runtime_root, args.source_sha, args.sudo_build)
    if args.command == "verify":
        if args.receipt is None:
            parser.error("verify requires the public before-startup --receipt")
        result = verify(*values, args.receipt, images=args.image)
    else:
        if args.receipt is not None:
            parser.error("snapshot writes stdout; --receipt is only used by verify")
        result = snapshot(*values, images=args.image)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(str(error))
