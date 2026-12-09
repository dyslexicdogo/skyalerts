"""Guards that keep the admin page compatible with its strict CSP (default-src 'self')."""

from html.parser import HTMLParser

from skyalerts.api.admin_page import load_admin_html, load_admin_script


class _Scan(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _tags() -> list[tuple[str, dict]]:
    scan = _Scan()
    scan.feed(load_admin_html())
    return scan.tags


def test_only_script_is_the_external_admin_script():
    scripts = [attrs.get("src") for tag, attrs in _tags() if tag == "script"]
    assert scripts == ["/admin/app.js"]


def test_no_inline_style_element_or_attribute():
    assert not any(tag == "style" or "style" in attrs for tag, attrs in _tags())


def test_no_inline_event_handlers():
    assert not any(name.startswith("on") for _, attrs in _tags() for name in attrs)


def test_local_resources_only_come_from_admin_paths():
    urls = [
        attrs.get("src") or attrs.get("href")
        for tag, attrs in _tags()
        if tag in {"script", "link", "img"}
    ]
    assert all(url.startswith("/admin/") for url in urls)


def test_script_avoids_unsafe_apis():
    script = load_admin_script()
    for banned in ("eval(", "new Function", "innerHTML", "document.write"):
        assert banned not in script


def test_page_links_the_admin_stylesheet():
    sheets = [
        attrs.get("href")
        for tag, attrs in _tags()
        if tag == "link" and attrs.get("rel") == "stylesheet"
    ]
    assert sheets == ["/admin/app.css"]
