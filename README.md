# url2obs
 URL to Obsidian Markdown tool

## Capabilities

- `url-to-markdown`: Converts web pages into Obsidian Markdown notes
- `link-harvest`: Harvests and converts the links on a cookie-gated index page
- `resource-split`: Splits a page of many resources into one note each, with optional file and video download

## Usage

Needs Python 3.12 or newer.

```powershell
pip install -r requirements.txt
python src/cli.py --url https://example.com/article --output_dir Clippings
python src/cli.py --urls urls.txt --output_dir Clippings   # one URL per line, # for comments
```

### Harvest a cookie-gated index page

Copy the `Cookie` request header from your browser's dev tools, then:

```powershell
$env:URL2OBS_COOKIE = "name=value; name2=value2"
python src/cli.py --harvest https://charlieautomates.com/free-resources/ --output_dir Clippings --links-only
python src/cli.py --harvest https://charlieautomates.com/free-resources/ --output_dir Clippings
```

Run `--links-only` first and check `Clippings/links.txt`. A harvest requests every link in it,
including any logout link. To leave links out, delete those lines and convert the file with
`--urls Clippings/links.txt`.

| Option | Effect |
| --- | --- |
| `--all-hosts` | Also follow off-site links (default: same host only) |
| `--links-only` | Write `links.txt` and stop |
| `--delay SECONDS` | Pause between harvested pages (default 0.5) |
| `--cookies-file PATH` | Use a Netscape `cookies.txt` export |

The `URL2OBS_COOKIE` value is only sent to the host of the URL you pass (with `--urls`, to every host
listed in the file). Existing notes are never overwritten; a repeat run adds copies with a hash in the name.
The exit code is 1 if any page failed.

### Split a page of many resources

```powershell
python src/cli.py --split https://charlieautomates.com/free-resources/ --output_dir "Clippings/Free Resources" --files --videos
```

Writes one note per element matching `--selector` (default `article.tk-resource`).
`--files` saves linked PDF and `.md` files to `files/`. `--videos` saves embedded YouTube and Loom
videos to `videos/`; it needs `yt-dlp` and `ffmpeg` on PATH. Use `--max-height` to pick a smaller
resolution. A repeat run skips downloads and notes that already exist.

## Tests

```powershell
pip install pytest
python -m pytest test
```
