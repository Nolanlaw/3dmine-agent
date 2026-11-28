"""Prepare physical local copies of frozen demo inputs and the CHM catalog source."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from dmine_doctor import DEMO, SAMPLE_NAMES
from dmine_agent.baseline import INSTALL, PROJECT, is_link, load_baseline, sha256
from dmine_agent.catalog_fts import EXPECTED


HELP = "common/help_chn/3dmine_help.chm"


def frozen_copy(relative, target, baseline):
    source = INSTALL
    for part in relative.split("/"):
        source = source / part
        if is_link(source):
            raise ValueError(f"unexpected reparse point in {relative}")
    expected = baseline[relative][2]
    if target.exists() and (is_link(target) or sha256(target) != expected):
        raise ValueError(f"existing staged input differs: {target.name}")
    if not target.exists():
        with TemporaryDirectory(dir=target.parent) as stage:
            copy = Path(stage) / target.name
            shutil.copyfile(source, copy)
            if sha256(copy) != expected:
                raise ValueError(f"frozen input differs: {relative}")
            copy.rename(target)


def _pages(path):
    return sum(p.is_file() and p.suffix.lower() in {".html", ".htm"} for p in path.rglob("*"))


def main():
    baseline = load_baseline()
    demo = PROJECT / ".wave1/demo"
    help_root = PROJECT / ".wave1/chm-probe"
    for path in (demo.parent, demo, help_root):
        if (os.path.lexists(path) and is_link(path)) or not path.resolve().is_relative_to(PROJECT):
            raise ValueError("installation staging must stay within the project")
        path.mkdir(exist_ok=True)
    for name in SAMPLE_NAMES:
        frozen_copy(f"{DEMO}/{name}", demo / name, baseline)
    extraction = help_root / "extract"
    count = EXPECTED["help"]
    if extraction.exists():
        if is_link(extraction) or _pages(extraction) != count:
            raise ValueError("existing CHM extraction does not match the catalog input contract")
    else:
        with TemporaryDirectory(prefix="help-", dir=help_root) as temp:
            source = Path(temp) / "3dmine_help.chm"
            output = Path(temp) / "extract"
            frozen_copy(HELP, source, baseline)
            output.mkdir()
            startup = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW,
                                             wShowWindow=subprocess.SW_HIDE)
            exe = Path(os.environ["SystemRoot"]) / "hh.exe"
            with subprocess.Popen([str(exe), "-decompile", str(output), str(source)], startupinfo=startup) as proc:
                deadline = monotonic() + 45
                while proc.poll() is None and monotonic() < deadline:
                    sleep(.1)
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=5)
                    raise TimeoutError("CHM extraction did not finish")
                if _pages(output) != count:
                    raise ValueError(f"CHM extraction did not produce {count} pages")
            output.rename(extraction)
    print(f"Verified {len(SAMPLE_NAMES)} physical demo files and {count} CHM pages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
