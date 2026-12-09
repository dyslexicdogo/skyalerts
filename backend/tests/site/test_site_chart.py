"""Guards for slice 2 of the public site: inline SVG score charts with night shading."""

from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[3] / "site"


def read(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def test_app_js_builds_svg_with_the_svg_namespace():
    js = read("app.js")
    assert "createElementNS" in js
    assert "http://www.w3.org/2000/svg" in js


@pytest.mark.parametrize("field", ["hours", "scores", "is_night", "minimum_score", "start"])
def test_app_js_reads_the_chart_fields(field):
    assert field in read("app.js")


def test_app_js_does_not_set_inline_styles():
    js = read("app.js")
    assert ".style." not in js
    assert 'setAttribute("style"' not in js


def test_app_js_labels_the_chart_for_screen_readers():
    js = read("app.js")
    assert "role" in js and "aria-label" in js


def test_app_js_breaks_the_line_at_missing_scores():
    assert "=== null" in read("app.js")


@pytest.mark.parametrize("name", ["night", "score-line", "threshold"])
def test_app_js_uses_chart_class(name):
    assert name in read("app.js")


@pytest.mark.parametrize("name", ["night", "score-line", "threshold"])
def test_css_styles_chart_class(name):
    assert "." + name in read("app.css")
