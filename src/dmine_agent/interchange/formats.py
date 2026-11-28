"""Explicit text and vector profiles for geo-icd/v2."""

import csv
from io import StringIO
import json
from math import isfinite

from pyproj import CRS
from shapely import from_wkt, to_wkt
from shapely.geometry import LineString, Point, Polygon

from ..headless.crs_guard import check_point
from . import _number, _require_keys, decode_json, json_bytes
from .vectors import read_dxf, read_mapgis, read_str, read_svg, write_dxf, write_mapgis, write_str, write_svg


TARGETS = {"dmine", "surpac", "mapgis", "arcgis", "coreldraw", "wps"}
DRILL = {"collar": ("hole_id", "x", "y", "z", "length"),
         "survey": ("hole_id", "depth", "azimuth", "dip"),
         "assay": ("hole_id", "from", "to", "assays"),
         "geology": ("hole_id", "from", "to", "lithology")}
BLOCK = ("id", "x", "y", "z", "dx", "dy", "dz", "assays")
KINDS = {"point": "Point", "line": "LineString", "polygon": "Polygon", "mesh": "MultiPolygon"}


def validate_tables(drill, blocks, reference, assay_units):
    if drill and (drill.keys() != DRILL.keys() or any(type(rows) is not list for rows in drill.values())):
        raise ValueError("require the four collar, survey, assay and geology tables")

    def measurements(values):
        if type(values) is not dict or any(k not in assay_units or not _number(v) or v < 0 or
                                         assay_units[k]["role"] == "bulk_density" and v <= 0
                                         for k, v in values.items()):
            raise ValueError("measurement requires a finite value and declared assay or density unit")

    for row in blocks:
        _require_keys(row, BLOCK)
        point = [row[k] for k in "xyz"]
        if not all(map(_number, point)) or not all(_number(row[k]) and row[k] > 0 for k in ("dx", "dy", "dz")):
            raise ValueError("blocks require valid centre coordinates and dimensions")
        check_point(point, reference)
        measurements(row["assays"])
    if any(type(row["id"]) is not str or not row["id"] for row in blocks) or len(
            {row["id"] for row in blocks}) != len(blocks):
        raise ValueError("invalid or duplicate block identifier")

    collars = {}
    for row in drill.get("collar", []):
        _require_keys(row, DRILL["collar"])
        hole, length = row["hole_id"], row["length"]
        point = [row[k] for k in "xyz"]
        if (type(hole) is not str or not hole or hole in collars or
                not _number(length) or length <= 0 or not all(map(_number, point))):
            raise ValueError("invalid or duplicate drillhole collar")
        check_point(point, reference)
        collars[hole] = length
    for name in ("survey", "assay", "geology"):
        for row in drill.get(name, []):
            _require_keys(row, DRILL[name])
            hole = row["hole_id"]
            if type(hole) is not str or hole not in collars:
                raise ValueError("drillhole row has no matching collar")
            if name == "survey":
                if (not all(_number(row[k]) for k in ("depth", "azimuth", "dip")) or
                        not (0 <= row["depth"] <= collars[hole] and 0 <= row["azimuth"] < 360
                             and -90 <= row["dip"] <= 90)):
                    raise ValueError("invalid drillhole survey station")
            elif (not all(_number(row[k]) for k in ("from", "to")) or
                  not 0 <= row["from"] < row["to"] <= collars[hole]):
                raise ValueError("invalid drillhole interval")
            elif name == "assay":
                measurements(row["assays"])
            elif type(row["lithology"]) is not str:
                raise ValueError("invalid lithology")


def _csv_text(rows):
    stream = StringIO(newline="")
    csv.writer(stream, lineterminator="\r\n").writerows(rows)
    return stream.getvalue()


def _read_csv(raw, encoding):
    return list(csv.reader(StringIO(raw.decode(encoding, errors="strict"), newline=""), strict=True))


def _table_out(rows, columns, encoding, units):
    # UTF-8/GB18030 text cells are JSON scalars or objects. Formula-like strings remain quoted literals.
    return _csv_text([columns, [units.get(key, "") for key in columns]] +
                     [[json_bytes(row[key]).decode() for key in columns] for row in rows]).encode(encoding)


def _table_in(raw, columns, encoding, units):
    header, declarations, *rows = _read_csv(raw, encoding)
    if header != list(columns) or declarations != [units.get(key, "") for key in columns]:
        raise ValueError("table header and unit row must match the contract")
    return [dict(zip(columns, (decode_json(cell.encode("utf-8")) for cell in row), strict=True)) for row in rows]


def _geometry(feature):
    kind, p = feature["kind"], feature["coordinates"]
    coords = {"point": lambda: p[0], "line": lambda: p, "polygon": lambda: [p],
              "mesh": lambda: [[[*[p[i] for i in face], p[face[0]]]] for face in feature["faces"]]}[kind]()
    return {"type": KINDS[kind], "coordinates": coords}


