# geo-icd/v2 | 地质数据交换契约

The Python package `dmine_agent.interchange` converts a canonical 3DMine
document to and from actual text, vector and table files. A consumer supplies
an independent CRS and the expected SHA-256 of the manifest. Preserve both
outside the bundle when transferring it.

`dmine_agent.interchange` 在 3DMine 交换文档和各应用的明码、矢量及表格文件之间
双向转换。消费时须由调用方独立给出 CRS 与清单 SHA-256。交付时将这两项验收值
与数据包独立保存。

## 九项属性 | Nine facets

| Facet | Required contract / 必填契约 |
| --- | --- |
| `crs` | Integer CGCS2000 EPSG, false easting and central meridian. Parameters must match the EPSG definition. |
| `axis_order` | `E_N_Z_UP` for projected coordinates or `LON_LAT_Z_UP` for EPSG:4490. The Surpac STR codec explicitly decodes native Y/X/Z. |
| `units` | Metres for elevation and projected XY. Longitude and latitude use degrees. Engineering vector profiles require projected metres. |
| `topology` | Ordered XYZ vertices, one point, polyline, a closed exterior polygon ring, or indexed mesh triangles. Mesh indices are zero-based in the canonical document. |
| `entity_semantics` | Unique stable string ID, geometry kind and a domain label such as `orebody`, `collar` or `section`. |
| `geology` | Typed per-entity JSON attributes, drillhole table relationships and block records. Chinese text is preserved. |
| `assay_units` | Named grade/density fields carry a role, unit and source. Supported grade units are `percent`, `fraction` and `g/t`. Density units are `t/m3`, `kg/m3` and `g/cm3`. Values and original units round-trip without conversion. |
| `lineage` | Record the source asset SHA-256. The manifest binds each payload SHA-256, the canonical document SHA-256 and all nine facet SHA-256 values. |
| `consumption` | Identify the consumer and require a `geo-icd-receipt/v2` with its own SHA-256 seal. A failed check yields no consumption receipt. |

## 文件剖面 | Supported profiles

| Target | Payload and readback |
| --- | --- |
| 3DMine | Canonical `geometry.json` and engineering tables. `from_native_solids` consumes the bridge's `dmine-solid-geometry/v1` output. `to_dmine_meshes` supplies the SDK's L0 mesh shape for validation. |
| Surpac | ASCII `gN.str` strings and paired `gN.dtm` triangles. Meshes carry a Surpac 2020 XY checksum, ordered 1-based vertex references and reciprocal neighbours. `blocks.csv` and `block-manifest.json` carry block centres, dimensions, grades and density provenance. |

The STR writer ends each segment with a null record, followed by the file end
record. The paired DTM numbers triangle neighbours across edges AB, BC and CA
and uses zero on the boundary. The standard checksum formats the stored X and Y
coordinates as `%8.3f`, substitutes 9 for non-digits, sums the first eight
columns modulo ten and appends two zeroes. Formatting for the checksum leaves
the serialized coordinates unchanged. The consumer still reads bundles from
the previous ASCII profile and verifies the trusted manifest and per-file hashes.
The archived course sample has nine neighbour records with indices that differ
from the actual shared edges. Its XY checksum matches the companion STR.
New exports derive their adjacency directly from triangle edges.
| MapGIS | WT/WL/WP exchange via corresponding `points.wat` (WMAP9022), `lines.wal` (WMAP9021) and `regions.wap` (WMAP9023) plaintext. Closed arcs use region and endpoint IDs. Z and mesh connectivity stay in the authenticated sidecar for the two-dimensional profile. |
| ArcGIS Pro | GeoJSON feature layout, ID-keyed geometry WKT table and CRS WKT sidecar. Projected coordinates in the GeoJSON-shaped payload require the declared local CRS on import. For RFC 7946 interoperability choose a separate explicit reprojection step. Mesh triangles are encoded as closed polygon patches. |
| CorelDRAW | SVG point/line/polygon rendering and metre ASCII DXF with 3D polyline vertices and `3DFACE`. The consumer cross-checks SVG XY against DXF and preserves Z in DXF. |
| WPS | Reserve audit JSON and CSV with a mandatory unit declaration row. Table payloads use strict UTF-8 or GB18030. Cells use JSON values, so strings beginning with formula characters remain quoted data. |

CSV files use fixed headers and a unit row. Empty drillhole datasets may omit
all four drillhole files. Otherwise the four files must be present.

| File | Columns |
| --- | --- |
| `collar.csv` | hole_id, x, y, z, length |
| `survey.csv` | hole_id, depth, azimuth, dip |
| `assay.csv` | hole_id, from, to, assays |
| `geology.csv` | hole_id, from, to, lithology |
| `blocks.csv` | id, x, y, z, dx, dy, dz, assays |

## 哈希及消费顺序 | Hash and consumption sequence

1. Export a validated document with `files, sidecar, sha = export_bundle(document, "mapgis", encoding="gb18030")`.
2. Deliver all payload bytes and the manifest. Establish the manifest digest and expected CRS via an authenticated channel.
3. Call `document, receipt = consume_bundle(files, sidecar, expected_sha256=sha, expected_crs=reference)`.
4. Check `receipt["facets_retained"] == 9` and archive the receipt together with the trusted manifest digest. Hashes cover canonical UTF-8 JSON with sorted keys, compact separators and finite numbers.

The receiver checks the manifest hash, CRS and member hashes before parsing.
It decodes the supported payload profile, recomputes nine facet hashes, and
seals the receipt over its canonical JSON fields before adding `sha256`.
CGCS2000 prefixed 3° and 6° zones must match their EPSG band. For instance,
EPSG:4528 and EPSG:4549 differ by 40,000,000 m in false easting.

消费方先核对清单哈希、CRS 及所有成员哈希，再解码图形和表格。3°、6° 带号、
XY 轴序及假东距均须和 EPSG 一致。无独立哈希、成员缺失、CP936/GB18030
非法字节、单位冲突或还原属性不一致时应中止。签名、密钥及身份认证由交付渠道提供。

The measured file-adapter round trips preserve all nine facets and report
0 m coordinate drift in the tested profiles. Native VisualMine geometry
extraction is tested on the frozen demo. Scope is the documented ASCII and
vector subset. Proprietary binary Surpac/MapGIS structures, polygon holes,
native CAD artwork styles and live writes in the four receiving applications
are outside the tested exchange profiles.

参考 [GEOVIA 对 STR/DTM 的说明](https://3dswym.3dexperience.3ds.com/post/geovia-user-community/sdm-a-format-for-the-future_a8NsLaURRgyFiv26JDkhbA) ·
[EPSG/OGC 注册库](https://epsg.org/) · [RFC 7946](https://www.rfc-editor.org/rfc/rfc7946)
