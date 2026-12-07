from bs4 import BeautifulSoup

import resources

BASE = "https://example.com/free/"
PAGE = """
<article class="tk-resource" data-resource-body="one">
  <h2 class="tk-resource-title">First: [Guide]</h2>
  <div class="tk-video"><a data-yt-id="abc123" data-yt-title="50% #1 demo" href="#">thumb</a></div>
  <pre><code>def f():
        return 1


# end</code></pre>
  <a href="#two">next</a> <a href="/kit/a.pdf">pdf</a>
  <a href="https://github.com/o/r/blob/main/SKILL.md">skill</a>
  <aside class="tk-community">Join now</aside>
</article>
<article class="tk-resource" data-resource-body="two">
  <h2 class="tk-resource-title">First: [Guide]</h2>
  <iframe src="https://www.loom.com/embed/ff00" title="Loom talk"></iframe>
</article>
"""


def _render(with_videos=True):
    soup = BeautifulSoup(PAGE, "html.parser")
    found = resources.split(soup)
    files = resources.find_files(soup, BASE)
    names = {r.anchor: r.name for r in found}
    return found, files, resources.render(
        found[0], BASE, names, files, clipped="2026-01-01", with_videos=with_videos)


def test_split_gives_unique_safe_names():
    found, _, _ = _render()
    assert [r.name for r in found] == ["First Guide", "First Guide (two)"]


def test_videos_are_named_safely():
    found, _, _ = _render()
    assert found[0].videos[0].filename == "50 1 demo abc123.mp4"
    assert found[1].videos[0].url == "https://www.loom.com/share/ff00"


def test_github_files_get_distinct_names_and_raw_urls():
    _, files, _ = _render()
    assert sorted(files.values()) == ["a.pdf", "o r SKILL.md"]
    assert resources.raw_url("https://github.com/o/r/blob/main/SKILL.md") == \
        "https://raw.githubusercontent.com/o/r/main/SKILL.md"


def test_note_keeps_code_drops_ad_and_links_locally():
    _, _, note = _render()
    assert "def f():\n        return 1\n\n\n# end" in note
    assert "Join now" not in note and "thumb" not in note
    assert "![[50 1 demo abc123.mp4]]" in note
    assert "(First%20Guide%20%28two%29.md)" in note
    assert "(files/a.pdf)" in note


def test_code_containing_a_fence_gets_a_longer_fence():
    page = '<article class="tk-resource"><pre><code>a\n```\nb\n```</code></pre></article>'
    found = resources.split(BeautifulSoup(page, "html.parser"))
    note = resources.render(found[0], BASE, {}, {}, clipped="2026-01-01", with_videos=False)
    assert "````\na\n```\nb\n```\n````" in note


def test_without_videos_only_the_web_link_is_written():
    _, _, note = _render(with_videos=False)
    assert "![[" not in note
    assert "[Watch online](https://www.youtube.com/watch?v=abc123)" in note