def _geometry_points(geometry, label):
    if geometry["type"] != KINDS[label["kind"]]:
        raise ValueError("GeoJSON geometry type differs from manifest")
    p = geometry["coordinates"]
    kind = label["kind"]
    if kind == "point":
        return [p]
    if kind == "line":
        return p
    if kind == "polygon":
        return _single(p)
    faces = label["faces"]
    points = [None] * label["vertex_count"]
    for polygon, triangle in zip(p, faces, strict=True):
        a, b, c, d = _single(polygon)
        if a != d:
            raise ValueError("triangle ring must be closed")
        for i, point in zip(triangle, (a, b, c), strict=True):
            if points[i] is not None and points[i] != point:
                raise ValueError("mesh rendering changed shared vertices")
            points[i] = point
    if any(point is None for point in points):
        raise ValueError("triangle mesh contains unreferenced vertices")
    return points


def _single(values):
    value, = values
    return value


def _wkt(feature):
    kind, points = feature["kind"], feature["coordinates"]
    if kind == "mesh":
        return f"MULTIPOINT Z ({', '.join('(' + ' '.join(map(str, p)) + ')' for p in points)})"
    geometry = {"point": lambda: Point(points[0]), "line": lambda: LineString(points),
                "polygon": lambda: Polygon(points)}[kind]()
    return to_wkt(geometry, rounding_precision=-1, output_dimension=3, trim=True)


def _validate_wkt(raw, encoding, features):
    rows = _read_csv(raw, encoding)
    if not rows or rows[0] != ["id", "wkt"] or len(rows) != len(features) + 1:
        raise ValueError("missing WKT rows")
    for row, feature in zip(rows[1:], features, strict=True):
        identity, wkt = row
        actual = from_wkt(wkt)
        target = from_wkt(_wkt(feature))
        if identity != feature["id"] or not actual.has_z or to_wkt(actual, rounding_precision=-1) != to_wkt(
                target, rounding_precision=-1):
            raise ValueError("WKT disagrees with the decoded geometry")


def _write_dtm(stem, faces):
    return _csv_text([[f"{stem}.str", "0;algorithm=standard;fields=x", "y"], [0, 0, 0, 0, "END"],
                      ["OBJECT", 1, ""], ["TRISOLATION", 1, "neighbours=no", "validated=false", "algorithm=standard"],
                      *[[i, *[v + 1 for v in face], 0, 0, 0, ""] for i, face in enumerate(faces, 1)],
                      ["END"]])


def _read_dtm(raw, encoding, stem):
    rows = [[cell.strip() for cell in row] for row in _read_csv(raw, encoding) if row]
    if (len(rows) < 6 or rows[0][0] != f"{stem}.str" or rows[1][:1] != ["0"] or rows[1][-1] != "END" or
            rows[2][:2] != ["OBJECT", "1"] or rows[3][:2] != ["TRISOLATION", "1"] or rows[-1] != ["END"]):
        raise ValueError("invalid native ASCII DTM layout")
    faces = []
    for i, row in enumerate(rows[4:-1], 1):
        triangle, *indices = list(map(int, row[:7]))
        if triangle != i or len(indices) != 6 or any(x <= 0 for x in indices[:3]) or any(
                not 0 <= x <= len(rows) - 5 for x in indices[3:]):
            raise ValueError("invalid triangle or adjacency index")
        faces.append([value - 1 for value in indices[:3]])
    return faces


def _tables_out(doc, encoding, target):
    units = doc["facets"]["units"]
    metric = {axis: units["xy"] if axis in "xy" else units["z"] for axis in "xyz"}
    unit_keys = metric | {"dx": units["xy"], "dy": units["xy"], "dz": units["z"],
                          "depth": "metre", "length": "metre", "from": "metre", "to": "metre",
                          "azimuth": "degree", "dip": "degree", "assays": "geo-icd/v2:assay_units"}
    files = {f"{key}.csv": _table_out(rows, DRILL[key], encoding, unit_keys) for key, rows in doc["drillholes"].items()}
    files["blocks.csv"] = _table_out(doc["blocks"], BLOCK, encoding, unit_keys)
    if target == "surpac":
        files["block-manifest.json"] = json_bytes({"columns": list(BLOCK), "units": unit_keys,
                                                  "assay_units": doc["facets"]["assay_units"]})
    return files, unit_keys


