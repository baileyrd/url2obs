"""Run the real CLI against a local cookie-gated server."""

import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator

import pytest
import requests

import downloader

CLI = Path(__file__).resolve().parent.parent / "src" / "cli.py"
SECRET = "SECRET-VALUE-123"
COOKIE = f"sid=ok; token={SECRET}"
INDEX = """<title>Index</title>
<a href="/one">1</a> <a href="/two#part">2</a> <a href="http://offsite.invalid/x">off</a>
<a href="mailto:a@example.invalid">mail</a> <a href="/missing">gone</a>"""


def article(title: str) -> str:
    text = "This is a long enough paragraph, with commas, to be picked as content. " * 3
    return f"<title>{title}</title><article><p>{text}</p></article>"


PAGES = {"/free/": INDEX, "/one": article("One"), "/two": article("Two"), "/login": article("Login")}


class GatedHandler(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        if self.path != "/login" and "sid=ok" not in self.headers.get("Cookie", ""):
            self.send_response(302)
            self.send_header("Location", "/login")
            self.end_headers()
            return
        body = PAGES.get(self.path)
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((body or "missing").encode("utf-8"))


@pytest.fixture
def site() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), GatedHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def run_cli(*args: str, cookie: str | None = None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "NO_PROXY": "127.0.0.1", "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("URL2OBS_COOKIE", None)
    if cookie:
        env["URL2OBS_COOKIE"] = cookie
    return subprocess.run(
        [sys.executable, str(CLI), *args], env=env, capture_output=True, text=True, timeout=60)


def all_output(result: subprocess.CompletedProcess[str], folder: Path) -> str:
    files = [path.read_text(encoding="utf-8") for path in folder.glob("*")]
    return "".join([result.stdout, result.stderr, *files])


def assert_harvested(result: subprocess.CompletedProcess[str], folder: Path, site: str) -> None:
    assert result.returncode == 1, result.stderr
    assert f"FAIL {site}/missing" in result.stderr
    assert sorted(path.name for path in folder.glob("*.md")) == ["One.md", "Two.md"]
    links_txt = (folder / "links.txt").read_text(encoding="utf-8")
    assert links_txt.splitlines() == [f"{site}/one", f"{site}/two", f"{site}/missing"]
    assert SECRET not in all_output(result, folder)


def test_harvest_with_env_cookie(site: str, tmp_path: Path) -> None:
    result = run_cli("--harvest", f"{site}/free/", "--output_dir", str(tmp_path), "--delay", "0", cookie=COOKIE)
    assert_harvested(result, tmp_path, site)


def test_harvest_with_cookies_file(site: str, tmp_path: Path) -> None:
    cookies = tmp_path / "jar" / "cookies.txt"
    cookies.parent.mkdir()
    rows = [f"127.0.0.1\tFALSE\t/\tFALSE\t0\t{name}\t{value}" for name, value in (("sid", "ok"), ("token", SECRET))]
    cookies.write_text("\n".join(["# Netscape HTTP Cookie File", *rows, ""]), encoding="utf-8")
    output = tmp_path / "out"
    result = run_cli("--harvest", f"{site}/free/", "--output_dir", str(output), "--delay", "0",
                     "--cookies-file", str(cookies))
    assert_harvested(result, output, site)


def test_links_only_writes_no_pages(site: str, tmp_path: Path) -> None:
    result = run_cli("--harvest", f"{site}/free/", "--output_dir", str(tmp_path), "--links-only", cookie=COOKIE)
    assert result.returncode == 0, result.stderr
    assert [path.name for path in tmp_path.iterdir()] == ["links.txt"]


def test_harvest_without_cookie_stops(site: str, tmp_path: Path) -> None:
    result = run_cli("--harvest", f"{site}/free/", "--output_dir", str(tmp_path))
    assert result.returncode == 1
    assert "cookies missing or expired" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_unreadable_cookies_file_does_not_echo_content(tmp_path: Path) -> None:
    cookies = tmp_path / "cookies.txt"
    cookies.write_text(f"# Netscape HTTP Cookie File\nbroken {SECRET}\n", encoding="utf-8")
    result = run_cli("--url", "http://127.0.0.1:9/", "--cookies-file", str(cookies))
    assert result.returncode == 1
    assert "cookie error" in result.stderr
    assert SECRET not in result.stdout + result.stderr


def test_env_cookie_is_not_sent_to_other_hosts() -> None:
    session = downloader.make_session(COOKIE, None, cookie_urls=["https://example.invalid/free/"])

    def sent_to(url: str) -> str | None:
        return session.prepare_request(requests.Request("GET", url)).headers.get("Cookie")

    assert sent_to("https://example.invalid/page") == COOKIE
    assert sent_to("https://offsite.invalid/page") is None
    assert sent_to("https://evilexample.invalid/page") is None
    assert sent_to("http://example.invalid/page") is None
