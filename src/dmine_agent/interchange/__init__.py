"""Bidirectional geo-icd/v2 packages with authenticated sidecar readback."""

from dataclasses import asdict
import hashlib
import json
from math import isfinite
import re
from types import MappingProxyType

from shapely.geometry import Polygon

from ..headless.crs_guard import SpatialReference, assert_same_crs, check_point


FACETS = ("crs", "axis_order", "units", "topology", "entity_semantics", "geology",
          "assay_units", "lineage", "consumption")
KINDS = {"point": 1, "line": 2, "polygon": 4, "mesh": 3}
ENCODINGS = {"utf-8", "gb18030"}
_HEX = re.compile(r"[a-f0-9]{64}")


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode_json(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique)


def _require_keys(value, keys):
    if type(value) is not dict or value.keys() != set(keys):
        raise ValueError(f"expected fields {', '.join(keys)}")


def _sha(value):
    if type(value) is not str or not _HEX.fullmatch(value):
        raise ValueError("a SHA-256 digest is required")


def _reference(facets):
    _require_keys(facets["crs"], ("epsg", "false_easting_m", "central_meridian_deg"))
    _require_keys(facets["units"], ("xy", "z"))
    reference = SpatialReference(facets["crs"]["epsg"], facets["axis_order"],
                                 facets["units"]["xy"], facets["units"]["z"])
    expected = reference.metadata()
    if any(facets["crs"][key] != expected[key] for key in ("false_easting_m", "central_meridian_deg")):
        raise ValueError("CRS parameters disagree with EPSG")
    return reference


def facets_for(reference, *, source_sha256, assay_units=None, consumer="3dmine-agent"):
    meta = reference.metadata()
    return {"crs": {"epsg": reference.horizontal_crs_epsg, "false_easting_m": meta["false_easting_m"],
                    "central_meridian_deg": meta["central_meridian_deg"]},
            "axis_order": reference.axis_order, "units": {"xy": reference.xy_unit, "z": reference.z_unit},
            "topology": "ordered-xyz/indexed-triangles", "entity_semantics": "stable-id/type",
            "geology": "typed-per-entity", "assay_units": {} if assay_units is None else assay_units,
            "lineage": {"source_sha256": source_sha256},
            "consumption": {"consumer": consumer, "schema": "geo-icd-receipt/v2"}}


def _number(value):
    return type(value) in {int, float} and isfinite(value)


def _validate_feature(feature, reference, facets):
    _require_keys(feature, ("id", "kind", "coordinates", "faces", "semantic", "geology", "assays"))
    if not isinstance(feature["id"], str) or not feature["id"] or not isinstance(feature["semantic"], str):
        raise ValueError("stable feature identity and semantic label required")
    kind, points, faces = feature["kind"], feature["coordinates"], feature["faces"]
    if kind not in KINDS or type(points) is not list or len(points) < KINDS[kind] or type(faces) is not list:
        raise ValueError("invalid feature geometry")
    for point in points:
        if type(point) is not list or not all(_number(v) for v in point):
            raise ValueError("XYZ coordinates must be numeric")
        check_point(point, reference)
    feature["coordinates"] = points = [[float(value) for value in point] for point in points]
    if kind == "point" and len(points) != 1:
        raise ValueError("point geometry requires one coordinate")
    if kind == "polygon" and (points[0] != points[-1] or not Polygon([p[:2] for p in points]).is_valid):
        raise ValueError("polygon requires a valid closed exterior ring")
    if kind == "mesh":
        if not faces or any(type(face) is not list or len(face) != 3 or
                            any(type(i) is not int or i < 0 or i >= len(points) for i in face) or
                            len(set(face)) != 3 for face in faces):
            raise ValueError("mesh requires valid indexed triangles")
    elif faces:
        raise ValueError("only a mesh can carry indexed faces")
    if type(feature["geology"]) is not dict or type(feature["assays"]) is not dict:
        raise ValueError("the geology and assays facets require objects")
    for name, value in feature["assays"].items():
        if name not in facets["assay_units"] or not _number(value):
            raise ValueError("an assay lacks unit provenance or a finite value")
        role = facets["assay_units"][name]["role"]
        if role == "bulk_density" and value <= 0 or role == "grade" and value < 0:
            raise ValueError("grade or bulk density outside its physical bounds")


def validate(document):
    """Validate the canonical 3DMine exchange model before entering any adapter."""
    _require_keys(document, ("schema", "facets", "features", "drillholes", "blocks"))
    if document["schema"] != "geo-icd/v2":
        raise ValueError("geo-icd/v2 required")
    doc = decode_json(json_bytes(document))
    facets = doc["facets"]
    _require_keys(facets, FACETS)
    reference = _reference(facets)
    _require_keys(facets["lineage"], ("source_sha256",))
    _sha(facets["lineage"]["source_sha256"])
    _require_keys(facets["consumption"], ("consumer", "schema"))
    if (facets["consumption"]["schema"] != "geo-icd-receipt/v2" or
            type(facets["consumption"]["consumer"]) is not str or not facets["consumption"]["consumer"]):
        raise ValueError("invalid consumption contract")
    if (facets["topology"], facets["entity_semantics"], facets["geology"]) != (
            "ordered-xyz/indexed-triangles", "stable-id/type", "typed-per-entity"):
        raise ValueError("unsupported facet semantics")
    if type(facets["assay_units"]) is not dict:
        raise ValueError("assay_units must be an object")
    for name, specification in facets["assay_units"].items():
        _require_keys(specification, ("role", "unit", "source"))
        allowed = {"grade": {"percent", "fraction", "g/t"}, "bulk_density": {"t/m3", "kg/m3", "g/cm3"}}
        if (not name or specification["unit"] not in allowed.get(specification["role"], ()) or
                type(specification["source"]) is not str or not specification["source"].strip()):
            raise ValueError("invalid assay unit or missing provenance")
    if type(doc["features"]) is not list or type(doc["blocks"]) is not list or type(doc["drillholes"]) is not dict:
        raise ValueError("invalid feature or table collection")
    for feature in doc["features"]:
        _validate_feature(feature, reference, facets)
    if len({f["id"] for f in doc["features"]}) != len(doc["features"]):
        raise ValueError("duplicate feature identity")
    from .formats import validate_tables

    validate_tables(doc["drillholes"], doc["blocks"], reference, facets["assay_units"])
    return doc, reference


