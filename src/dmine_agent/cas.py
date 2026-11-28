"""Immutable SHA-256 blobs and atomic replacement on a single filesystem."""

import hashlib
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile


def atomic_write(path: Path, content: bytes, *, immutable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            if immutable:
                try:
                    os.link(temp, path)
                except FileExistsError:
                    pass
            else:
                os.replace(temp, path)
            if os.name != "nt":
                fd = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
        finally:
            temp.unlink(missing_ok=True)


class ContentStore:
    def __init__(self, root: Path):
        self.root = root

    def _path(self, digest: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid SHA-256 digest")
        return self.root / digest[:2] / digest[2:]

    def put(self, data: bytes) -> str:
        digest = hashlib.sha256(data).hexdigest()
        atomic_write(self._path(digest), data, immutable=True)
        self.get(digest)
        return digest

    def get(self, digest: str) -> bytes:
        data = self._path(digest).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("CAS blob failed SHA-256 verification")
        return data

