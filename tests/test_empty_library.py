"""The bundled template library is removed: every template list is empty."""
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


def test_library_has_no_cells_or_templates():
    assert cell_count() == 0
    assert library_total() == 0
    assert query_spreads(event_type="wedding") == []
    assert drive_template_ids() == {}
    assert get_spread(spread_template_id("wedding", "traditional", "landscape", "15x28", 1)) is None


def test_catalog_summary_is_empty():
    summary = catalog_summary()
    assert summary["library_templates"] == 0
    assert summary["drive_templates"] == 0
    assert summary["matrix"] == {}
    assert summary["drive"] == []


def test_api_lists_zero_templates():
    with TestClient(app) as client:
        catalog = client.get("/api/v1/templates/catalog")
        assert catalog.status_code == 200
        assert catalog.json()["library_templates"] == 0
        for params in (
            {"event_type": "wedding"},
            {"event_type": "wedding", "orientation": "Landscape", "sheet_size": "15x28", "style_family": "traditional_candid"},
            {},
        ):
            listed = client.get("/api/v1/templates/", params=params)
            assert listed.status_code == 200
            assert listed.json() == []
        missing = spread_template_id("wedding", "traditional", "landscape", "15x28", 1)
        assert client.get(f"/api/v1/templates/{missing}").status_code == 404
