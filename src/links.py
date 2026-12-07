"""links.py: pull the followable links out of an index page. No I/O."""

from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup


def _absolute(href: str, base: str) -> str | None:
    """Resolve href to an http(s) URL without fragment, or None."""
    try:
        url = urldefrag(urljoin(base, href.strip())).url
        parts = urlsplit(url)
    except ValueError:  # e.g. an unclosed IPv6 bracket
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    return url


def collect_links(html: str, base: str, same_host: bool = True) -> list[str]:
    """Return unique http(s) links in document order, excluding the base page."""
    soup = BeautifulSoup(html, "html.parser")
    base_tag = soup.find("base", href=True)
    resolve_against = urljoin(base, base_tag["href"]) if base_tag else base
    host = urlsplit(base).hostname

    found = (_absolute(a["href"], resolve_against) for a in soup.find_all("a", href=True))
    unique = dict.fromkeys(url for url in found if url)
    unique.pop(urldefrag(base).url, None)
    return [url for url in unique if not same_host or urlsplit(url).hostname == host]
