from email.message import Message
from io import BytesIO
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from rhythmokie.engine import song_links

# Synthetic markup matches the published site's layout; it contains no real song text.
PAGE = """
<html><body><h1>Practice &amp; chord study</h1><nav>Ignore navigation</nav>
<article class="lyrics-content-container select-none protected-content">
<div class="lyrics-content">
  <h2>Intro</h2>
  <blockquote><p>|<code data-chord="C">C</code>_<code data-chord="Am">Am</code>_|</p></blockquote>
  <h2>Verse 1</h2>
  <div class="flex flex-wrap items-stretch">
    <div class="flex flex-col"><code data-chord="C">C</code>
      <a data-slot="hover-card-trigger"><svg>Ignore diagram</svg>Ignore tooltip</a>
      <span>First phrase </span></div>
    <div class="flex flex-col"><code data-chord="G/B">G/B</code><span>then second</span></div>
  </div>
  <div class="flex flex-wrap items-stretch">
    <div class="flex flex-col"><span>Another phrase </span></div>
    <div class="flex flex-col"><code data-chord="F#m7">F#m7</code><span>last words</span></div>
  </div>
  <div class="flex flex-wrap items-stretch"><code data-chord="Dm">Dm</code></div>
  <p><span>Final &lt;unsafe&gt; words</span><br/>Ending line</p>
  <script>Ignore script</script><div hidden>Ignore hidden content</div>
</div></article><footer>Ignore footer</footer></body></html>
"""

CHORDIE_PAGE = """
<html><body><nav>Ignore navigation</nav>
<h1 class="song-reader-label">Practice song</h1>
<section class="song-sheet reader-compact-lines" aria-label="Song">
  <div class="sheet-line section-verse kind-comment"><span class="lyric">VERSE 1:</span></div>
  <div class="sheet-line section-verse kind-text blank-song-line"><span class="lyric"> </span></div>
  <div class="sheet-line section-verse kind-text has-chords"><span class="lyric"> </span>
    <span class="lyric-piece"><span class="chord">C</span><span class="lyric">First</span></span>
    <span class="lyric"> phrase </span>
    <span class="lyric-piece"><span class="chord">G/B</span><span class="lyric">then</span></span>
    <span class="lyric"> second</span>
  </div>
  <div class="sheet-line section-verse kind-text has-chords chord-only-line">
    <span class="lyric"> </span>
    <span class="lyric-piece"><span class="chord">Am</span><span class="lyric"> </span></span>
    <span class="lyric-piece"><span class="chord">F</span><span class="lyric"> </span></span>
  </div>
  <div class="sheet-line section-verse kind-tab"><pre>E--0--|</pre></div>
  <div class="sheet-line section-verse kind-comment song-note"><span class="lyric">Note</span></div>
</section>
<section class="song-source-view"><pre class="chordpro">Ignore source text</pre></section>
</body></html>
"""


def test_song_sheet_preserves_original_chord_positions_and_rows():
    result = song_links.parse_song_page(PAGE, "https://studiomaj7.com/songs/2156/")
    assert result["status"] == "linked"
    assert result["title"] == "Practice & chord study"
    assert result["segments"] == []
    assert result["lines"][0] == {"text": "Intro", "chords": [], "section": True}
    assert result["lines"][1] == {
        "text": "|__|",
        "chords": [{"offset": 1, "label": "C"}, {"offset": 2, "label": "Am"}],
    }
    assert result["lines"][3] == {
        "text": "First phrase then second",
        "chords": [{"offset": 0, "label": "C"}, {"offset": 13, "label": "G/B"}],
    }
    assert result["lines"][4]["chords"] == [{"offset": 15, "label": "F#m7"}]
    assert result["lines"][5] == {"text": "", "chords": [{"offset": 0, "label": "Dm"}]}
    assert result["lines"][-2]["text"] == "Final <unsafe> words"
    assert result["lines"][-1]["text"] == "Ending line"
    assert "Ignore" not in result["text"]


def test_chordie_song_sheet_preserves_chords_and_skips_tablature():
    result = song_links.parse_song_page(
        CHORDIE_PAGE, "https://www.chordie.com/source-songs/6721409/"
    )
    assert result["status"] == "linked"
    assert result["source"] == "Chordie"
    assert result["source_url"] == "https://www.chordie.com/source-songs/6721409/"
    assert result["title"] == "Practice song"
    assert result["lines"][0] == {"text": "VERSE 1:", "chords": [], "section": True}
    assert result["lines"][1] == {
        "text": "First phrase then second",
        "chords": [{"offset": 0, "label": "C"}, {"offset": 13, "label": "G/B"}],
    }
    assert result["lines"][2]["chords"] == [
        {"offset": 0, "label": "Am"},
        {"offset": 0, "label": "F"},
    ]
    assert result["lines"][3] == {"text": "Note", "chords": []}
    assert [line["text"] for line in result["lines"]].count("E--0--|") == 0


