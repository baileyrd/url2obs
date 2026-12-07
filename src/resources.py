"""resources.py: split a page of many resources into one note each. No I/O."""

import json
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import quote, unquote, urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter

import io_utils

DEFAULT_SELECTOR = "article.tk-resource"
FILE_SUFFIXES = {".pdf", ".md"}
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class Video:
    url: str
    filename: str


@dataclass(frozen=True)
class Resource:
    anchor: str
    title: str
    name: str  # note file name without ".md"
    element: Tag
    videos: tuple[Video, ...]


def raw_url(url: str) -> str:
    """Turn a GitHub "blob" page URL into the URL of the file itself."""
    parts = urlsplit(url)
    segments = parts.path.split("/")
    if parts.hostname == "github.com" and len(segments) > 4 and segments[3] == "blob":
        path = "/".join(segments[1:3] + segments[4:])
        return f"https://raw.githubusercontent.com/{path}"
    return url


def file_name(url: str) -> str:
    """Local name for a linked file; GitHub names carry owner and repo."""
    parts = urlsplit(url)
    path = PurePosixPath(unquote(parts.path))
    stem = path.stem
    if parts.hostname in ("github.com", "raw.githubusercontent.com"):
        segments = [s for s in path.parts[1:-1] if s not in ("blob", "main", "master")]
        stem = " ".join([*segments, stem])
    return (io_utils.sanitize_filename(stem) or "file") + path.suffix.lower()


def find_files(soup: BeautifulSoup, base: str) -> dict[str, str]:
    """Map each linked PDF or Markdown URL to a unique local file name."""
    files: dict[str, str] = {}
    taken: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        url = urldefrag(urljoin(base, anchor["href"])).url
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https"):
            continue
        if PurePosixPath(parts.path).suffix.lower() not in FILE_SUFFIXES or url in files:
            continue
        name = file_name(url)
        path = PurePosixPath(name)
        number = 2
        while name.lower() in taken:
            name = f"{path.stem} {number}{path.suffix}"
            number += 1
        taken.add(name.lower())
        files[url] = name
    return files


def _video(url: str, video_id: str, title: str) -> Video:
    # "#", "^", "[" and "]" break Obsidian links; "%" is yt-dlp template syntax
    stem = re.sub(r"[#^\[\]%]", "", io_utils.sanitize_filename(title))
    stem = " ".join(stem.split())[:80].strip(" .")
    return Video(url, f"{stem} {video_id}.mp4".strip())


def _videos(element: Tag) -> tuple[Video, ...]:
    """The videos embedded in a resource (not ones merely linked in its text)."""
    found = []
    for lite in element.select("[data-yt-id]"):
        video_id = lite["data-yt-id"]
        if VIDEO_ID.fullmatch(video_id):
            url = f"https://www.youtube.com/watch?v={video_id}"
            found.append(_video(url, video_id, lite.get("data-yt-title", "")))
    for frame in element.find_all("iframe", src=True):
        match = re.fullmatch(r"https://www\.loom\.com/embed/([A-Za-z0-9]+).*", frame["src"])
        if match:
            url = f"https://www.loom.com/share/{match[1]}"
            found.append(_video(url, match[1], frame.get("title", "")))
    return tuple(dict.fromkeys(found))


def split(soup: BeautifulSoup, selector: str = DEFAULT_SELECTOR) -> list[Resource]:
    """Return one Resource per element matching selector."""
    resources = []
    taken: set[str] = set()
    for number, element in enumerate(soup.select(selector), 1):
        heading = element.select_one(".tk-resource-title") or element.find(["h1", "h2", "h3"])
        title = " ".join(heading.get_text(" ").split()) if heading else f"Resource {number}"
        anchor = element.get("data-resource-body") or element.get("id") or str(number)
        stem = re.sub(r"[#^\[\]]", "", io_utils.sanitize_filename(title)).strip(" .")
        name = stem or f"Resource {number}"
        if name.lower() in taken:
            name = f"{name} ({io_utils.sanitize_filename(anchor)})"
        taken.add(name.lower())
        resources.append(Resource(anchor, title, name, element, _videos(element)))
    return resources


class _Converter(MarkdownConverter):
    def convert_pre(self, el, text, parent_tags):
        """Use a fence longer than any backtick fence inside the code."""
        block = super().convert_pre(el, text, parent_tags)
        inner = re.findall(r"^[ \t]*(`{3,})", el.get_text(), flags=re.M)
        if not inner:
            return block
        fence = "`" * (len(max(inner, key=len)) + 1)
        opening = block.index("```")
        closing = block.rindex("```")
        return block[:opening] + fence + block[opening + 3:closing] + fence + block[closing + 3:]


def _tidy(markdown: str) -> str:
    """Collapse blank lines outside code blocks; leave code untouched."""
    blank_runs = r"\n(?:[ \t]*\n){2,}"
    tidied, end = [], 0
    for block in re.finditer(r"^[ \t]*(`{3,}).*?^[ \t]*\1[ \t]*$", markdown, flags=re.S | re.M):
        tidied += [re.sub(blank_runs, "\n\n", markdown[end:block.start()]), block[0]]
        end = block.end()
    tidied.append(re.sub(blank_runs, "\n\n", markdown[end:]))
    return "".join(tidied).strip() + "\n"


def _rewrite_links(element: Tag, base: str, names: dict[str, str], files: dict[str, str]) -> None:
    page = urldefrag(base).url.replace("://www.", "://")
    for anchor in element.find_all("a", href=True):
        url = urljoin(base, anchor["href"])
        target, fragment = urldefrag(url)
        if target in files:
            anchor["href"] = f"files/{quote(files[target])}"
        elif target.replace("://www.", "://") == page and fragment in names:
            anchor["href"] = quote(f"{names[fragment]}.md")
        else:
            anchor["href"] = url
    for image in element.find_all("img", src=True):
        image["src"] = urljoin(base, image["src"])


def render(resource: Resource, base: str, names: dict[str, str], files: dict[str, str],
           *, clipped: str, with_videos: bool) -> str:
    """Markdown for one resource. names maps anchors to note names."""
    element = BeautifulSoup(str(resource.element), "html.parser")
    for unwanted in element.select("aside.tk-community, script, style, .tk-video, iframe"):
        unwanted.decompose()
    _rewrite_links(element, base, names, files)
    body = _Converter(heading_style="ATX", bullets="-").convert(str(element))

    watch = []
    for video in resource.videos:
        if with_videos:
            watch.append(f"![[{video.filename}]]")
        watch.append(f"[Watch online]({video.url})")

    front = "\n".join([
        "---",
        'category: "[[Clippings]]"',
        f"title: {json.dumps(resource.title, ensure_ascii=False)}",
        f"source: {urldefrag(base).url}#{resource.anchor}",
        f"clipped: {clipped}",
        "tags:",
        "  - clippings",
        "---",
    ])
    return front + "\n" + _tidy("\n\n".join([*watch, body]))
