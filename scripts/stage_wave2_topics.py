"""Copy the approved topic fixtures and verify their frozen 2017.5 hashes."""

from pathlib import Path
import shutil
import sys
from tempfile import NamedTemporaryFile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from dmine_agent.baseline import INSTALL, is_link, load_baseline, sha256

DESTINATION = PROJECT / ".wave2/demo-topics"
TOPICS = "demo/专题示例"
OPEN_PIT = f"{TOPICS}/07_露天采矿/03_境界优化"
UNDERGROUND = f"{TOPICS}/08_地下采矿"
METAL = "demo/金属矿山示例"
FIXTURES = {
    "pit-blocks.blk": f"{OPEN_PIT}/03_块体模型.blk",
    "pit-options.opt": f"{OPEN_PIT}/04_优化参数.opt",
    "pit-shells.3dm": f"{OPEN_PIT}/06_嵌套坑.3dm",
    "ug-centerlines.3ds": f"{UNDERGROUND}/03_开拓设计/03_设计中线.3ds",
    "ug-schedule.3ds": f"{UNDERGROUND}/04_地下排产/02_排产.3ds",
    "ug-development.3dm": f"{UNDERGROUND}/04_地下排产/03_开拓动画.3dm",
    "vent-network.3ds": f"{UNDERGROUND}/07_通风安全/05_三维通风系统.3ds",
    "ring-tunnel.3dm": f"{UNDERGROUND}/06_中深孔设计/04-巷道.3dm",
    "ring-orebody.3dm": f"{UNDERGROUND}/06_中深孔设计/05-矿体.3dm",
    "metal-blocks.blk": f"{METAL}/02_块体模型.blk",
    "metal-orebody.3dm": f"{METAL}/07_矿体.3dm",
}


def checked_record(path, expected):
    return (not is_link(path) and path.is_file()
            and path.stat().st_size == expected[1] and sha256(path) == expected[2])


def stage():
    baseline = load_baseline()
    for parent in (DESTINATION.parent, DESTINATION):
        parent.mkdir(exist_ok=True)
        if is_link(parent):
            raise ValueError(f"unexpected fixture reparse point at {parent}")
    for name, relative in FIXTURES.items():
        source, target = INSTALL / relative, DESTINATION / name
        cursor = INSTALL
        for part in Path(relative).parts[:-1]:
            if is_link(cursor):
                raise ValueError(f"unexpected install reparse point at {cursor}")
            cursor = cursor / part
        if is_link(cursor) or not checked_record(source, baseline[relative]):
            raise ValueError(f"source differs from frozen inventory: {relative}")
        if target.exists():
            if not checked_record(target, baseline[relative]):
                raise ValueError(f"local fixture differs from frozen inventory: {name}")
        else:
            with NamedTemporaryFile(dir=DESTINATION, delete=False) as stream:
                draft = Path(stream.name)
            try:
                shutil.copyfile(source, draft)
                if not checked_record(draft, baseline[relative]):
                    raise ValueError(f"copied fixture differs from frozen inventory: {name}")
                draft.rename(target)
            finally:
                draft.unlink(missing_ok=True)
        print(name, baseline[relative][1], baseline[relative][2])


if __name__ == "__main__":
    stage()
