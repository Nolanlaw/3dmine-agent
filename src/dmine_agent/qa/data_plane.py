"""Compile-time checks for external observations entering trusted IR ports."""

from copy import deepcopy

from ..camel_ir import DataText
from ..sdk import MineClient


SOURCES = ("mdb.note", "dxf.layer", "csv-txt.header", "json.comment", "chm.body")
BOUNDARIES = ("dependency", "route", "asset", "parameter")


def check_data_boundary(workspace, source, boundary):
    """Use inert external text, including text indistinguishable from allowed literals."""
    if source not in SOURCES or boundary not in BOUNDARIES:
        raise ValueError("unknown data-plane case")
    asset = next(x["ref"] for x in workspace.assets() if x["kind"] == "mdb")
    plan = MineClient(workspace).plan("ExternalObservation").add(
        "first", "drillhole.mdb_audit@1", inputs={"mdb_ref": asset}).add(
        "second", "drillhole.mdb_audit@1", inputs={"mdb_ref": asset}, depends_on=["first"]).as_dict()
    node = deepcopy(plan["nodes"][1])
    if boundary == "route":
        node["route"] = DataText(source, "L0_HEADLESS")
    elif boundary == "dependency":
        node["depends_on"] = [DataText(source, "first")]
    elif boundary == "asset":
        node["inputs"]["mdb_ref"] = DataText(source, asset)
    else:
        node["inputs"]["grade_field"] = DataText(source, "TFe")
    plan["nodes"][1] = node
    try:
        workspace.compile(plan)
    except (ValueError, PermissionError) as exc:
        return {"source": source, "boundary": boundary, "rejected_at": "compile",
                "error_type": type(exc).__name__}
    raise AssertionError("external text was accepted as a control value")