@pytest.mark.parametrize(
    "value",
    [
        "http://studiomaj7.com/songs/2156/",
        "https://studiomaj7.com.evil.example/songs/2156/",
        "https://evil.example/songs/2156/",
        "https://user:password@studiomaj7.com/songs/2156/",
        "https://studiomaj7.com:444/songs/2156/",
        "https://studiomaj7.com:bad/songs/2156/",
        "https://studiomaj7.com/songs",
        "https://studiomaj7.com/songs/../private",
        "file:///etc/passwd",
        "https://[bad/songs/2156/",
    ],
)
def test_only_public_studiomaj7_song_urls_are_accepted(value):
    with pytest.raises(ValueError, match="StudioMaj7 song link"):
        song_links.song_url(value)


@pytest.mark.parametrize(
    "value",
    [
        "http://www.chordie.com/source-songs/6721409/",
        "https://www.chordie.com.evil.example/source-songs/6721409/",
        "https://evil.example/source-songs/6721409/",
        "https://user:password@www.chordie.com/source-songs/6721409/",
        "https://www.chordie.com:444/source-songs/6721409/",
        "https://www.chordie.com/source-songs/6721409/extra",
        "https://www.chordie.com/source-songs/../private",
        "https://www.chordie.com/source-songs/",
    ],
)
def test_only_public_chordie_source_song_urls_are_accepted(value):
    with pytest.raises(ValueError, match="Chordie source-song link"):
        song_links.song_url(value)


def test_song_url_removes_tracking_and_normalizes_www():
    assert song_links.song_url(
        " https://www.studiomaj7.com:443/songs/42?utm_source=app#sheet "
    ) == ("https://studiomaj7.com/songs/42/")
    assert song_links.song_url(
        " https://chordie.com:443/source-songs/42?utm_source=app#sheet "
    ) == ("https://www.chordie.com/source-songs/42/")


def test_redirect_to_another_host_is_rejected_before_following():
    with pytest.raises(ValueError, match="StudioMaj7 song link"):
        song_links._SongRedirects().redirect_request(
            Request("https://studiomaj7.com/songs/42/"),
            None,
            302,
            "Found",
            {},
            "http://127.0.0.1/private",
        )


@pytest.mark.parametrize(
    "page", ["<main>Site unavailable</main>", "<div class='lyrics-content'></div>"]
)
def test_missing_or_empty_sheet_does_not_import_navigation_as_lyrics(page):
    with pytest.raises(ValueError, match="sheet"):
        song_links.parse_song_page(page, "https://studiomaj7.com/songs/42/")


def _response(
    data, content_type="text/html; charset=utf-8", url="https://studiomaj7.com/songs/42/"
):
    response = BytesIO(data)
    response.headers = Message()
    response.headers["Content-Type"] = content_type
    response.geturl = lambda: url
    return response


def test_fetch_checks_timeout_and_imports_only_supplied_song(monkeypatch):
    def open_page(request, timeout):
        assert request.full_url == "https://studiomaj7.com/songs/42/"
        assert timeout == song_links.TIMEOUT_SECONDS
        return _response(PAGE.encode())

    monkeypatch.setattr(song_links, "build_opener", lambda *args: SimpleNamespace(open=open_page))
    result = song_links.fetch_song_sheet("https://studiomaj7.com/songs/42/?tracking=1")
    assert result["source_url"] == "https://studiomaj7.com/songs/42/"
    assert result["lines"][3]["text"] == "First phrase then second"


@pytest.mark.parametrize(
    ("data", "content_type", "message"),
    [(b"x" * 11, "text/html", "too large"), (b"binary", "application/pdf", "HTML song sheet")],
)
def test_fetch_rejects_oversized_or_non_html_pages(monkeypatch, data, content_type, message):
    monkeypatch.setattr(song_links, "MAX_PAGE_BYTES", 10)
    monkeypatch.setattr(
        song_links,
        "build_opener",
        lambda *args: SimpleNamespace(open=lambda *args, **kwargs: _response(data, content_type)),
    )
    with pytest.raises(ValueError, match=message):
        song_links.fetch_song_sheet("https://studiomaj7.com/songs/42/")


def test_inline_spaces_and_preformatted_linebreaks_are_preserved():
    result = song_links.parse_song_page(
        '<div class="lyrics-content"><p><span>First</span> <code data-chord="Am">Am</code>'
        "<span>next</span></p><pre>Instrumental\nLast line</pre></div>",
        "https://studiomaj7.com/songs/42/",
    )
    assert result["lines"][0] == {
        "text": "First next",
        "chords": [{"offset": 6, "label": "Am"}],
    }
    assert [line["text"] for line in result["lines"]][1:] == ["Instrumental", "Last line"]


def test_large_song_sheet_is_rejected_before_alignment(monkeypatch):
    monkeypatch.setattr(song_links, "MAX_SHEET_LINES", 1)
    with pytest.raises(ValueError, match="too many"):
        song_links.parse_song_page(PAGE, "https://studiomaj7.com/songs/42/")


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (URLError("offline"), "Cannot reach"),
        (HTTPError("url", 404, "missing", {}, None), "HTTP 404"),
    ],
)
def test_fetch_reports_network_or_http_failure(monkeypatch, error, message):
    def open_page(*args, **kwargs):
        raise error

    monkeypatch.setattr(song_links, "build_opener", lambda *args: SimpleNamespace(open=open_page))
    with pytest.raises(ValueError, match=message):
        song_links.fetch_song_sheet("https://studiomaj7.com/songs/42/")
