"""Explicit CGCS2000 spatial contracts and strict ASCII-DXF import checks."""

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path

from pyproj import CRS, Transformer

from ..cas import atomic_write


@dataclass(frozen=True)
class SpatialReference:
    horizontal_crs_epsg: int
    axis_order: str = "E_N_Z_UP"
    xy_unit: str = "metre"
    z_unit: str = "metre"

    def __post_init__(self):
        epsg = self.horizontal_crs_epsg
        if type(epsg) is not int or not 4490 <= epsg <= 4554:
            raise ValueError("CGCS2000 EPSG 4490–4554 required")
        expected = ("LON_LAT_Z_UP", "degree") if epsg == 4490 else ("E_N_Z_UP", "metre")
        if (self.axis_order, self.xy_unit) != expected or self.z_unit != "metre":
            raise ValueError("axis order or unit conflicts with the declared CGCS2000 CRS")

    @property
    def easting_prefix(self):
        epsg = self.horizontal_crs_epsg
        if 4491 <= epsg <= 4501:
            return epsg - 4478
        return epsg - 4488 if 4513 <= epsg <= 4533 else 0

    def metadata(self) -> dict:
        crs = CRS.from_epsg(self.horizontal_crs_epsg)
        params = {p.name: p.value for p in crs.coordinate_operation.params} if crs.is_projected else {}
        return {**asdict(self), "false_easting_m": params.get("False easting"),
                "central_meridian_deg": params.get("Longitude of natural origin")}


def assert_same_crs(left: SpatialReference, right: SpatialReference) -> None:
    if left != right:
        if {left.horizontal_crs_epsg, right.horizontal_crs_epsg} == {4528, 4549}:
            raise ValueError("EPSG:4528/4549 mismatch: 40,000,000 m false-easting prefix")
        raise ValueError("different CGCS2000 declarations require explicit reprojection")


def check_point(coordinate, reference: SpatialReference) -> tuple:
    values = tuple(coordinate)
    if len(values) != 3 or not all(math.isfinite(value) for value in values):
        raise ValueError("expected a finite 3D coordinate")
    x, y, _ = values
    if reference.horizontal_crs_epsg == 4490:
        if not (-180 <= x <= 180 and -90 <= y <= 90):
            raise ValueError("longitude and latitude outside geographic bounds")
    else:
        if not (reference.easting_prefix * 1_000_000 <= x < (reference.easting_prefix + 1) * 1_000_000
                and 0 <= y < 10_000_000):
            raise ValueError("projected coordinate conflicts with declared false-easting prefix or northing")
    return values


def reproject(coordinate, source: SpatialReference, target: SpatialReference) -> tuple:
    x, y, z = check_point(coordinate, source)
    transform = Transformer.from_crs(source.horizontal_crs_epsg, target.horizontal_crs_epsg, always_xy=True)
    east, north = transform.transform(x, y, errcheck=True)
    return check_point((east, north, z), target)


def read_sidecar(path: Path) -> SpatialReference:
    data = json.loads(path.read_bytes())
    if data.pop("schema", None) != "geo-icd/crs-v1":
        raise ValueError("unexpected CRS sidecar schema")
    return SpatialReference(**data)


def write_sidecar(path: Path, reference: SpatialReference) -> None:
    content = {"schema": "geo-icd/crs-v1", **asdict(reference)}
    atomic_write(path, (json.dumps(content, indent=2) + "\n").encode())


def audit_dxf(path: Path, reference: SpatialReference) -> dict:
    raw = Path(path).read_bytes()
    if reference.xy_unit != "metre":
        raise ValueError("DXF geometry requires a projected CRS in metres")
    if b"\0" in raw:
        raise ValueError("binary DXF or NUL bytes are outside the ASCII DXF contract")
    lines = raw.decode("gb18030", errors="strict").splitlines()
    if len(lines) % 2:
        raise ValueError("incomplete DXF group-code pair")
    pairs = [(int(lines[index].strip()), lines[index + 1].strip()) for index in range(0, len(lines), 2)]
    start = next((i + 2 for i in range(len(pairs) - 1)
                  if pairs[i:i + 2] == [(0, "SECTION"), (2, "HEADER")]), None)
    if start is None:
        raise ValueError("DXF HEADER section is required")
    finish = next((i for i in range(start, len(pairs)) if pairs[i] == (0, "ENDSEC")), None)
    if finish is None:
        raise ValueError("unterminated DXF HEADER")
    units = [pairs[i + 1] for i in range(start, finish - 1) if pairs[i] == (9, "$INSUNITS")]
    if units != [(70, "6")]:
        raise ValueError("DXF requires exactly one $INSUNITS=6 (metres)")
    codepage = [pairs[i + 1] for i in range(start, finish - 1) if pairs[i] == (9, "$DWGCODEPAGE")]
    if len(codepage) > 1 or codepage and (
        codepage[0][0] != 3 or codepage[0][1].upper() not in {"ANSI_936", "GB18030", "GBK", "ASCII"}
    ):
        raise ValueError("DXF declared codepage conflicts with the GB18030 import contract")
    return {"encoding": "gb18030", "insunits": 6, "crs": reference.metadata()}
