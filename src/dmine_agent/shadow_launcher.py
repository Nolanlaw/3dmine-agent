"""Prepare an isolated binary mirror and writable configuration. Never launch 3DMine."""

import os
from pathlib import Path
from base64 import b64encode
import re
import shutil
import stat
import subprocess
from tempfile import mkdtemp

from .baseline import BASELINE, INSTALL, PROJECT, inventory, is_link, load_baseline, sha256
from .cas import atomic_write
from .ledger import file_lock

BINARY = "bin/nt_x64"
SETTING = "common/config/appsetting.txt"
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
                   cache: Path = PROJECT / ".shadow-runtime") -> dict:
    root = install.resolve(strict=True)
    cache = cache.resolve()
    if not cache.is_relative_to(PROJECT) or cache.is_relative_to(root) or root.is_relative_to(cache):
        raise ValueError("shadow cache must be inside the workspace and outside the installation")
    expected = load_baseline(baseline)
    binary = {name[len(BINARY) + 1:]: entry for name, entry in expected.items()
              if name.startswith(BINARY + "/")}
    if not binary or any(is_link(install / p) for p in (".", "bin", BINARY, "common", "common/config", SETTING)):
        raise ValueError("expected physical installation binaries and configuration")
    if inventory(root / BINARY) != binary:
        raise ValueError("source binaries differ from frozen installation")
    raw = (root / SETTING).read_bytes()
    if sha256(root / SETTING) != expected[SETTING][2]:
        raise ValueError("source appsetting does not match frozen installation")
    cache.mkdir(parents=True, exist_ok=True)
    final = cache / ("2017.5-" + sha256(baseline)[:16])
    patched = _patch_setting(raw, final)
    protected_file = sorted(name for name, entry in binary.items() if entry[0] == "file")[0]
    with file_lock(cache / "prepare.lock"):
        if final.exists():
            if (is_link(final) or is_link(final / "bin") or inventory(final / BINARY) != binary or
                    any(is_link(final / p) for p in ("common", "common/config", SETTING, "work")) or
                    (final / SETTING).read_bytes() != patched):
                raise ValueError("existing shadow cache was modified")
            protections = _check_writes(final / BINARY, final / BINARY / protected_file)
            if not all(protections.values()):
                raise PermissionError("existing shadow cache permits writing")
            return {"path": str(final), "reused": True, "files": sum(x[0] == "file" for x in binary.values()),
                    **protections}
        stage = Path(mkdtemp(prefix=".prepare-", dir=cache))
        try:
            shutil.copytree(root / BINARY, stage / BINARY, copy_function=shutil.copyfile)
            if inventory(stage / BINARY) != binary:
                raise ValueError("copied binaries failed SHA-256 verification")
            os.makedirs(stage / "work")
            os.makedirs(stage / "common/Slib/default")
            atomic_write(stage / SETTING, patched)
            _protect(stage / BINARY)
            if inventory(stage / BINARY) != binary:
                raise ValueError("protected copy failed readback")
            protections = _check_writes(stage / BINARY, stage / BINARY / protected_file)
            if not all(protections.values()):
                raise PermissionError("shadow binary write protection failed")
            stage.rename(final)
        finally:
            if stage.exists():
                _remove_staging(stage)
        return {"path": str(final), "reused": False, "files": sum(x[0] == "file" for x in binary.values()),
                **protections}
