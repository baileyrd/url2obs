"""splitter.py: write one note per resource and download what it links to."""

import os
import shutil
import subprocess
import sys
from datetime import date

import requests
from bs4 import BeautifulSoup

import downloader
import resources


def download_file(url: str, path: str) -> bool:
    """Save url to path unless it is already there."""
    if os.path.exists(path):
        return True
    try:
        response = downloader.fetch(resources.raw_url(url))
        if path.endswith(".pdf") and not response.content.startswith(b"%PDF"):
            raise ValueError("response is not a PDF")
        with open(f"{path}.part", "wb") as f:
            f.write(response.content)
        os.replace(f"{path}.part", path)
    except (requests.RequestException, ValueError, OSError) as error:
        print(f"FAIL {url}: {error}", file=sys.stderr)
        return False
    print(f"Saved {path}")
    return True


def download_video(video: resources.Video, folder: str, max_height: int) -> bool:
    """Download one video with yt-dlp unless it is already there."""
    path = os.path.join(folder, video.filename)
    if os.path.exists(path):
        return True
    command = [
        "yt-dlp", "--no-playlist", "--merge-output-format", "mp4", "--remux-video", "mp4",
        "-S", f"res:{max_height},vcodec:h264,acodec:m4a",
        "-o", path,
    ]
    if shutil.which("node"):  # YouTube needs a JavaScript runtime; yt-dlp only enables deno
        command += ["--js-runtimes", "node"]
    command += ["--", video.url]
    if subprocess.run(command).returncode != 0 or not os.path.exists(path):
        print(f"FAIL {video.url}", file=sys.stderr)
        return False
    return True


def write_note(path: str, markdown: str) -> None:
    """Create the note; an existing one is left alone."""
    try:
        with open(path, "x", encoding="utf-8") as f:
            f.write(markdown)
    except FileExistsError:
        print(f"Kept existing {path}")


def split_page(html: str, url: str, output_dir: str, *, selector: str,
               with_files: bool, with_videos: bool, max_height: int = 1080) -> bool:
    """Split the page into notes; return False if anything failed."""
    soup = BeautifulSoup(html, "html.parser")
    found = resources.split(soup, selector)
    if not found:
        print(f"FAIL {url}: nothing matches {selector!r}", file=sys.stderr)
        return False
    if with_videos and not shutil.which("yt-dlp"):
        print("FAIL --videos needs yt-dlp on PATH", file=sys.stderr)
        return False
    os.makedirs(output_dir, exist_ok=True)

    files = resources.find_files(soup, url) if with_files else {}
    results = []
    if files:
        os.makedirs(os.path.join(output_dir, "files"), exist_ok=True)
    saved = {}
    for link, name in files.items():
        ok = download_file(link, os.path.join(output_dir, "files", name))
        results.append(ok)
        if ok:  # a failed download keeps its web link in the notes
            saved[link] = name

    names = {resource.anchor: resource.name for resource in found}
    today = date.today().isoformat()
    for resource in found:
        markdown = resources.render(resource, url, names, saved,
                                    clipped=today, with_videos=with_videos)
        write_note(os.path.join(output_dir, f"{resource.name}.md"), markdown)
    print(f"Wrote {len(found)} notes to {output_dir}; {len(saved)} of {len(files)} files saved")

    if with_videos:
        folder = os.path.join(output_dir, "videos")
        os.makedirs(folder, exist_ok=True)
        videos = list(dict.fromkeys(v for resource in found for v in resource.videos))
        done = [download_video(video, folder, max_height) for video in videos]
        print(f"{sum(done)} of {len(videos)} videos saved")
        results += done
    return all(results)
