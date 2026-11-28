"""Freeze the ledger-derived allowlist into the bridge binary at build time."""

import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from dmine_agent.command_registry import CommandRegistry


def main():
    rows = []
    for name, key, restricted in CommandRegistry().native_entries():
        if not all(re.fullmatch(r"[A-Za-z0-9_:]{1,63}", item) for item in (name, key)):
            raise ValueError("registry key is not a safe native request argument")
        rows.append(f"    {{{json.dumps(name)}, {json.dumps(key)}, {str(restricted).lower()}}},")
    (HERE / "build/commands.inc").write_text("\n".join(rows) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
