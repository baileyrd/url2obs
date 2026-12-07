import asyncio
import http.cookiejar
import os
import warnings
from typing import Iterable, List
from urllib.parse import urlsplit

import requests

TIMEOUT_SECONDS = 30



async def fetch_and_webpages(urls: List[str]) -> List:
    '''
    Returns: 
    [Document(
        metadata={'source': 'https://www.sample.com/','title': "Sample HTML Page",'description': 'Sample HTML Page for testing.', 'language': 'en-US'},
        page_content= 'HTML PAGE CONTENT'
        )
    ]
    Can access with test[0].page_content
    '''
    from langchain_community.document_loaders import AsyncHtmlLoader

    # 1. Load the HTML content using AsyncHtmlLoader
    loader = AsyncHtmlLoader(urls)
    docs = await loader.aload()
    return docs

default_header_template = {
    "User-Agent": os.environ.get("USER_AGENT") or "DefaultLangchainUserAgent", # 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*"
    ";q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Referer": "https://www.google.com/",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

def _add_header_cookies(session: requests.Session, cookie_header: str, cookie_urls: Iterable[str]) -> None:
    """Add "a=b; c=d" cookies, scoped to the hosts of cookie_urls only."""
    pairs = [part.strip().partition("=") for part in cookie_header.split(";")]
    for url in cookie_urls:
        parts = urlsplit(url)
        host = parts.hostname
        if not host:
            continue
        # http.cookiejar matches a dotless host such as "localhost" as "localhost.local"
        domain = host if "." in host else f"{host}.local"
        for name, separator, value in pairs:
            if name and separator:
                session.cookies.set(name.strip(), value.strip(), domain=domain, secure=parts.scheme == "https")

def _add_file_cookies(session: requests.Session, cookies_file: str) -> None:
    """Add cookies from a Netscape cookies.txt file."""
    jar = http.cookiejar.MozillaCookieJar(cookies_file)
    try:
        # The parser's errors and warnings quote file lines, which hold cookie values
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            jar.load(ignore_discard=True, ignore_expires=True)
    except OSError:
        raise ValueError(f"cannot read cookies file {cookies_file} (Netscape cookies.txt expected)") from None
    for cookie in jar:
        if cookie.expires == 0:  # browser exports write 0 for session cookies
            cookie.expires = None
        session.cookies.set_cookie(cookie)

def _check_cookies(session: requests.Session) -> None:
    """Reject characters that would make http.client quote the cookie in an error."""
    for cookie in session.cookies:
        text = f"{cookie.name}{cookie.value or ''}"
        if not (text.isascii() and text.isprintable()):
            raise ValueError("a cookie contains non-ASCII or control characters")

def make_session(cookie_header: str | None, cookies_file: str | None, *,
                 cookie_urls: Iterable[str] = ()) -> requests.Session:
    """Build a session. cookie_header is only sent to the hosts of cookie_urls."""
    session = requests.Session()
    if cookie_header:
        _add_header_cookies(session, cookie_header, cookie_urls)
    if cookies_file:
        _add_file_cookies(session, cookies_file)
    _check_cookies(session)
    return session

session = make_session(None, None)

def fetch(url: str) -> requests.Response:
    """GET a page with the shared session; raise on HTTP errors."""
    response = session.get(url, headers=default_header_template, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response

def standard_dl(url):
    response = fetch(url)
    content_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
    if content_type and not content_type.startswith("text/") and content_type != "application/xhtml+xml":
        raise ValueError(f"not an HTML page ({content_type})")
    return response.text

def download_page(url: str):
    # result = asyncio.run(fetch_and_webpages([url]))
    # print(dir(result))
    # return result[0].page_content
    return standard_dl(url)