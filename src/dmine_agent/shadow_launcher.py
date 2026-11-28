"""Prepare protected, physical copies of the 3DMine runtime inside the workspace."""

import os
from pathlib import Path
from base64 import b64encode
import re
import shutil
import stat
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

from .baseline import BASELINE, INSTALL, PROJECT, inventory, is_link, load_baseline, sha256
from .cas import atomic_write
from .ledger import file_lock

BINARY = "bin/nt_x64"
SETTING = "common/config/appsetting.txt"
MODULES = "common/config/app_module.txt"
BRIDGE = "Module_99_AgentBridge.dll"
PYTHON_MODULE = "Module_40_Python.dll"
RUNTIME_RESOURCES = frozenset("""
    block_ref color config cui database device dwgTemplate excel fonts holegraphic
    linetype marker pat register Slib texture var_template vent
""".split())
OPAQUE_LICENSES = {"common/config/lisense.ini", "common/config/remotefile.lic"}
EVERYONE = "*S-1-1-0"
WINDOWS_PROTECTION = r"""
$ErrorActionPreference = 'Stop'
$path = $env:DMINE_SHADOW_PROTECT
$acl = Get-Acl -LiteralPath $path
$world = [Security.Principal.SecurityIdentifier]::new('S-1-1-0')
$rights = [Security.AccessControl.FileSystemRights] 'WriteData, AppendData, WriteExtendedAttributes, WriteAttributes, Delete, DeleteSubdirectoriesAndFiles'
$inheritance = [Security.AccessControl.InheritanceFlags] 'ContainerInherit, ObjectInherit'
$rule = [Security.AccessControl.FileSystemAccessRule]::new($world, $rights, $inheritance, 'None', 'Deny')
$acl.AddAccessRule($rule)
Set-Acl -LiteralPath $path -AclObject $acl
"""


def installation_digest(source: Path, relative: str) -> str:
    """Fingerprint opaque license material through a private, disposable copy."""
    if relative.casefold() not in OPAQUE_LICENSES:
        return sha256(source)
    cache = PROJECT / ".shadow-runtime"
    cache.mkdir(exist_ok=True)
    if is_link(cache):
        raise ValueError("opaque staging cache must be physical")
    with TemporaryDirectory(prefix=".opaque-audit-", dir=cache) as folder:
        target = Path(folder) / "opaque.bin"
        shutil.copyfile(source, target)
        return sha256(target)


def _icacls(path: Path, *args) -> None:
    executor = Path(os.environ["SystemRoot"]) / "System32/icacls.exe"
    subprocess.run([str(executor), str(path), *args], check=True, capture_output=True)


def _protect(tree: Path) -> None:
    for path in tree.rglob("*"):
        if path.is_file():
            path.chmod(stat.S_IREAD)
    if os.name == "nt":
        # icacls /deny adds SYNCHRONIZE, which Win32 reads also request.
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-EncodedCommand",
                        b64encode(WINDOWS_PROTECTION.encode("utf-16-le")).decode("ascii")],
                       env={**os.environ, "DMINE_SHADOW_PROTECT": str(tree)}, check=True, capture_output=True)
    else:
        for path in [*tree.rglob("*"), tree]:
            if path.is_dir():
                path.chmod(0o555)


def _remove_staging(stage: Path) -> None:
    """Release protection from a staging tree created by this invocation."""
    tree = stage / BINARY
    if tree.exists():
        if os.name == "nt":
            _icacls(tree, "/remove:d", EVERYONE)
        else:
            for path in [tree, *tree.rglob("*")]:
                if path.is_dir():
                    path.chmod(0o755)
        for path in tree.rglob("*"):
            if path.is_file():
                path.chmod(stat.S_IREAD | stat.S_IWRITE)
    shutil.rmtree(stage)


def _check_writes(directory: Path, file: Path) -> dict:
    try:
        with file.open("r+b"):
            pass
    except PermissionError:
        file_denied = True
    else:
        file_denied = False
    marker = directory / f".write-probe-{os.getpid()}"
    try:
        with marker.open("xb"):
            pass
    except PermissionError:
        directory_denied = True
    else:
        marker.unlink()
        directory_denied = False
    return {"file_write_denied": file_denied, "directory_create_denied": directory_denied}


def _patch_setting(raw: bytes, final: Path) -> bytes:
    text = raw.decode("gb18030")
    for key, target in {"m_current_fold": final / "work",
                        "m_mapGisFloder": final / "common/Slib/default"}.items():
        text, count = re.subn(rf"(?m)^{key}=[^\r\n]*", lambda _: f"{key}={target}", text)
        if count != 1:
            raise ValueError(f"expected exactly one {key} in appsetting")
    if "\r" in str(final) or "\n" in str(final):
        raise ValueError("invalid shadow path for line-oriented configuration")
    return text.encode("gb18030")


