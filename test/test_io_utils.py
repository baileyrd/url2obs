from pathlib import Path

import pytest

from io_utils import MAX_NAME_LENGTH, sanitize_filename, save_markdown

URL = "https://example.invalid/free/guide"


def save(title: str, folder: Path, url: str = URL, body: str = "body") -> Path:
    return Path(save_markdown({"title": title, "url": url}, body, str(folder)))


def test_removes_bad_characters_and_collapses_whitespace() -> None:
    assert sanitize_filename(' a\\b/c:d*e?f"g<h>i|j\x00k \n\t l. ') == "abcdefghijk l"


@pytest.mark.parametrize("title", ["CON", "nul", "com1.notes"])
def test_prefixes_reserved_windows_names(title: str) -> None:
    assert sanitize_filename(title) == f"_{title}"


def test_caps_long_titles(tmp_path: Path) -> None:
    assert save("x" * 500, tmp_path).stem == "x" * MAX_NAME_LENGTH


def test_collision_never_overwrites(tmp_path: Path) -> None:
    paths = [save("Same", tmp_path, body=str(n)) for n in range(3)]
    assert len(set(paths)) == 3
    assert [path.read_text(encoding="utf-8") for path in paths] == ["0", "1", "2"]
    assert paths[0].name == "Same.md"
    assert paths[1].name.startswith("Same ")


@pytest.mark.parametrize("title", ["", "   ", "???"])
def test_empty_title_falls_back_to_url_slug(tmp_path: Path, title: str) -> None:
    assert save(title, tmp_path).name == "example-invalid-free-guide.md"
