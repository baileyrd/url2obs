from links import collect_links

BASE = "https://example.invalid/free/"


def page(*hrefs: str) -> str:
    return "".join(f'<a href="{href}">x</a>' for href in hrefs)


def test_dedupes_and_keeps_document_order() -> None:
    html = page("b", "a", "b", "https://example.invalid/free/a")
    assert collect_links(html, BASE) == [BASE + "b", BASE + "a"]


def test_strips_fragments_and_excludes_base_page() -> None:
    html = page("#top", "", BASE, "a#one", "a#two")
    assert collect_links(html, BASE) == [BASE + "a"]


def test_filters_off_site_links_by_default() -> None:
    html = page("https://other.invalid/x", "/local")
    assert collect_links(html, BASE) == ["https://example.invalid/local"]
    assert collect_links(html, BASE, same_host=False) == [
        "https://other.invalid/x",
        "https://example.invalid/local",
    ]


def test_skips_non_http_schemes_and_malformed_urls() -> None:
    html = page("mailto:a@b.c", "tel:123", "javascript:void(0)", "ftp://example.invalid/f", "http://[bad")
    assert collect_links(html, BASE, same_host=False) == []


def test_honors_base_tag() -> None:
    html = '<base href="/docs/">' + page("a")
    assert collect_links(html, BASE) == ["https://example.invalid/docs/a"]
