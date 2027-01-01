"""Guards for the public static site in <repo>/site (slice 1: alert summary cards)."""

import re
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[3] / "site"


def read(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["index.html", "app.js", "app.css", "config.js"])
def test_site_file_exists(name):
    assert (SITE / name).is_file()


def test_html_links_stylesheet_and_loads_both_scripts_deferred():
    html = read("index.html")
    # An optional ?v=N cache-bust suffix is allowed on local files.
    assert re.search(r'<link[^>]+rel="stylesheet"[^>]+href="app\.css(\?v=\d+)?"', html)
    scripts = re.findall(r"<script\b[^>]*>", html)
    assert len(scripts) == 2
    assert re.search(r'src="config\.js(\?v=\d+)?"', scripts[0]) and "defer" in scripts[0]
    assert re.search(r'src="app\.js(\?v=\d+)?"', scripts[1]) and "defer" in scripts[1]


def test_html_has_no_inline_script_style_or_handlers():
    html = read("index.html")
    assert not re.search(r"<script\b(?![^>]*\bsrc=)[^>]*>", html)
    assert "<style" not in html
    assert not re.search(r"\sstyle\s*=", html)
    assert not re.search(r"\son[a-z]+\s*=", html, re.IGNORECASE)


def _csp(html: str) -> str:
    match = re.search(r'<meta[^>]+http-equiv="Content-Security-Policy"[^>]+content="([^"]+)"', html)
    assert match, "CSP meta tag missing"
    return match.group(1)


def test_csp_is_strict():
    csp = _csp(read("index.html"))
    assert "default-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "base-uri 'none'" in csp
    assert "'unsafe-inline'" not in csp and "'unsafe-eval'" not in csp


def test_csp_connect_src_allows_only_the_configured_api_origin():
    csp = _csp(read("index.html"))
    connect = re.search(r"connect-src ([^;]+)", csp)
    assert connect, "connect-src missing"
    assert "*" not in connect.group(1)
    api_base = re.search(r'apiBase\s*:\s*"([^"]+)"', read("config.js"))
    assert api_base, "config.js must set apiBase"
    assert api_base.group(1).rstrip("/") in connect.group(1).split()


def test_site_uses_the_live_api_hostname_everywhere():
    origin = "https://sky.145252.xyz"
    assert f'apiBase: "{origin}"' in read("config.js")
    connect = re.search(r"connect-src ([^;]+)", _csp(read("index.html")))
    assert connect and connect.group(1).split() == [origin]


def test_config_js_is_cache_busted():
    # A cached config.js with the old hostname would be blocked by the new page's CSP.
    assert re.search(r'src="config\.js\?v=\d+"', read("index.html"))


def test_config_exposes_api_base_on_window():
    assert "window.SKY_CONFIG" in read("config.js")


@pytest.mark.parametrize(
    "banned",
    ["innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function", "document.write"],
)
def test_app_js_avoids_unsafe_apis(banned):
    assert banned not in read("app.js")


def test_app_js_renders_with_text_content_only():
    assert "textContent" in read("app.js")


def test_app_js_uses_configured_api_not_hardcoded_host():
    js = read("app.js")
    assert "SKY_CONFIG" in js
    assert "/api/sky" in js
    assert "localhost" not in js and "127.0.0.1" not in js


def test_app_js_reads_the_payload_fields_it_shows():
    js = read("app.js")
    for field in ["alerts", "summary", "available", "generated_at", "problems"]:
        assert field in js


def test_app_js_handles_fetch_failure_with_visible_status():
    assert "catch" in read("app.js")
    assert 'id="status"' in read("index.html")
