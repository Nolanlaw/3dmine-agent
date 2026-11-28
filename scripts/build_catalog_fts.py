"""Build the local, non-distributable catalog from an installed 2017.5 tree."""

import argparse
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from dmine_agent.baseline import INSTALL
from dmine_agent.catalog_fts import build_catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, default=INSTALL)
    parser.add_argument("--help-root", type=Path, default=PROJECT / ".wave1/chm-probe/extract")
    parser.add_argument("--output", type=Path, default=PROJECT / ".wave1/catalog.sqlite")
    args = parser.parse_args()
    print(json.dumps(build_catalog(args.install, args.help_root, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
