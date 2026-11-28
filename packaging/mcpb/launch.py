"""Use bundled server source and the user-selected Python environment."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from dmine_agent.mcp_server import main

raise SystemExit(main())