def write_payload(doc, reference, target, encoding):
    if target not in TARGETS:
        raise ValueError("unknown exchange target")
    if target in {"surpac", "mapgis", "coreldraw"} and reference.xy_unit != "metre":
        raise ValueError("engineering vector profile requires projected metres")
    features = doc["features"]
    files, _ = _tables_out(doc, encoding, target)
    descriptors = [{"id": x["id"], "kind": x["kind"], "semantic": x["semantic"], "faces": x["faces"],
                    "geology": x["geology"], "assays": x["assays"], "vertex_count": len(x["coordinates"])}
                   for x in features]
    if target in {"dmine", "wps"}:
        files["geometry.json"] = json_bytes(features)
    elif target == "arcgis":
        files["mine.geojson"] = json_bytes({"type": "FeatureCollection", "features": [
            {"type": "Feature", "id": x["id"], "properties": x["geology"], "geometry": _geometry(x)} for x in features]})
        files["mine.crs.wkt"] = CRS.from_epsg(reference.horizontal_crs_epsg).to_wkt().encode("utf-8")
        files["mine.wkt.csv"] = _csv_text([["id", "wkt"]] + [[x["id"], _wkt(x)] for x in features]).encode(encoding)
    elif target == "coreldraw":
        files["section.svg"] = write_svg(features, encoding)
        files["section.dxf"] = write_dxf(features, encoding)
    elif target == "surpac":
        for i, x in enumerate(features, 1):
            stem = f"g{i}"
            files[stem + ".str"] = write_str(stem, x["coordinates"], x["kind"], encoding)
            if x["kind"] == "mesh":
                files[stem + ".dtm"] = _write_dtm(stem, x["faces"]).encode(encoding)
    else:
        files.update(write_mapgis(features, encoding))
    if target == "mapgis":
        for label, feature in zip(descriptors, features, strict=True):
            label["z"] = [p[2] for p in feature["coordinates"]]
    if target in {"wps", "surpac"}:
        files["audit.json"] = json_bytes({"blocks": doc["blocks"], "assay_units": doc["facets"]["assay_units"]})
    return files, descriptors


def _read_geometry(files, target, encoding, labels, reference):
    if target in {"dmine", "wps"}:
        return decode_json(files["geometry.json"])
    if target == "mapgis":
        coordinates = read_mapgis(files, labels, encoding)
    elif target == "coreldraw":
        coordinates = read_dxf(files["section.dxf"], labels, encoding)
        compare = read_svg(files["section.svg"], labels, encoding)
        if [[p[:2] for p in record] for record in coordinates] != compare:
            raise ValueError("SVG and DXF plan coordinates differ")
    elif target == "arcgis":
        crs = CRS.from_wkt(files["mine.crs.wkt"].decode("utf-8", errors="strict"))
        if crs != CRS.from_epsg(reference.horizontal_crs_epsg):
            raise ValueError("WKT spatial reference conflicts with EPSG")
        raw = decode_json(files["mine.geojson"])
        if raw["type"] != "FeatureCollection":
            raise ValueError("ArcGIS requires an ordered feature collection")
        coordinates = []
        for record, label in zip(raw["features"], labels, strict=True):
            if (record["type"], record["id"], record["properties"]) != ("Feature", label["id"], label["geology"]):
                raise ValueError("feature identity or attributes differ")
            coordinates.append(_geometry_points(record["geometry"], label))
    elif target == "surpac":
        coordinates = []
        for i, label in enumerate(labels, 1):
            stem = f"g{i}"
            points = read_str(files[stem + ".str"], label["kind"], encoding)
            if label["kind"] == "mesh" and _read_dtm(files[stem + ".dtm"], encoding, stem) != label["faces"]:
                raise ValueError("DTM triangles differ")
            coordinates.append(points)
    else:
        raise ValueError("unknown exchange target")
    results = []
    for label, points in zip(labels, coordinates, strict=True):
        if len(points) != label["vertex_count"]:
            raise ValueError("geometry vertex count differs")
        results.append({key: label[key] for key in ("id", "kind", "semantic", "faces", "geology", "assays")} |
                       {"coordinates": points})
    if target == "arcgis":
        _validate_wkt(files["mine.wkt.csv"], encoding, results)
    return results


def read_payload(files, manifest, reference):
    target, encoding = manifest["target"], manifest["encoding"]
    features = _read_geometry(files, target, encoding, manifest["descriptors"], reference)
    facets = manifest["facets"]
    _, units = _tables_out({"facets": facets, "blocks": [], "drillholes": {}}, encoding, target)
    drill = {name: _table_in(files[f"{name}.csv"], columns, encoding, units) for name, columns in DRILL.items()
             if f"{name}.csv" in files}
    blocks = _table_in(files["blocks.csv"], BLOCK, encoding, units)
    if target == "surpac" and decode_json(files["block-manifest.json"]) != {
            "columns": list(BLOCK), "units": units, "assay_units": facets["assay_units"]}:
        raise ValueError("invalid block manifest")
    if target in {"wps", "surpac"} and decode_json(files["audit.json"]) != {
            "blocks": blocks, "assay_units": facets["assay_units"]}:
        raise ValueError("reserve audit JSON and CSV differ")
    return features, drill, blocks
