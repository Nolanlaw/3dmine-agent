"""Resolve discovered command names and apply the native dispatch policy."""

from collections import defaultdict
import json
import re

from .baseline import PROJECT


LEDGER_PATH = PROJECT / "data/reachability-ledger.json"
RESTRICTED = "POLICY_RESTRICTED_DISCOVERY_ONLY"
SIGNOFF_DRAFT_STATUS = "DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF"
ENGINEERING_SIGNOFF = {
    "status": SIGNOFF_DRAFT_STATUS,
    "auto_field_execution_authorized": False,
    "standard_reference": "GB 6722 / Licensed Blasting Engineer Review Required",
    "ai_role": "CAD_DRAFT_AND_CALCULATION_ONLY",
}
NON_BLAST_COMMANDS = frozenset({
    "AppServerM8::PitBlastOreShap",
    "AppServerM8::PitBlastVoronoiPlot",
    "AppServerM8::PitIBlastDatabaseGradeGrid",
    "AppServerM8::PitIBlastDatabaseImportData",
    "AppServerM8::PitIBlastDatabaseNew",
    "AppServerM8::PitIBlastDatabasePlotting",
    "AppServerM10Ext::CreareArc3By3HPoint",
    "AppServerM10Ext::CreateMinedStopeBoundary",
    "AppServerM10Ext::CreateStopeSolid",
    "AppServerM10Ext::CreateVerticalPointByHeight",
    "AppServerM10Ext::DefineMineDate",
    "AppServerM10Ext::DrawVShap",
    "AppServerM10Ext::PlaneReport",
    "AppServerM10Ext::SetStopeOffsetDist",
})


def restricted_command(key, labels=()):
    return key not in NON_BLAST_COMMANDS and (
            key.startswith(("AppServerM10Ext::", "AppServerM18::"))
            or re.search("blast|deton|chargehole|ringhole", key, re.IGNORECASE) is not None
            or any(word in label for label in labels for word in ("爆破", "起爆", "装药")))


class CommandRegistry:
    def __init__(self, path=LEDGER_PATH):
        ledger = json.loads(path.read_bytes())
        self.commands = {row["key"]: restricted_command(row["key"], row["labels"])
                         for row in ledger["commands"] if row["kind"] == "command"}
        self.aliases = defaultdict(list)
        for entry in ledger["aliases"]:
            if entry["command"] not in self.commands:
                raise ValueError("alias has no live command in the reachability ledger")
            self.aliases[entry["alias"]].append(entry)

    def resolve(self, key, profile=None):
        if key in self.commands:
            return key
        entries = self.aliases.get(key, ())
        candidates = {row["command"] for row in entries if profile is None or profile in row["profiles"]}
        if len(candidates) != 1:
            raise ValueError("unknown command or ambiguous alias; use its canonical command key or CUI profile")
        return candidates.pop()

    def native_entries(self):
        for command, blocked in sorted(self.commands.items()):
            yield command, command, blocked
        for alias, bindings in sorted(self.aliases.items()):
            choices = {row["command"] for row in bindings}
            if len(choices) == 1:
                command = choices.pop()
                yield alias, command, self.commands[command]
