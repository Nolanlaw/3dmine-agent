"""Native ASCII STR, MapGIS plaintext, DXF and SVG vector codecs."""

import csv
from io import StringIO
from xml.etree import ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
MAPGIS = {"points.wat": "WMAP9022", "lines.wal": "WMAP9021", "regions.wap": "WMAP9023"}
LINE_STYLE = "1,0,1,0.2,1,1,0,0,0"
STR_NULL = "0, 0.000, 0.000, 0.000,"
STR_END = STR_NULL + " END"
DTM_CHECKSUM_FIELDS = ";algorithm=standard;fields=x,y"


def write_str(stem, points, kind, encoding):
    string = 32000 if kind == "mesh" else 1
    rows = [f"{stem},01-Jan-00,,", "0,0,0,0,0,0,0", *[f"{string},{y},{x},{z}," for x, y, z in points],
            STR_NULL, STR_END]
    return ("\r\n".join(rows) + "\r\n").encode(encoding)


def read_str(raw, kind, encoding):
    rows = list(csv.reader(StringIO(raw.decode(encoding, errors="strict"))))
    expected = "32000" if kind == "mesh" else "1"
    if len(rows) < 4 or rows[1][:1] != ["0"] or rows[-1][:1] != ["0"] or rows[-1][-1].strip() != "END":
        raise ValueError("unexpected single-string profile")
    data = rows[2:-1]
    if data and tuple(cell.strip() for cell in data[-1]) == ("0", "0.000", "0.000", "0.000", ""):
        data = data[:-1]
    if not data or any(len(row) < 4 or row[0].strip() != expected for row in data):
        raise ValueError("unexpected single-string profile")
    return [[float(x), float(y), float(z)] for _, y, x, z, *_ in data]


def surpac_xy_checksum(points):
    """Surpac 2020 standard X/Y checksum over companion STR coordinate records."""
    columns = [0] * 8
    for x, y, _ in points:
        for coordinate in (x, y):
            # printf %8.3f, using only the first eight columns. Space, sign
            # and decimal point contribute 9, independently in each column.
            for i, char in enumerate(f"{float(coordinate):8.3f}"[:8]):
                columns[i] += int(char) if char in "0123456789" else 9
    return "".join(str(value % 10) for value in columns) + "00"


def dtm_neighbours(faces):
    """Return 1-based neighbours across edges AB, BC and CA, or 0 at a boundary."""
    links = [[0, 0, 0] for _ in faces]
    edges = {}
    for triangle, (a, b, c) in enumerate(faces):
        for side, pair in enumerate(((a, b), (b, c), (c, a))):
            edge = tuple(sorted(pair))
            previous = edges.setdefault(edge, (triangle, side))
            if previous == (triangle, side):
                continue
            other, other_side = previous
            if links[other][other_side]:
                raise ValueError("Surpac DTM cannot encode an edge shared by more than two triangles")
            links[triangle][side] = other + 1
            links[other][other_side] = triangle + 1
    return links


def _dtm_metadata(links):
    closed = all(all(row) for row in links)
    closure = "closed=yes,direction=solid" if closed else "closed=no"
    return f"neighbours=yes,validated=true,{closure},algorithm=legacy"


def write_dtm(stem, points, faces, encoding):
    links = dtm_neighbours(faces)
    rows = [f"{stem}.str,{surpac_xy_checksum(points)}{DTM_CHECKSUM_FIELDS}", STR_END,
            "OBJECT, 1, ", f"TRISOLATION, 1, {_dtm_metadata(links)}"]
    for i, (face, neighbours) in enumerate(zip(faces, links, strict=True), 1):
        fields = (i, *(v + 1 for v in face), *neighbours, "")
        rows.append(", ".join(map(str, fields)))
    return ("\r\n".join([*rows, "END"]) + "\r\n").encode(encoding)


def read_dtm(raw, stem, points, encoding):
    rows = [[cell.strip() for cell in row] for row in
            csv.reader(StringIO(raw.decode(encoding, errors="strict")), strict=True) if row]
    if (len(rows) < 6 or rows[1][0] != "0" or rows[1][-1] != "END" or
            rows[2] != ["OBJECT", "1", ""] or rows[3][:2] != ["TRISOLATION", "1"] or rows[-1] != ["END"]):
        raise ValueError("invalid native ASCII DTM layout")
    header = ",".join(rows[0])
    legacy = header == f"{stem}.str,0{DTM_CHECKSUM_FIELDS}"
    if not legacy and header != f"{stem}.str,{surpac_xy_checksum(points)}{DTM_CHECKSUM_FIELDS}":
        raise ValueError("DTM companion filename or XY checksum differs")
    faces, links = [], []
    for i, row in enumerate(rows[4:-1], 1):
        if len(row) != 8 or row[-1] != "":
            raise ValueError("invalid native ASCII DTM triangle record")
        triangle, a, b, c, n1, n2, n3 = map(int, row[:7])
        if (triangle != i or len({a, b, c}) != 3 or not all(1 <= v <= len(points) for v in (a, b, c))):
            raise ValueError("invalid native ASCII DTM vertex reference")
        faces.append([a-1, b-1, c-1])
        links.append([n1, n2, n3])
    if legacy:
        metadata = "neighbours=no,validated=false,algorithm=standard"
        expected = [[0, 0, 0] for _ in faces]
    else:
        expected = dtm_neighbours(faces)
        metadata = _dtm_metadata(expected)
    if ",".join(rows[3][2:]) != metadata or links != expected:
        raise ValueError("DTM closure or neighbour topology differs")
    return faces


