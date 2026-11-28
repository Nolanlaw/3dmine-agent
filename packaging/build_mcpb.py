"""Package the stdio launcher, application source, manifest and license as MCPB."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".wave3/3dmine-agent-1.0.0.mcpb")
    args = parser.parse_args()
    base = ROOT / "packaging/mcpb"
    files = {name: base / name for name in ("launch.py", "manifest.json")}
    files.update({"LICENSE": ROOT / "LICENSE", "SKILL.md": ROOT / "packaging/skill/SKILL.md"})
    files.update({path.relative_to(ROOT).as_posix(): path for path in (ROOT / "src/dmine_agent").rglob("*.py")})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.output, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, path in sorted(files.items()):
            info = ZipInfo(name)
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    with ZipFile(args.output) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(files):
            raise ValueError("MCPB archive failed readback")
    print(args.output)


if __name__ == "__main__":
    main()
