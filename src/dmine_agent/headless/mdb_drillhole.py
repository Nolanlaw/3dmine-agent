"""Access ODBC readback, surveyed drillhole traces and interval compositing."""

from collections import defaultdict
from base64 import b64encode
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from ..baseline import PROJECT

BRIDGE = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
function Read-Tables {
    $builder = [System.Data.Odbc.OdbcConnectionStringBuilder]::new()
    $builder.Driver = 'Microsoft Access Driver (*.mdb, *.accdb)'
    $builder['DBQ'] = $env:DMINE_READONLY_MDB
    $builder['ReadOnly'] = '1'
    $connection = [System.Data.Odbc.OdbcConnection]::new($builder.ConnectionString)
    $tables = [ordered]@{}
    try {
        $connection.Open()
        foreach ($table in $connection.GetSchema('Tables').Rows) {
            if ($table.TABLE_TYPE -ne 'TABLE') { continue }
            $name = [string]$table.TABLE_NAME
            if ($name -match '[\[\]\x00]') { throw 'Unsupported Access identifier' }
            $command = $connection.CreateCommand()
            $command.CommandText = 'SELECT * FROM [' + $name + ']'
            try {
                $reader = $command.ExecuteReader()
                try {
                    $columns = @(for ($i = 0; $i -lt $reader.FieldCount; $i++) { $reader.GetName($i) })
                    $rows = [Collections.Generic.List[object]]::new()
                    while ($reader.Read()) {
                        $row = [ordered]@{}
                        for ($i = 0; $i -lt $reader.FieldCount; $i++) {
                            $value = $reader.GetValue($i)
                            if ($value -is [DBNull]) { $value = $null }
                            if ($value -is [byte[]]) { $value = [Convert]::ToBase64String($value) }
                            if ($value -is [datetime]) { $value = $value.ToString('o') }
                            $row[$columns[$i]] = $value
                        }
                        $rows.Add($row)
                    }
                    $tables[$name] = @{ columns = $columns; rows = $rows.ToArray() }
                } finally { $reader.Dispose() }
            } finally { $command.Dispose() }
        }
    } finally { $connection.Dispose() }
    ConvertTo-Json -InputObject $tables -Depth 12 -Compress
}
try { Read-Tables } catch { [Console]::Error.WriteLine($_.ToString()); exit 1 }
exit 0
"""


def read_mdb(path: Path, *, scratch: Path = PROJECT / ".wave1/odbc") -> dict:
    """Read user tables through 64-bit ACE using a disposable physical copy."""
    path = Path(path)
    if os.name != "nt":
        raise OSError("Windows Access ODBC is required for .mdb readback")
    if path.suffix.lower() != ".mdb" or not path.is_file():
        raise ValueError("an existing .mdb sample is required")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="dmine-odbc-", dir=scratch) as directory:
        copy = Path(directory) / "drillholes.mdb"
        shutil.copyfile(path, copy)
        result = subprocess.run(
            [str(shell), "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand",
             b64encode(BRIDGE.encode("utf-16-le")).decode("ascii")],
            capture_output=True, timeout=120,
            env={**os.environ, "DMINE_READONLY_MDB": str(copy)},
        )
    if result.returncode or not result.stdout.strip():
        raise OSError(f"Access ODBC failed ({result.returncode}): " +
                      result.stderr.decode("utf-8", "replace").strip())
    return json.loads(result.stdout.decode("utf-8-sig"))


@dataclass(frozen=True)
class Station:
    md: float
    azimuth: float
    dip: float


def _direction(station: Station) -> tuple:
    if not (math.isfinite(station.md) and station.md >= 0 and
            0 <= station.azimuth <= 360 and -90 <= station.dip <= 90):
        raise ValueError("invalid survey station")
    az, dip = map(math.radians, (station.azimuth, station.dip))
    return math.cos(dip) * math.sin(az), math.cos(dip) * math.cos(az), math.sin(dip)


def minimum_curvature(collar, stations, *, end_depth=None) -> list[dict]:
    """SPE-84246 in E/N/R. Azimuth is clockwise from north, dip negative down."""
    position = tuple(map(float, collar))
    if len(position) != 3 or any(not math.isfinite(value) for value in position):
        raise ValueError("finite 3D collar required")
    surveys = sorted(stations, key=lambda s: s.md)
    if not surveys:
        raise ValueError("measured survey required")
    first = surveys[0]
    if first.md > 0:
        surveys.insert(0, Station(0, first.azimuth, first.dip))
    if end_depth is not None:
        if not math.isfinite(end_depth) or end_depth < surveys[-1].md:
            raise ValueError("end depth precedes last survey")
        if end_depth > surveys[-1].md:
            last = surveys[-1]
            surveys.append(Station(end_depth, last.azimuth, last.dip))
    directions = [_direction(station) for station in surveys]
    trace = [{"md": surveys[0].md, "enr": position, "dogleg_deg": 0.0, "dls_deg_per_30m": 0.0}]
    for i in range(1, len(surveys)):
        length = surveys[i].md - surveys[i - 1].md
        if length <= 0:
            raise ValueError("duplicate measured depth")
        a, b = directions[i - 1:i + 1]
        # Stable for both near-zero doglegs and near-antipodal tangents.
        dogleg = 2 * math.atan2(math.dist(a, b), math.hypot(*(x + y for x, y in zip(a, b))))
        if math.pi - dogleg < 1e-10:
            raise ValueError("antipodal surveys do not define a unique curvature plane")
        ratio = (1 + dogleg**2 / 12) if dogleg < 1e-6 else 2 * math.tan(dogleg / 2) / dogleg
        position = tuple(p + (x + y) * length * ratio / 2 for p, x, y in zip(position, a, b))
        trace.append({"md": surveys[i].md, "enr": position, "dogleg_deg": math.degrees(dogleg),
                      "dls_deg_per_30m": math.degrees(dogleg) * 30 / length})
    return trace


@dataclass(frozen=True)
class Interval:
    start: float
    end: float
    grade: float | None = None


def _intervals(intervals):
    rows = sorted(intervals, key=lambda row: (row.start, row.end))
    for row in rows:
        if not (math.isfinite(row.start) and math.isfinite(row.end) and 0 <= row.start < row.end):
            raise ValueError("invalid From-To interval")
        if row.grade is not None and not math.isfinite(row.grade):
            raise ValueError("non-finite grade")
    return rows


def interval_issues(intervals, *, start=None, end=None, tolerance=1e-7) -> dict:
    rows = _intervals(intervals)
    covered_to = rows[0].start if start is None and rows else start
    gaps, overlaps, out_of_bounds = [], [], []
    for row in rows:
        if (start is not None and row.start < start - tolerance or
                end is not None and row.end > end + tolerance):
            out_of_bounds.append((row.start, row.end))
        if row.start > covered_to + tolerance:
            gaps.append((covered_to, row.start))
        if row.start < covered_to - tolerance:
            overlaps.append((row.start, min(covered_to, row.end)))
        covered_to = max(covered_to, row.end)
    if end is not None and covered_to is not None and end > covered_to + tolerance:
        gaps.append((covered_to, end))
    return {"gaps": gaps, "overlaps": overlaps, "out_of_bounds": out_of_bounds}


def composite(intervals, length, *, start=None, end=None, sentinel=-99.0) -> list[dict]:
    """Fixed-width bins with explicit tails and recovered-length weighting."""
    if not math.isfinite(length) or length <= 0:
        raise ValueError("positive finite composite length required")
    rows = _intervals(intervals)
    if not rows:
        return []
    lower = rows[0].start if start is None else float(start)
    upper = max(row.end for row in rows) if end is None else float(end)
    if not (math.isfinite(lower) and math.isfinite(upper) and 0 <= lower < upper):
        raise ValueError("invalid composite domain")
    if interval_issues(rows)["overlaps"]:
        raise ValueError("overlapping From-To intervals prevent compositing")
    count = math.ceil((upper - lower) / length - 1e-10)
    if count > 1_000_000:
        raise ValueError("composite domain requires more than one million bins")
    result, left = [], 0
    for i in range(count):
        a, b = lower + i * length, min(upper, lower + (i + 1) * length)
        while left < len(rows) and rows[left].end <= a:
            left += 1
        known, missing, metal = 0.0, 0.0, 0.0
        for j in range(left, len(rows)):
            row = rows[j]
            if row.start >= b:
                break
            width = max(0.0, min(b, row.end) - max(a, row.start))
            if row.grade is None or row.grade == sentinel:
                missing += width
            else:
                known += width
                metal += width * row.grade
        result.append({"start": a, "end": b, "grade": metal / known if known else None,
                       "sampled_length": known, "missing_grade_length": missing,
                       "gap_length": max(0.0, b - a - known - missing)})
    return result


def audit_mdb(path: Path, *, grade_field="TFe", length=2.0) -> dict:
    tables = read_mdb(path)
    collars = {row["工程号"]: row for row in tables["定位表"]["rows"]}
    if len(collars) != len(tables["定位表"]["rows"]):
        raise ValueError("duplicate collar identifier")
    surveys = defaultdict(list)
    for row in tables["测斜表"]["rows"]:
        surveys[row["工程号"]].append(Station(row["深度"], row["方位角"], row["倾角"]))
    traces = {}
    survey_issues = {}
    for hole, row in collars.items():
        if hole not in surveys:
            survey_issues[hole] = "missing_survey"
            continue
        try:
            traces[hole] = minimum_curvature(
                (row["开孔坐标E"], row["开孔坐标N"], row["开孔坐标R"]), surveys[hole], end_depth=row["最大孔深"]
            )
        except ValueError as exc:
            survey_issues[hole] = str(exc)
    findings = {}
    composites = {}
    for name in ("化验表", "岩性表", "组合样表"):
        by_hole = defaultdict(list)
        for row in tables[name]["rows"]:
            value = row.get(grade_field) if name != "岩性表" else None
            by_hole[row["工程号"]].append(Interval(row["从"], row["至"], value))
        findings[name] = {}
        for hole, series in by_hole.items():
            end = collars.get(hole, {}).get("最大孔深")
            valid, invalid = [], []
            for row in series:
                try:
                    _intervals([row])
                except (ValueError, TypeError) as exc:
                    invalid.append({"start": row.start, "end": row.end, "reason": str(exc)})
                else:
                    valid.append(row)
            problems = interval_issues(valid, start=0, end=end)
            if end is None:
                problems["missing_collar"] = True
            if invalid:
                problems["invalid_intervals"] = invalid
            findings[name][hole] = problems
            if name == "化验表" and not any(problems.get(key) for key in
                                           ("overlaps", "out_of_bounds", "invalid_intervals", "missing_collar")):
                composites[hole] = composite(series, length)
    assay = [row[grade_field] for row in tables["化验表"]["rows"]]
    return {
        "row_counts": {name: len(table["rows"]) for name, table in tables.items()},
        "survey_stations": {hole: [asdict(s) for s in rows] for hole, rows in surveys.items()},
        "traces": traces, "survey_issues": survey_issues, "interval_findings": findings,
        "sentinel_count": assay.count(-99), "zero_count": assay.count(0), "null_count": assay.count(None),
        "composites": composites,
    }
