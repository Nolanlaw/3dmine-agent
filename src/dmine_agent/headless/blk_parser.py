"""Read observed 3DMine container headers and explicit XYZ text exports."""

from collections import Counter
import csv
import math
from pathlib import Path
import re
import struct

BLK_MAGIC = {"3DMine_Block_Model_2.0", "3DMine块体模型 2.0版"}
SOLID_MAGIC = "3DMine_2011_Bin"


def _string(data, offset):
    if offset >= len(data):
        raise ValueError("incomplete length-prefixed string")
    end = offset + 1 + data[offset]
    if end > len(data) or end == offset + 1:
        raise ValueError("invalid length-prefixed string")
    return data[offset + 1:end].decode("gb18030"), end


def block_header(path: Path) -> dict:
    with Path(path).open("rb") as stream:
        data = stream.read(32768)
        stream.seek(0, 2)
        size = stream.tell()
    signature, offset = _string(data, 0)
    if signature not in BLK_MAGIC:
        raise ValueError("unrecognized 3DMine block format")
    prefix = struct.Struct("<2i10dBI")
    if len(data) < offset + prefix.size:
        raise ValueError("truncated block header")
    slots = prefix.unpack_from(data, offset)
    if not all(math.isfinite(value) for value in slots[2:12]):
        raise ValueError("nonfinite block header")
    flag, count = slots[-2:]
    if count > 256:
        raise ValueError("unsupported legacy block attribute dictionary")
    boundary = offset + prefix.size
    fields = []
    for _ in range(count):
        field, boundary = _string(data, boundary)
        if len(data) < boundary + 4:
            raise ValueError("truncated block attribute")
        fields.append({"name": field, "storage_code": struct.unpack_from("<I", data, boundary)[0]})
        boundary += 4
    return {"format": signature, "file_bytes": size, "header_int32_slots": list(slots[:2]),
            "header_float64_slots": list(slots[2:12]), "header_byte": flag, "fields": fields,
            "decoded_bytes": boundary, "opaque_payload_bytes": size - boundary,
            "decode_scope": "observed header and attribute dictionary"}


def solid_header(path: Path) -> dict:
    path = Path(path)
    with path.open("rb") as stream:
        head = stream.read(300)
    signature, offset = _string(head, 0)
    if signature != SOLID_MAGIC or len(head) < offset + 4:
        raise ValueError("unrecognized 3DMine solid format")
    first_class, boundary = _string(head, offset + 4)
    if not re.fullmatch(r"Ac[A-Za-z0-9_]+", first_class):
        raise ValueError("unsupported first solid entity header")
    size = path.stat().st_size
    return {"format": signature, "file_bytes": size, "first_entity_class": first_class,
            "reserved_word": struct.unpack_from("<I", head, offset)[0],
            "decoded_bytes": boundary, "opaque_payload_bytes": size - boundary,
            "decode_scope": "signature and first entity class"}


def line_header(path: Path) -> dict:
    path = Path(path)
    with path.open(encoding="gb18030", newline="") as stream:
        descriptor = stream.readline().strip()
        match = re.fullmatch(r"file_version=(3DMine_\d{4})", stream.readline().strip())
        if not match or ", 3DMine " not in descriptor:
            raise ValueError("unrecognized 3DMine text line header")
        styles, separators, vertices = 0, 0, 0
        counts = Counter()
        lo, hi = [math.inf] * 3, [-math.inf] * 3
        body = False
        for line_number, line in enumerate(stream, 3):
            if not line.strip():
                continue
            fields = line.strip().removesuffix(",").split(",")
            values = [float(value) for value in fields]
            if not all(math.isfinite(value) for value in values):
                raise ValueError(f"nonfinite 3DS record at line {line_number}")
            if not body:
                if len(values) == 8 and not any(values):
                    body = True
                elif len(values) == 9:
                    styles += 1
                else:
                    raise ValueError(f"unsupported 3DS style record at line {line_number}")
                continue
            if len(values) != 4 or not values[0].is_integer():
                raise ValueError(f"unsupported 3DS point record at line {line_number}")
            if not any(values):
                separators += 1
            else:
                vertices += 1
                counts[int(values[0])] += 1
                lo = [min(x, y) for x, y in zip(lo, values[1:])]
                hi = [max(x, y) for x, y in zip(hi, values[1:])]
    if not body:
        raise ValueError("missing 3DS point-section separator")
    return {"format": match[1], "file_bytes": path.stat().st_size, "style_records": styles,
            "separator_records": separators, "vertex_records": vertices,
            "record_ids": {str(key): value for key, value in sorted(counts.items())},
            "xyz_bounds": [lo, hi] if vertices else None,
            "decode_scope": "style record widths and point coordinates"}


def audit_native(path: Path) -> dict:
    path = Path(path)
    readers = {".blk": block_header, ".3dm": solid_header, ".3ds": line_header}
    if path.suffix.lower() not in readers:
        raise ValueError("expected .blk, .3dm or .3ds")
    return readers[path.suffix.lower()](path)


def block_text_stats(path: Path, *, encoding="gb18030", sentinel=-99.0) -> dict:
    """Statistics for CSV or whitespace text with explicit case-insensitive X/Y/Z headers."""
    counts, sums, minimum, maximum = Counter(), Counter(), {}, {}
    missing = Counter()
    with Path(path).open(encoding=encoding, newline="") as stream:
        sample = stream.readline()
        if "\0" in sample:
            raise ValueError("binary data cannot be treated as block text")
        delimiter = "," if "," in sample else "\t" if "\t" in sample else ";" if ";" in sample else None
        stream.seek(0)
        rows = csv.reader(stream, delimiter=delimiter, strict=True) if delimiter else (
            line.split() for line in stream
        )
        try:
            names = [label.strip().casefold() for label in next(rows)]
        except StopIteration as exc:
            raise ValueError("missing block text header") from exc
        if not {"x", "y", "z"} <= set(names) or len(set(names)) != len(names) or "" in names:
            raise ValueError("XYZ headers and unique column names are required")
        n = 0
        categorical = {name for name in names if name in {"type", "domain", "rock", "lithology"}}
        for line, row in enumerate(rows, 2):
            if not any(value.strip() for value in row):
                continue
            if len(row) != len(names):
                raise ValueError(f"block text column mismatch at line {line}")
            n += 1
            for name, value in zip(names, row):
                if name in categorical:
                    continue
                measurement = float(value) if value.strip() else sentinel
                if not math.isfinite(measurement):
                    raise ValueError(f"nonfinite block text value at line {line}")
                if value.strip() == "" or (name not in {"x", "y", "z"} and measurement == sentinel):
                    if name in {"x", "y", "z"}:
                        raise ValueError(f"missing coordinate at line {line}")
                    missing[name] += 1
                    continue
                counts[name] += 1
                sums[name] += measurement
                minimum[name] = min(measurement, minimum.get(name, math.inf))
                maximum[name] = max(measurement, maximum.get(name, -math.inf))
    return {"rows": n, "columns": names, "statistics": {
        name: {"count": counts[name], "missing": missing[name], "min": minimum.get(name),
               "max": maximum.get(name), "mean": sums[name] / counts[name] if counts[name] else None}
        for name in names if name not in categorical
    }}