def _map_group(kind):
    return {"point": "points.wat", "polygon": "regions.wap"}.get(kind, "lines.wal")


def write_mapgis(features, encoding):
    by_group = {name: [] for name in MAPGIS}
    for feature in features:
        by_group[_map_group(feature["kind"])].append(feature)
    files = {}
    for name, group in by_group.items():
        rows = [MAPGIS[name], str(len(group))]
        for index, feature in enumerate(group, 1):
            if name == "points.wat":
                x, y, _ = feature["coordinates"][0]
                rows.append(f"{x},{y},{index},1,1,1,1,0,0,1,0.2,0,0")
                continue
            rows.append(LINE_STYLE)
            if name == "regions.wap":
                rows += [f"{index},{index}", f"{index},0"]
            coords = feature["coordinates"]
            rows += [str(len(coords)), *[f"{x},{y}" for x, y, _ in coords], "0,0"]
        files[name] = ("\r\n".join(rows) + "\r\n").encode(encoding)
    return files


def _decode_mapgis(raw, name, encoding, labels):
    rows = iter(raw.decode(encoding, errors="strict").splitlines())
    if next(rows, "") != MAPGIS[name] or int(next(rows, "-1")) != len(labels):
        raise ValueError("invalid MapGIS record header or count")
    result = []
    for index, label in enumerate(labels, 1):
        first = next(rows, "").split(",")
        if name == "points.wat":
            if len(first) != 13 or first[2:4] != [str(index), "1"]:
                raise ValueError("invalid MapGIS point record")
            xy = [first[:2]]
        else:
            if len(first) != 9:
                raise ValueError("invalid MapGIS line style")
            if name == "regions.wap":
                if next(rows, "") != f"{index},{index}" or next(rows, "") != f"{index},0":
                    raise ValueError("MapGIS region topology differs from sidecar")
            n = int(next(rows, "-1"))
            if n != label["vertex_count"]:
                raise ValueError("MapGIS vertex count differs from sidecar")
            xy = [next(rows, "").split(",") for _ in range(n)]
            if next(rows, "") != "0,0":
                raise ValueError("unsupported MapGIS terminal record")
        result.append([[float(x), float(y), z] for (x, y), z in zip(xy, label["z"], strict=True)])
    if next(rows, None) is not None:
        raise ValueError("unexpected trailing MapGIS data")
    return iter(result)


def read_mapgis(files, labels, encoding):
    decoded = {name: _decode_mapgis(files[name], name, encoding, [label for label in labels
                if _map_group(label["kind"]) == name]) for name in MAPGIS}
    return [next(decoded[_map_group(label["kind"])]) for label in labels]


def write_svg(features, encoding):
    points = [point for feature in features for point in feature["coordinates"]]
    x, y, _ = zip(*points) if points else ([0], [0], [0])
    width, height = max(max(x) - min(x), 1), max(max(y) - min(y), 1)
    stroke = min(width, height) / 100
    svg = ET.Element("svg", {"xmlns": SVG, "viewBox": f"{min(x) - stroke} {-max(y) - stroke} "
                         f"{width + 2*stroke} {height + 2*stroke}",
                         "width": "160mm", "height": "110mm"})
    plot = ET.SubElement(svg, "g", {"transform": "scale(1,-1)", "fill": "none",
                                   "stroke": "#213728", "stroke-width": str(stroke)})
    for index, feature in enumerate(features, 1):
        coords = feature["coordinates"]
        if feature["kind"] == "point":
            a, b, _ = coords[0]
            ET.SubElement(plot, "circle", {"id": f"g{index}", "cx": str(a), "cy": str(b), "r": str(stroke)})
        else:
            ET.SubElement(plot, "polyline", {"id": f"g{index}", "points": " ".join(
                f"{a},{b}" for a, b, _ in coords), "stroke": "none" if feature["kind"] == "mesh" else "#213728"})
            for i, face in enumerate(feature["faces"], 1):
                ET.SubElement(plot, "polygon", {"id": f"g{index}-f{i}", "points": " ".join(
                    f"{coords[j][0]},{coords[j][1]}" for j in face)})
    return ET.tostring(svg, encoding="unicode").encode(encoding)


