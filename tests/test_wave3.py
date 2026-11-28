from copy import deepcopy
from dataclasses import replace
import json
from threading import Event, Thread

import pytest
from PIL import Image, ImageDraw

from dmine_agent.digital_twin import EntitySnapshot, SessionSnapshot, UiState, semantic_diff
from dmine_agent.headless.crs_guard import SpatialReference
from dmine_agent.interchange import consume_bundle, export_bundle, facets_for
from dmine_agent.observability import CircuitBreaker, CircuitOpen, CircuitState, SPAN_NAMES
from dmine_agent.qa.data_plane import BOUNDARIES, SOURCES, check_data_boundary
from dmine_agent.qa.metamorphic_suite import FACES, box
from dmine_agent.qa.visual_diff import compare_visuals, export_viewport
from dmine_agent.sdk import DEFAULT_DIRECTORY, MineClient, Workspace


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("boundary", BOUNDARIES)
def test_data_observations_cannot_bind_control_ports(source, boundary):
    assert check_data_boundary(Workspace.demo(), source, boundary)["rejected_at"] == "compile"


def test_incremental_assets_cache_saga_and_trace(tmp_path):
    for name in ("a.3ds", "b.3ds"):
        (tmp_path / name).write_bytes(next(DEFAULT_DIRECTORY.glob("08*.3ds")).read_bytes())
    workspace = Workspace(tmp_path)
    first = workspace.register("a.3ds", "native")
    second = workspace.register("b.3ds", "native")
    client = MineClient(workspace)

    def plan(root_asset):
        return (client.plan("CachePlan")
                .add("root", "native.header@1", inputs={"file_ref": root_asset})
                .add("branch", "native.header@1", inputs={"file_ref": first}, depends_on=["root"])
                .add("independent", "native.header@1", inputs={"file_ref": second}))

    initial = client.run(plan(first))
    initial["outputs"]["root"]["header"].clear()
    assert client.run(plan(first))["cache_hits"] == ["root", "branch", "independent"]
    changed = client.run(plan(second))
    assert "branch" not in changed["cache_hits"]
    assert changed["outputs"]["root"]["header"]
    assert changed["cache_keys"]["branch"] != initial["cache_keys"]["branch"]
    assert changed["cache_keys"]["independent"] == initial["cache_keys"]["independent"]
    bad = plan(first).add("blocked", "drillhole.mdb_audit@1")
    assert "outputs" not in client.run(bad)
    header = "00-" + "1" * 32 + "-" + "2" * 16 + "-01"
    client.run(client.plan("TracePlan").add("one", "native.header@1", inputs={"file_ref": first}), traceparent=header)
    spans = workspace.traces.export()["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans = [span for span in spans if span["traceId"] == "1" * 32]
    assert [span["name"] for span in spans] == list(SPAN_NAMES)
    assert spans[0]["parentSpanId"] == "2" * 16
    assert all(span["parentSpanId"] == spans[0]["spanId"] for span in spans[1:])


def test_failed_plan_does_not_publish_pure_cache(tmp_path):
    points = box().tolist()
    good, bad = tmp_path / "mesh.json", tmp_path / "incomplete.json"
    good.write_text(json.dumps({"vertices": points, "faces": FACES.tolist()}), encoding="utf-8")
    bad.write_text(json.dumps({"vertices": points, "faces": FACES.tolist()[:-1]}), encoding="utf-8")
    workspace = Workspace(tmp_path)
    first = workspace.register(good.name, "mesh")
    incomplete = workspace.register(bad.name, "mesh")
    client = MineClient(workspace)
    plan = client.plan("Verify").add("mesh", "solid.firewall_check@1", inputs={"solid_ref": first})
    plan.add("incomplete", "solid.firewall_check@1", inputs={"solid_ref": incomplete}, depends_on=["mesh"])
    failure = client.run(plan)
    assert failure["blocked_node"] == "incomplete"
    assert failure["saga"] == {"state": "ROLLED_BACK", "cache_entries_discarded": 1, "compensations": []}
    plan.nodes.pop()
    assert client.run(plan)["cache_hits"] == []
    (tmp_path / "independent.json").write_bytes(b"{}")
    workspace.register("independent.json", "mesh")
    new_generation = client.plan("VerifyAgain").add("mesh", "solid.firewall_check@1", inputs={"solid_ref": first})
    assert client.run(new_generation)["cache_hits"] == ["mesh"]


def test_circuit_timeout_concurrent_half_open_and_recovery():
    clock = [0]
    breaker = CircuitBreaker(2, 5, clock=lambda: clock[0])
    retired = []
    entered, release = Event(), Event()

    def timeout():
        raise TimeoutError("transport deadline")

    for _ in range(2):
        with pytest.raises(TimeoutError):
            breaker.call(timeout, invalidate=lambda: retired.append("connection closed"))
    assert breaker.state == CircuitState.OPEN and len(retired) == 2
    with pytest.raises(CircuitOpen):
        breaker.call(lambda: None)
    clock[0] = 5
    with pytest.raises(TimeoutError):
        breaker.call(timeout)
    assert breaker.state == CircuitState.OPEN
    clock[0] = 10

    def probe():
        entered.set()
        assert release.wait(3)

    thread = Thread(target=breaker.call, args=(probe,))
    thread.start()
    try:
        assert entered.wait(3)
        assert breaker.state == CircuitState.HALF_OPEN
        with pytest.raises(CircuitOpen):
            breaker.call(lambda: None)
    finally:
        release.set()
        thread.join(5)
    assert breaker.state == CircuitState.CLOSED


def test_snapshot_ignores_view_and_detects_physical_deltas():
    ui = UiState(1, "one", 1, 1, 1, "orebody")
    ore = EntitySnapshot("ore", "solid", 42, .15, "fraction", (1, 2, 3, 4, 5, 6))
    before = SessionSnapshot(0, ui, [ore])
    zoom = replace(before, ui=replace(ui, ui_tree_revision=2, native_revision=2, tree_digest="view"))
    assert semantic_diff(before, zoom)["equal"]
    after = SessionSnapshot(1, replace(ui, session_id="two", modal_title="Open"),
                            [replace(ore, volume_m3=36, grade=.16, bbox_m=(1, 2, 3, 3, 5, 6)),
                             EntitySnapshot("deposit", "block")])
    delta = semantic_diff(before, after)
    assert delta["session_changed"] and not delta["equal"]
    assert delta["ui"]["modal_title"]["after"] == "Open"
    assert set(delta["changed"][0]["fields"]) == {"volume_m3", "grade", "bbox_m"}
    assert delta["added"][0]["identity"] == "deposit"


def test_300dpi_heatmap_and_black_frame_rejection(tmp_path):
    files = [tmp_path / name for name in ("a.png", "b.png", "diff.png", "preview.png")]
    for x, file in enumerate(files[:2], 12):
        image = Image.new("RGB", (48, 32))
        ImageDraw.Draw(image).rectangle((x, 7, x + 9, 15), fill="white")
        image.save(file, dpi=(300, 300))
    report = compare_visuals(*files[:3])
    assert report["changed_pixels"] == 18
    assert report["difference_bbox_px"] == [12, 7, 23, 16]
    assert report["mse"] > 0 and report["ssim"] < 1 and report["foreground_bbox_changed"]
    with Image.open(files[2]) as heatmap:
        assert heatmap.getbbox() == (12, 7, 23, 16) and abs(heatmap.info["dpi"][0] - 300) < .5
    assert export_viewport(files[0], files[3])["width"] == 48
    Image.new("RGB", (48, 32)).save(files[1], dpi=(300, 300))
    with pytest.raises(ValueError, match="black"):
        compare_visuals(*files[:3])


@pytest.fixture
def exchange():
    reference = SpatialReference(4528)
    origin, north = 40500200.12345678, 3100212.123456
    points = [[origin, north, 3], [origin + 3, north, 4], [origin, north + 6, 5]]
    geometry = {"semantic": "矿体", "geology": {"lithology": "矽卡岩"}, "assays": {"Cu": 1.2, "SG": 2.75}}
    features = [
        geometry | {"id": "point", "kind": "point", "coordinates": points[:1], "faces": []},
        geometry | {"id": "line", "kind": "line", "coordinates": points, "faces": []},
        geometry | {"id": "polygon", "kind": "polygon", "coordinates": points + points[:1], "faces": []},
        geometry | {"id": "mesh", "kind": "mesh", "coordinates": points, "faces": [[0, 1, 2]]}]
    assays = {"Cu": {"unit": "percent", "role": "grade", "source": "assay lab"},
              "SG": {"unit": "t/m3", "role": "bulk_density", "source": "dry bulk density"}}
    drill = {"collar": [{"hole_id": "ZK一", "x": origin, "y": north, "z": 3, "length": 10}],
             "survey": [{"hole_id": "ZK一", "depth": 0, "azimuth": 0, "dip": -90}],
             "assay": [{"hole_id": "ZK一", "from": 0, "to": 10, "assays": {"Cu": 1}}],
             "geology": [{"hole_id": "ZK一", "from": 0, "to": 10, "lithology": "矽卡岩"}]}
    return reference, {"schema": "geo-icd/v2", "facets": facets_for(reference, source_sha256="a"*64, assay_units=assays),
                       "features": features, "drillholes": drill, "blocks": [
                           {"id": "块1", "x": origin, "y": north, "z": 3, "dx": 2, "dy": 2, "dz": 2, "assays": {"SG": 2.7}}]}


@pytest.mark.parametrize("target", ("dmine", "surpac", "mapgis", "arcgis", "coreldraw", "wps"))
@pytest.mark.parametrize("encoding", ("utf-8", "gb18030"))
def test_geo_icd_nine_facet_roundtrip(exchange, target, encoding):
    reference, document = exchange
    files, sidecar, fingerprint = export_bundle(document, target, encoding=encoding)
    restored, receipt = consume_bundle(files, sidecar, expected_sha256=fingerprint, expected_crs=reference)
    assert restored == document
    assert receipt["facets_retained"] == 9
    with pytest.raises(ValueError, match="SHA-256"):
        consume_bundle(files, sidecar, expected_sha256=None, expected_crs=reference)
    with pytest.raises(ValueError, match="false-easting"):
        consume_bundle(files, sidecar, expected_sha256=fingerprint, expected_crs=SpatialReference(4549))
    with pytest.raises(ValueError, match="SHA-256"):
        consume_bundle(dict(files) | {"blocks.csv": b"other content"}, sidecar,
                       expected_sha256=fingerprint, expected_crs=reference)
    wrong = deepcopy(document)
    wrong["facets"]["assay_units"]["Cu"]["unit"] = "metre"
    with pytest.raises(ValueError, match="unit"):
        export_bundle(wrong, target)
