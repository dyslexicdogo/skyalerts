"""Guards for the night-only NOAA aurora map on the public site."""

import re
from pathlib import Path
from urllib.parse import urlparse

SITE = Path(__file__).resolve().parents[3] / "site"
NOAA_ORIGIN = "https://services.swpc.noaa.gov"


def read(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def _directive(name: str) -> list[str]:
    html = read("index.html")
    match = re.search(
        r'<meta[^>]+http-equiv="Content-Security-Policy"[^>]+content="([^"]+)"', html
    )
    assert match, "CSP meta tag missing"
    for part in match.group(1).split(";"):
        tokens = part.split()
        if tokens and tokens[0] == name:
            return tokens[1:]
    return []


def _aurora_image() -> str:
    match = re.search(r'auroraImage\s*:\s*"([^"]+)"', read("config.js"))
    assert match, "config.js must define auroraImage"
    return match.group(1)


def test_csp_img_src_allows_only_self_and_noaa():
    assert _directive("img-src") == ["'self'", NOAA_ORIGIN]


def test_csp_img_src_has_no_wildcard_or_data_scheme():
    tokens = _directive("img-src")
    assert "*" not in tokens
    assert "data:" not in tokens


def test_aurora_image_is_https_on_the_csp_origin():
    parsed = urlparse(_aurora_image())
    assert parsed.scheme == "https"
    assert f"{parsed.scheme}://{parsed.netloc}" in _directive("img-src")


def test_html_has_aurora_map_container():
    assert re.search(r'id="aurora-map"', read("index.html"))


def test_app_js_uses_config_and_night_flag():
    js = read("app.js")
    assert "auroraImage" in js
    assert "aurora-map" in js
    assert "is_night" in js


def test_app_js_has_daytime_message():
    assert "It's daytime, the aurora map is hidden." in read("app.js")


def test_app_js_handles_image_load_failure_with_fallback_link():
    js = read("app.js")
    assert '"error"' in js or "onerror" in js
    assert "createElement" in js and '"a"' in js


def test_app_js_sets_no_inline_style():
    js = read("app.js")
    assert ".style" not in js
    assert not re.search(r"setAttribute\(\s*[\"']style[\"']", js)