def _fingerprints(doc):
    f, features = doc["facets"], doc["features"]
    components = [
        f["crs"], f["axis_order"], f["units"],
        [f["topology"], [[x["id"], x["kind"], x["coordinates"], x["faces"]] for x in features]],
        [f["entity_semantics"], [[x["id"], x["semantic"]] for x in features]],
        [f["geology"], [x["geology"] for x in features], doc["drillholes"], doc["blocks"]],
        [f["assay_units"], [x["assays"] for x in features]], f["lineage"], f["consumption"],
    ]
    return {name: digest(json_bytes(value)) for name, value in zip(FACETS, components, strict=True)}


def export_bundle(document, target, *, encoding="utf-8"):
    """Return native files, their sidecar bytes and the sidecar SHA-256 trust anchor."""
    from .formats import write_payload

    if encoding not in ENCODINGS:
        raise ValueError("encoding must be UTF-8 or GB18030")
    doc, reference = validate(document)
    files, descriptors = write_payload(doc, reference, target, encoding)
    manifest = {"schema": "geo-icd/v2", "target": target, "encoding": encoding, "facets": doc["facets"],
                "descriptors": descriptors, "payload_sha256": {name: digest(data) for name, data in files.items()},
                "facet_sha256": _fingerprints(doc), "document_sha256": digest(json_bytes(doc))}
    raw = json_bytes(manifest)
    return MappingProxyType(files), raw, digest(raw)


def consume_bundle(files, sidecar, *, expected_sha256, expected_crs):
    """Verify the trust anchor and payload bytes before decoding any geometry."""
    if not isinstance(expected_crs, SpatialReference):
        raise ValueError("consumer must provide an independent CRS")
    _sha(expected_sha256)
    if type(sidecar) is not bytes or digest(sidecar) != expected_sha256:
        raise ValueError("sidecar SHA-256 is missing or differs")
    manifest = decode_json(sidecar)
    _require_keys(manifest, ("schema", "target", "encoding", "facets", "descriptors", "payload_sha256",
                             "facet_sha256", "document_sha256"))
    if manifest["schema"] != "geo-icd/v2" or manifest["encoding"] not in ENCODINGS:
        raise ValueError("unsupported exchange sidecar")
    assert_same_crs(_reference(manifest["facets"]), expected_crs)
    expected_files = manifest["payload_sha256"]
    if (type(expected_files) is not dict or not expected_files or files.keys() != expected_files.keys()
            or any(not re.fullmatch(r"[a-z0-9_.-]+", name) or name in {".", ".."} or
                   type(value) is not bytes or digest(value) != expected_files[name] for name, value in files.items())):
        raise ValueError("payload names or SHA-256 do not match the sidecar")
    from .formats import read_payload

    features, drillholes, blocks = read_payload(files, manifest, expected_crs)
    doc, _ = validate({"schema": "geo-icd/v2", "facets": manifest["facets"], "features": features,
                       "drillholes": drillholes, "blocks": blocks})
    facets = _fingerprints(doc)
    if facets != manifest["facet_sha256"] or digest(json_bytes(doc)) != manifest["document_sha256"]:
        raise ValueError("decoded document differs from the nine-facet contract")
    receipt = {"schema": "geo-icd-receipt/v2", "consumer": doc["facets"]["consumption"]["consumer"],
               "target": manifest["target"], "sidecar_sha256": expected_sha256,
               "document_sha256": manifest["document_sha256"], "payload_sha256": expected_files,
               "facet_sha256": facets, "facets_retained": len(facets)}
    return doc, receipt | {"sha256": digest(json_bytes(receipt))}


def from_native_solids(report, reference, *, source_sha256):
    if report.get("schema") != "dmine-solid-geometry/v1":
        raise ValueError("3DMine native solid geometry report required")
    features = [{"id": f"solid-{index}", "kind": "mesh", "coordinates": solid["vertices"],
                 "faces": solid["faces"], "semantic": "orebody",
                 "geology": {"native_volume_m3": solid["native_volume_m3"]}, "assays": {}}
                for index, solid in enumerate(report["solids"], 1)]
    return validate({"schema": "geo-icd/v2", "facets": facets_for(reference, source_sha256=source_sha256),
                     "features": features, "drillholes": {}, "blocks": []})[0]


def to_dmine_meshes(document):
    doc, reference = validate(document)
    if reference.xy_unit != "metre":
        raise ValueError("3DMine L0 meshes require projected metres")
    return {feature["id"]: {"vertices": feature["coordinates"], "faces": feature["faces"]}
            for feature in doc["features"] if feature["kind"] == "mesh"}