def prepare_shadow(install: Path = INSTALL, baseline: Path = BASELINE,
                   cache: Path = PROJECT / ".shadow-runtime", *,
                   binary_mirror: Path | None = None, instance: str | None = None,
                   bridge: Path | None = None, enable_py27: bool = False,
                   graphics_device: int | None = None) -> dict:
    root = install.resolve(strict=True)
    cache = cache.resolve()
    if not cache.is_relative_to(PROJECT) or cache.is_relative_to(root) or root.is_relative_to(cache):
        raise ValueError("shadow cache must be inside the workspace and outside the installation")
    expected = load_baseline(baseline)
    binary = {name[len(BINARY) + 1:]: entry for name, entry in expected.items()
              if name.startswith(BINARY + "/")}
    if not binary or any(is_link(install / p) for p in (".", "common", "common/config", SETTING)):
        raise ValueError("expected physical installation binaries and configuration")
    if instance is None:
        if binary_mirror is not None or bridge is not None or enable_py27 or graphics_device is not None:
            raise ValueError("a runtime instance is required for native staging")
    elif re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", instance) is None:
        raise ValueError("invalid runtime instance name")
    source_binary = (binary_mirror or root) / BINARY
    if binary_mirror is not None and (not binary_mirror.resolve().is_relative_to(cache) or
                                      is_link(binary_mirror) or is_link(binary_mirror / "bin")):
        raise ValueError("binary mirror must be physical and inside the shadow cache")
    if is_link(source_binary.parent) or inventory(source_binary) != binary:
        raise ValueError("source binaries differ from frozen installation")
    raw = (root / SETTING).read_bytes()
    if sha256(root / SETTING) != expected[SETTING][2]:
        raise ValueError("source appsetting does not match frozen installation")
    cache.mkdir(parents=True, exist_ok=True)
    final = cache / ("2017.5-" + sha256(baseline)[:16])
    binary_expected = binary.copy()
    modules = None
    if instance is not None:
        final = final.with_name(final.name + "-runtime-" + instance)
        modules_source = root / MODULES
        if is_link(modules_source) or sha256(modules_source) != expected[MODULES][2]:
            raise ValueError("source module list does not match frozen installation")
        modules = modules_source.read_bytes().rstrip(b"\r\n") + b"\r\n"
        if enable_py27:
            modules += PYTHON_MODULE.encode("ascii") + b"\r\n"
        if bridge is not None:
            if not bridge.resolve().is_relative_to(PROJECT) or is_link(bridge) or bridge.name != BRIDGE:
                raise ValueError("expected a physical workspace bridge build")
            binary_expected[BRIDGE] = ["file", bridge.stat().st_size, sha256(bridge)]
            modules += BRIDGE.encode("ascii") + b"\r\n"
    patched = _patch_setting(raw, final)
    if graphics_device is not None:
        if type(graphics_device) is not int or graphics_device not in {0, 1, 2}:
            raise ValueError("graphics device must be OpenGL (0), OpenGL2 (1) or DX9 (2)")
        patched, changes = re.subn(rb"(?m)^m_graphicDevice=[012](?=\r?$)",
                                   f"m_graphicDevice={graphics_device}".encode("ascii"), patched)
        if changes != 1:
            raise ValueError("expected exactly one supported m_graphicDevice setting")
    protected_file = sorted(name for name, entry in binary.items() if entry[0] == "file")[0]
    with file_lock(cache / "prepare.lock"):
        if final.exists():
            if (is_link(final) or is_link(final / "bin") or inventory(final / BINARY) != binary_expected or
                    any(is_link(final / p) for p in ("common", "common/config", SETTING, "work")) or
                    (final / SETTING).read_bytes() != patched or
                    modules is not None and (is_link(final / MODULES) or (final / MODULES).read_bytes() != modules)):
                raise ValueError("existing shadow cache was modified")
            if instance is not None:
                scratch = final / "common/temp"
                scratch.mkdir(exist_ok=True)
                if is_link(scratch) or not scratch.is_dir():
                    raise ValueError("shadow scratch directory must be physical")
            protections = _check_writes(final / BINARY, final / BINARY / protected_file)
            if not all(protections.values()):
                raise PermissionError("existing shadow cache permits writing")
            return {"path": str(final), "reused": True, "files": sum(x[0] == "file" for x in binary_expected.values()),
                    **protections}
        stage = Path(mkdtemp(prefix=".prepare-", dir=cache))
        try:
            shutil.copytree(source_binary, stage / BINARY, copy_function=shutil.copyfile)
            if bridge is not None:
                shutil.copyfile(bridge, stage / BINARY / BRIDGE)
            if inventory(stage / BINARY) != binary_expected:
                raise ValueError("copied binaries failed SHA-256 verification")
            if instance is not None:
                _copy_resources(root, stage, expected)
                (stage / "common/temp").mkdir(parents=True, exist_ok=True)
            os.makedirs(stage / "work")
            os.makedirs(stage / "common/Slib/default", exist_ok=True)
            atomic_write(stage / SETTING, patched)
            if modules is not None:
                atomic_write(stage / MODULES, modules)
            _protect(stage / BINARY)
            if inventory(stage / BINARY) != binary_expected:
                raise ValueError("protected copy failed readback")
            protections = _check_writes(stage / BINARY, stage / BINARY / protected_file)
            if not all(protections.values()):
                raise PermissionError("shadow binary write protection failed")
            stage.rename(final)
        finally:
            if stage.exists():
                _remove_staging(stage)
        return {"path": str(final), "reused": False, "files": sum(x[0] == "file" for x in binary_expected.values()),
                **protections}


def _copy_resources(install: Path, stage: Path, expected: dict) -> None:
    for relative in sorted(expected):
        parts = relative.split("/")
        if len(parts) < 2 or parts[0] != "common" or parts[1] not in RUNTIME_RESOURCES:
            continue
        source, target = install / relative, stage / relative
        entry = expected[relative]
        if is_link(source):
            raise ValueError(f"reparse point in runtime resource: {relative}")
        if entry == ["dir"]:
            target.mkdir(parents=True, exist_ok=True)
        else:
            shutil.copyfile(source, target)
            # License files are opaque inputs. Do not open or hash either copy here.
            if target.stat().st_size != entry[1] or (relative not in OPAQUE_LICENSES and sha256(target) != entry[2]):
                raise ValueError(f"runtime resource differs from frozen installation: {relative}")
