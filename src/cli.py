""" cli.py or main.py (Command-Line Interface):

    Responsibility: Handles user interaction, command-line argument parsing (using argparse or click), and orchestrates the overall process.

    Why: This is the entry point for your application. Makes it easy to run your application from the command line 
    (e.g., python cli.py --url https://example.com --output-dir notes).
"""


import argparse
import os
import sys
import time
from urllib.parse import urlsplit
import requests
import converter  # Assuming your main logic is in converter.py
import downloader
import links
import resources
import splitter

def read_url_file(path: str) -> list[str]:
    """Return the URLs in a file, skipping blank lines and # comments."""
    with open(path, 'r', encoding='utf-8-sig') as f:
        lines = [line.strip() for line in f]
    return [line for line in lines if line and not line.startswith('#')]

def configure_session(args: argparse.Namespace, cookie_urls: list[str]) -> None:
    """Replace the shared session with one carrying the user's cookies."""
    try:
        downloader.session = downloader.make_session(
            os.environ.get("URL2OBS_COOKIE"), args.cookies_file, cookie_urls=cookie_urls)
    except ValueError as error:
        sys.exit(f"cookie error: {error}")

def fetch_index(url: str) -> requests.Response:
    """Fetch the index page; exit if it fails or redirects to another path."""
    try:
        response = downloader.fetch(url)
    except (requests.RequestException, ValueError) as error:
        sys.exit(f"FAIL {url}: {error}")
    requested = response.history[0].url if response.history else response.url
    if urlsplit(response.url).path != urlsplit(requested).path:
        sys.exit(f"redirected to {response.url}; cookies missing or expired")
    return response

def write_links(urls: list[str], output_dir: str) -> str:
    """Write one URL per line to <output_dir>/links.txt and return its path."""
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "links.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(f"{url}\n" for url in urls)
    return path

def convert_all(urls: list[str], output_dir: str, delay: float = 0) -> bool:
    """Convert every URL; return False if any of them failed."""
    results = []
    for position, url in enumerate(urls):
        if position:
            time.sleep(max(delay, 0))
        results.append(converter.convert_url(url, output_dir))
    return all(results)

def harvest(args: argparse.Namespace) -> bool:
    """Collect the links on the index page, then convert each one."""
    response = fetch_index(args.harvest)
    urls = links.collect_links(response.text, response.url, same_host=not args.all_hosts)
    path = write_links(urls, args.output_dir)
    print(f"Wrote {len(urls)} links to {path}")
    if args.links_only:
        return True
    return convert_all(urls, args.output_dir, args.delay)

def main() -> None:
    # Redirected Windows output is cp1252; do not crash on other characters
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description="Convert web pages to Obsidian-friendly markdown.")
    parser.add_argument("--url", help="URL of the web page to convert")
    parser.add_argument("--urls", help="Path to a file containing a list of URLs (one per line)")
    parser.add_argument("--output_dir", default="Clippings", help="Directory to store the markdown files")

    parser.add_argument("--cookies-file", help="Netscape cookies.txt file; or set URL2OBS_COOKIE")

    parser.add_argument("--harvest", metavar="INDEX_URL", help="Convert every page linked from INDEX_URL")
    parser.add_argument("--all-hosts", action="store_true", help="With --harvest, also follow off-site links")
    parser.add_argument("--links-only", action="store_true", help="With --harvest, write links.txt and stop")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds between harvested pages")

    parser.add_argument("--split", metavar="PAGE_URL", help="Write one note per resource on PAGE_URL")
    parser.add_argument("--selector", default=resources.DEFAULT_SELECTOR,
                        help="With --split, CSS selector of one resource")
    parser.add_argument("--files", action="store_true", help="With --split, download linked PDF and .md files")
    parser.add_argument("--videos", action="store_true", help="With --split, download embedded videos (needs yt-dlp)")
    parser.add_argument("--max-height", type=int, default=1080, help="With --videos, preferred resolution")

    args = parser.parse_args()

    succeeded = True
    if args.split:
        configure_session(args, [args.split])
        response = fetch_index(args.split)
        succeeded = splitter.split_page(
            response.text, response.url, args.output_dir, selector=args.selector,
            with_files=args.files, with_videos=args.videos, max_height=args.max_height)
    elif args.harvest:
        configure_session(args, [args.harvest])
        succeeded = harvest(args)
    elif args.url:
        configure_session(args, [args.url])
        succeeded = convert_all([args.url], args.output_dir)
    elif args.urls:
        urls = read_url_file(args.urls)
        configure_session(args, urls)
        succeeded = convert_all(urls, args.output_dir)
    else:
        print("Please provide a URL or a file containing URLs.")
    if not succeeded:
        sys.exit(1)

if __name__ == "__main__":
    main()