def read_svg(raw, labels, encoding):
    text = raw.decode(encoding, errors="strict")
    if "<!" in text:
        raise ValueError("SVG declarations are outside the exchange profile")
    svg = ET.fromstring(text)
    group, = list(svg)
    if svg.tag != f"{{{SVG}}}svg" or group.tag != f"{{{SVG}}}g" or group.get("transform") != "scale(1,-1)":
        raise ValueError("unexpected SVG profile")
    rows = iter(group)

    def element(tag, identity):
        row = next(rows, None)
        if row is None or row.tag != f"{{{SVG}}}{tag}" or row.get("id") != identity:
            raise ValueError("unexpected SVG element")
        return row

    result = []
    for i, label in enumerate(labels, 1):
        if label["kind"] == "point":
            row = element("circle", f"g{i}")
            points = [[float(row.attrib["cx"]), float(row.attrib["cy"])]]
        else:
            row = element("polyline", f"g{i}")
            points = [list(map(float, point.split(","))) for point in row.get("points", "").split()]
            for n, face in enumerate(label["faces"], 1):
                triangle = element("polygon", f"g{i}-f{n}")
                if [list(map(float, p.split(","))) for p in triangle.attrib["points"].split()] != [points[j] for j in face]:
                    raise ValueError("SVG triangle topology differs")
        result.append(points)
    if next(rows, None) is not None:
        raise ValueError("unexpected trailing SVG geometry")
    return result


def write_dxf(features, encoding):
    pairs = [(0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1021" if encoding == "utf-8" else "AC1015"),
             (9, "$INSUNITS"), (70, "6")]
    if encoding == "gb18030":
        pairs += [(9, "$DWGCODEPAGE"), (3, "ANSI_936")]
    pairs += [(0, "ENDSEC"), (0, "SECTION"), (2, "ENTITIES")]
    for index, feature in enumerate(features, 1):
        layer = (8, f"g{index}")
        coords = feature["coordinates"]
        if feature["kind"] == "point":
            pairs += [(0, "POINT"), layer, *zip((10, 20, 30), coords[0])]
            continue
        flag = 8 | (1 if feature["kind"] == "polygon" else 0)
        pairs += [(0, "POLYLINE"), layer, (66, 1), (70, flag), (10, 0), (20, 0), (30, 0)]
        for point in coords:
            pairs += [(0, "VERTEX"), layer, (70, 32), *zip((10, 20, 30), point)]
        pairs += [(0, "SEQEND"), layer]
        for face in feature["faces"]:
            pairs += [(0, "3DFACE"), layer]
            for i, vertex in enumerate([*face, face[-1]]):
                pairs += list(zip((10+i, 20+i, 30+i), coords[vertex]))
    return ("\r\n".join(f"{key}\r\n{value}" for key, value in pairs + [(0, "ENDSEC"), (0, "EOF")]) +
            "\r\n").encode(encoding)


def read_dxf(raw, labels, encoding):
    lines = raw.decode(encoding, errors="strict").splitlines()
    pairs = [(int(a), b) for a, b in zip(lines[::2], lines[1::2], strict=True)]
    expected_header = [(0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1021" if encoding == "utf-8" else "AC1015"),
                       (9, "$INSUNITS"), (70, "6")]
    if encoding == "gb18030":
        expected_header += [(9, "$DWGCODEPAGE"), (3, "ANSI_936")]
    expected_header += [(0, "ENDSEC"), (0, "SECTION"), (2, "ENTITIES")]
    if pairs[:len(expected_header)] != expected_header or pairs[-2:] != [(0, "ENDSEC"), (0, "EOF")]:
        raise ValueError("DXF requires a supported encoding and INSUNITS=6 (metres)")
    entities = []
    for key, value in pairs[len(expected_header):-2]:
        if key == 0:
            entities.append((value, {}))
        elif not entities or key in entities[-1][1]:
            raise ValueError("invalid DXF entity fields")
        else:
            entities[-1][1][key] = value
    rows = iter(entities)

    def record(kind, layer):
        category, props = next(rows, (None, {}))
        if category != kind or props.get(8) != layer:
            raise ValueError(f"missing DXF {kind} in {layer}")
        return props

    def coordinate(props, i=0):
        return [float(props[axis + i]) for axis in (10, 20, 30)]

    result = []
    for i, label in enumerate(labels, 1):
        layer, kind = f"g{i}", label["kind"]
        if kind == "point":
            points = [coordinate(record("POINT", layer))]
        else:
            polyline = record("POLYLINE", layer)
            if polyline[70] != str(8 | (1 if kind == "polygon" else 0)):
                raise ValueError("incorrect DXF polyline closure")
            points = [coordinate(record("VERTEX", layer)) for _ in range(label["vertex_count"])]
            record("SEQEND", layer)
            for face in label["faces"]:
                data = record("3DFACE", layer)
                if [coordinate(data, j) for j in range(4)] != [points[j] for j in [*face, face[-1]]]:
                    raise ValueError("DXF triangle topology differs")
        result.append(points)
    if next(rows, None) is not None:
        raise ValueError("unexpected trailing DXF entities")
    return result
