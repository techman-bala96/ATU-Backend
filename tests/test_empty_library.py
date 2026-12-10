"""Generated templates are removed. Only the five real Drive sheets remain.

They belong to one category: Wedding, Traditional + Candid, Landscape, 15x28.
"""
from fastapi.testclient import TestClient

from app.main import app
from app.template_library.spread_library import (
    catalog_summary,
    cell_count,
    drive_template_ids,
    get_spread,
    library_total,
    query_spreads,
    spread_template_id,
)

CELL = {
    "event_type": "Wedding",
    "style_family": "traditional_candid",
    "orientation": "Landscape",
    "sheet_size": "15x28",
}


def test_generated_library_is_empty_and_five_drive_sheets_remain():
    assert cell_count() == 0
    assert library_total() == 0
    assert query_spreads(event_type="wedding") == []
    assert get_spread(spread_template_id("wedding", "traditional", "landscape", "15x28", 1)) is None
    assert len(drive_template_ids()) == 5


def test_catalog_summary_counts():
    summary = catalog_summary()
    assert summary["library_templates"] == 0
    assert summary["drive_templates"] == 5
    assert summary["matrix"] == {}


def test_five_templates_in_the_wedding_cell_and_none_elsewhere():
    with TestClient(app) as client:
        listed = client.get("/api/v1/templates/", params=CELL)
        assert listed.status_code == 200
        body = listed.json()
        assert len(body) == 5
        assert {i["event_type"] for i in body} == {"wedding"}
        assert {i["style_family"] for i in body} == {"traditional_candid"}
        assert {i["orientation"] for i in body} == {"landscape"}
        assert {i["sheet_size"] for i in body} == {"15x28"}
        assert {i["resolution_dpi"] for i in body} == {300}
        assert {i["bit_depth"] for i in body} == {16}
        detail = client.get(f"/api/v1/templates/{body[0]['id']}")
        assert detail.status_code == 200 and detail.json()["slots"]

        others = [
            {**CELL, "event_type": "Birthday"},
            {**CELL, "event_type": "Reception"},
            {**CELL, "style_family": "traditional"},
            {**CELL, "style_family": "candid"},
            {**CELL, "orientation": "Portrait"},
            {**CELL, "sheet_size": "12x36"},
            {**CELL, "sheet_size": "12x30"},
            {**CELL, "sheet_size": "12x24"},
        ]
        for params in others:
            assert client.get("/api/v1/templates/", params=params).json() == [], params
        missing = spread_template_id("wedding", "traditional", "landscape", "15x28", 1)
        assert client.get(f"/api/v1/templates/{missing}").status_code == 404


def test_every_visible_photo_area_is_a_slot_with_its_mask_and_design():
    expected = {"1 (1).psd": 2, "1 (5).psd": 7, "1 (6).psd": 9, "1 (9).psd": 15, "1 (10).psd": 5}
    with TestClient(app) as client:
        body = client.get("/api/v1/templates/", params=CELL).json()
        seen = {}
        for item in body:
            assert item["design_url"].endswith(f"/templates/{item['id']}/design")
            assert item["slots"], item["id"]
            design = client.get(f"/api/v1/templates/{item['id']}/design")
            assert design.status_code == 200 and design.headers["content-type"] == "image/png"
            detail = client.get(f"/api/v1/templates/{item['id']}").json()
            for slot in detail["slots"]:
                mask = slot["mask"]
                assert mask["kind"] in {"rect", "polygon"} and len(mask["points"]) >= 4
                assert all(0 <= u <= 1 and 0 <= v <= 1 for u, v in mask["points"])
                box = slot["bbox_norm"]
                assert box["x"] >= 0 and box["y"] >= 0
                assert box["x"] + box["w"] <= 1.001 and box["y"] + box["h"] <= 1.001
            sample = drive_template_ids()[item["id"]]
            seen[sample["source_psd"]] = len(detail["slots"])
        assert seen == expected
        assert client.get("/api/v1/templates/not-a-template/design").status_code == 404


def test_cards_carry_a_proper_title_in_sheet_order():
    with TestClient(app) as client:
        body = client.get("/api/v1/templates/", params=CELL).json()
        assert [i["title"] for i in body] == [f"Wedding 15×28 · Sheet {n}" for n in range(1, 6)]


def test_filled_preview_is_the_sheet_with_sample_photos():
    with TestClient(app) as client:
        body = client.get("/api/v1/templates/", params=CELL).json()
        for item in body:
            res = client.get(f"/api/v1/templates/{item['id']}/filled-preview")
            assert res.status_code == 200
            assert res.headers["content-type"] == "image/jpeg"
            assert res.content[:2] == b"\xff\xd8"
