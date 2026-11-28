"""Read and verify the frozen 3DMine 2017.5 installation inventory."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat

PROJECT = Path(__file__).resolve().parents[2]
WAVE5 = PROJECT / ".wave5"
SHADOW_CACHE = WAVE5 / "runtime"
LEGACY_SHADOW_CACHE = PROJECT / ".shadow-runtime"
PY27_HOME = LEGACY_SHADOW_CACHE / "py27"
INSTALL = Path("E:/3DMine")
BASELINE = PROJECT / "data/dmine-baseline-2017.5.json"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_baseline(path: Path = BASELINE) -> dict:
    manifest = json.loads(path.read_bytes())
    if manifest.get("schema") != "3dmine-install-baseline/v1":
        raise ValueError("unsupported installation baseline")
    entries = manifest["entries"]
    for name, entry in entries.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or relative.as_posix() != name or
                ".." in relative.parts or any(c in name for c in "\\:") or name == "."):
            raise ValueError(f"unsafe baseline path: {name}")
        if entry != ["dir"] and not (
            len(entry) == 3 and entry[0] == "file" and type(entry[1]) is int and
            entry[1] >= 0 and re.fullmatch(r"[a-f0-9]{64}", entry[2])
        ):
            raise ValueError(f"invalid baseline entry: {name}")
    return entries


def is_link(path: Path) -> bool:
    info = path.lstat()
    return path.is_symlink() or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def inventory(root: Path, *, opaque_digest=None) -> dict:
    if is_link(root) or not root.is_dir():
        raise ValueError("installation root must be a physical directory")
    entries = {}
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            name = path.relative_to(root).as_posix()
            if is_link(path):
                raise ValueError(f"unexpected reparse point in installation: {name}")
            if path.is_dir():
                entries[name] = ["dir"]
                pending.append(path)
            elif path.is_file():
                digest = opaque_digest(path, name) if opaque_digest is not None else sha256(path)
                entries[name] = ["file", path.stat().st_size, digest]
            else:
                raise ValueError(f"unexpected installation entry: {name}")
    return entries


def verify_install(root: Path = INSTALL, baseline: Path = BASELINE) -> dict:
    from .shadow_launcher import installation_digest

    expected = load_baseline(baseline)
    actual = inventory(root, opaque_digest=installation_digest)
    missing = sorted(expected.keys() - actual.keys())
    added = sorted(actual.keys() - expected.keys())
    changed = sorted(k for k in expected.keys() & actual.keys() if expected[k] != actual[k])
    return {"ok": not (missing or added or changed), "entries": len(actual),
            "files": sum(v[0] == "file" for v in actual.values()),
            "missing": missing, "added": added, "changed": changed}
