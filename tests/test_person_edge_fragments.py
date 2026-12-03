"""Person-mask edge gate: a person is whole in the window or out of it, never a visible sliver."""
from __future__ import annotations

import numpy as np
import pytest

from app.template_library import album_engine as A
from app.template_library.head_region import Head

W, H = 1000, 1000  # photo in source pixels; the fake mask is 100 x 100


def _row():
    return {"file": "synthetic.jpg", "kind": "people", "width": W, "height": H}


def _mask(boxes):
    m = np.zeros((100, 100), dtype=bool)
    for x0, y0, x1, y1 in boxes:
        m[y0:y1, x0:x1] = True
    return m


@pytest.fixture
def fake(monkeypatch):
    def install(boxes):
        monkeypatch.setattr(A, "person_mask", lambda _file: _mask(boxes))
    return install


def head_at(cx, chin, fh=60):
    return Head(cx - fh * 0.375, chin - fh, fh * 0.75, fh, chin - fh * 1.3, True, True)


def test_whole_person_in_window_is_fine(fake):
    fake([(30, 20, 50, 90)])
    assert not A.edge_cuts_person(_row(), (100, 100, 700, 800), [head_at(400, 300)])


def test_side_sliver_over_a_few_percent_is_cut(fake):
    # a person whose body pokes 4 columns into the window's right edge
    fake([(30, 20, 50, 90), (76, 40, 90, 90)])
    assert A.edge_cuts_person(_row(), (100, 100, 700, 800), [head_at(400, 300)])


def test_person_wholly_outside_is_fine(fake):
    fake([(30, 20, 50, 90), (80, 40, 95, 90)])
    assert not A.edge_cuts_person(_row(), (100, 100, 600, 800), [head_at(400, 300)])


def test_tiny_fragment_is_ignored(fake):
    fake([(30, 20, 50, 90), (69, 40, 70, 42)])
    assert not A.edge_cuts_person(_row(), (100, 100, 700, 800), [head_at(400, 300)])


def test_elbow_touching_edge_is_cut(fake):
    # body whole, arm reaching out through the window's left edge
    fake([(30, 20, 50, 90), (8, 55, 30, 60)])
    assert A.edge_cuts_person(_row(), (150, 100, 700, 800), [head_at(400, 300)])


def test_faceless_person_cut_at_bottom_is_cut(fake):
    # a bowed elder whose face is not found, cut at the bottom edge beside a framed couple
    fake([(30, 20, 50, 70), (52, 60, 75, 100)])
    heads = [head_at(400, 300)]
    assert A.edge_cuts_person(_row(), (100, 100, 700, 700), heads)


def test_bottom_cut_between_waist_and_thigh_is_fine(fake):
    fake([(30, 20, 50, 100)])
    head = head_at(400, 300)  # fh 60: waist..mid-thigh is 138..294 px below the chin
    assert not A.edge_cuts_person(_row(), (100, 100, 700, 300 + 200 - 100), [head])


@pytest.mark.parametrize("below_chin", [60, 400, 480])
def test_bottom_cut_at_shoulders_knees_or_shins_is_cut(fake, below_chin):
    fake([(30, 20, 50, 100)])
    head = head_at(400, 300)
    assert A.edge_cuts_person(_row(), (100, 100, 700, 300 + below_chin - 100), [head])


def test_window_edge_on_the_photo_edge_is_not_a_window_cut(fake):
    fake([(0, 60, 20, 90)])
    assert not A.edge_cuts_person(_row(), (0, 100, 700, 800), [head_at(100, 300)])


def test_registry_masks_pass_for_every_placed_wedding_window():
    rows = {r["file"]: r for r in A.registry()}
    for look in ("traditional", "candid", "traditional_candid"):
        cell = A.fill_cell("wedding", look, "landscape", "15x28")
        for page in cell.pages:
            for placed in page.placed:
                if placed is None:
                    continue
                row = rows[placed.file]
                heads = [Head.from_list(h) for h in row["heads"]]
                assert not A.edge_cuts_person(row, placed.crop, heads), (look, page.spread.index, placed.file)


@pytest.mark.parametrize("file,crop", [
    ("v2-wedding-wt-kanya-3-1.jpg", (28, 71, 822, 641)),     # sliver of a person in white at the right edge
    ("v2-wedding-wt-thaali-1.jpg", (0, 30, 503, 392)),       # elder cut at the shoulders at the bottom edge
])
def test_reported_cuts_are_caught(file, crop):
    row = {r["file"]: r for r in A.registry()}[file]
    heads = [Head.from_list(h) for h in row["heads"]]
    assert A.edge_cuts_person(row, crop, heads)
