from rhythmokie.engine.lyrics import empty_lyrics, parse_lyrics
from rhythmokie.ui.song_sheet import sheet_rows


def test_lrc_timestamps_and_plain_text():
    result = parse_lyrics("[ar:artist]\n[00:01.50]First line\n[00:03.00]Last line", 5)
    assert result["segments"] == [
        {"start": 1.5, "end": 3, "text": "First line"},
        {"start": 3, "end": 5, "text": "Last line"},
    ]
    plain = parse_lyrics("A whole song\nLast line", 5)
    assert plain["segments"] == [] and plain["text"] == "A whole song\nLast line"


def test_no_sheet_has_no_demo_lyrics():
    result = empty_lyrics()
    assert result["status"] == "none"
    assert result["segments"] == [] and result["text"] == "" and result["source_url"] == ""


def test_full_sheet_covers_intro_all_lyrics_and_outro():
    analysis = {
        "duration": 6,
        "chords": [
            {"start": 0, "end": 2, "label": "C"},
            {"start": 2, "end": 4, "label": "Am"},
            {"start": 4, "end": 6, "label": "G"},
        ],
    }
    lyrics = {
        "segments": [
            {"start": 1, "end": 3, "text": "First line"},
            {"start": 3, "end": 5, "text": "Last line"},
        ]
    }
    rows = sheet_rows(analysis, lyrics)
    assert rows[0]["start"] == 0 and rows[-1]["end"] == 6
    assert [row["text"] for row in rows if row["text"]] == ["First line", "Last line"]
    assert rows[1]["label"] == "C  →  Am"
