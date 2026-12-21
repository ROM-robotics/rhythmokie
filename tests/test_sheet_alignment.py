import pytest

from rhythmokie.engine.sheet_alignment import chord_key, sheet_timeline


@pytest.fixture
def linked():
    return {
        "status": "linked",
        "segments": [],
        "source_url": "https://studiomaj7.com/songs/2156/",
        "lines": [
            {"text": "First lyric", "chords": [{"offset": 0, "label": "C"}]},
            {"text": "Middle lyric", "chords": [{"offset": 0, "label": "Am"}]},
            {"text": "Final lyric", "chords": [{"offset": 0, "label": "G"}]},
        ],
    }


@pytest.fixture
def analysis():
    return {
        "duration": 12,
        "chords": [
            {"start": 0, "end": 4, "label": "C"},
            {"start": 4, "end": 8, "label": "Am"},
            {"start": 8, "end": 12, "label": "G"},
        ],
    }


def test_untimed_source_chords_match_ai_but_remain_distinct(analysis, linked):
    linked["lines"][0]["chords"][0]["label"] = "Cmaj7"
    rows, events, timing = sheet_timeline(analysis, linked)
    assert timing == "estimated"
    assert [event["start"] for event in events] == [0, 4, 8]
    assert events[0]["label"] == "Cmaj7" and analysis["chords"][0]["label"] == "C"
    assert rows[-1]["end"] == 12
    assert "start" not in linked["lines"][0]


def test_manual_sync_is_monotonic_and_overrides_estimation(analysis, linked):
    linked["sync_points"] = [{"line": 1, "time": 6}]
    rows, events, timing = sheet_timeline(analysis, linked)
    assert timing == "manual"
    assert rows[1]["start"] == 6 and events[1]["start"] == 6
    assert rows[-1]["end"] == 12
    linked["sync_points"].append({"line": 2, "time": 5})
    with pytest.raises(ValueError, match="song order"):
        sheet_timeline(analysis, linked)


def test_missing_sheet_and_old_demo_never_supply_lyrics(analysis):
    assert sheet_timeline(analysis, {}) == ([], [], "none")
    assert sheet_timeline(analysis, {"status": "demo", "text": "Old fake lyric"}) == (
        [],
        [],
        "none",
    )


def test_no_matching_chords_still_has_ordered_estimated_timing(analysis, linked):
    for line in linked["lines"]:
        line["chords"][0]["label"] = "F#"
    rows, events, timing = sheet_timeline(analysis, linked)
    assert timing == "estimated"
    assert [row["start"] for row in rows] == [0, 4, 8]
    assert events[-1]["end"] == 12


def test_matching_handles_enharmonic_roots_and_preserves_minor_quality():
    assert chord_key("Gbm") == chord_key("F#m7")
    assert chord_key("Cmaj7") == chord_key("C")
    assert chord_key("Cm") != chord_key("C")
