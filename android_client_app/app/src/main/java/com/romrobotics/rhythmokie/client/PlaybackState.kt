package com.romrobotics.rhythmokie.client

import org.json.JSONArray
import org.json.JSONObject

data class LyricLine(
    val text: String,
    val start: Double,
    val end: Double,
)

data class LyricEvent(
    val line: Int,
    val offset: Int,
    val label: String,
    val start: Double,
    val end: Double,
)

data class AiChord(
    val start: Double,
    val end: Double,
    val label: String,
)

data class CurrentInfo(
    val lineIndex: Int?,
    val line: String,
    val lineStart: Double?,
    val lineEnd: Double?,
    val eventIndex: Int?,
    val sheetChord: String,
    val aiChordIndex: Int?,
    val aiChord: String,
    val chord: String,
)

data class MixInfo(
    val vocalOn: Boolean,
    val rhythmOn: Boolean,
    val track: String,
    val model: String,
    val device: String,
)

data class PlaybackState(
    val title: String,
    val songId: String,
    val separationMode: String,
    val playing: Boolean,
    val positionMs: Long,
    val durationMs: Long,
    val positionSeconds: Double,
    val durationSeconds: Double,
    val key: String,
    val bpm: Double?,
    val lyricsStatus: String,
    val lyricsSourceUrl: String,
    val lyricsText: String,
    val lyricsTiming: String,
    val lyricsLines: List<LyricLine>,
    val lyricsEvents: List<LyricEvent>,
    val chords: List<AiChord>,
    val current: CurrentInfo,
    val mix: MixInfo,
    val sequence: Long,
    val serverTime: Double,
)

object PlaybackStateParser {
    fun parse(text: String): PlaybackState {
        val root = JSONObject(text)
        val lyrics = root.optJSONObject("lyrics") ?: JSONObject()
        val current = root.optJSONObject("current") ?: JSONObject()
        val mix = root.optJSONObject("mix") ?: JSONObject()
        return PlaybackState(
            title = root.optStringOrEmpty("title"),
            songId = root.optStringOrEmpty("song_id"),
            separationMode = root.optStringOrEmpty("separation_mode"),
            playing = root.optBoolean("playing", false),
            positionMs = root.optLong("position_ms", 0L),
            durationMs = root.optLong("duration_ms", 0L),
            positionSeconds = root.optDouble("position_seconds", 0.0).finiteOrZero(),
            durationSeconds = root.optDouble("duration_seconds", 0.0).finiteOrZero(),
            key = root.optStringOrEmpty("key"),
            bpm = root.optNullableDouble("bpm"),
            lyricsStatus = lyrics.optStringOrEmpty("status", "none"),
            lyricsSourceUrl = lyrics.optStringOrEmpty("source_url"),
            lyricsText = lyrics.optStringOrEmpty("text"),
            lyricsTiming = lyrics.optStringOrEmpty("timing", "none"),
            lyricsLines = parseLines(lyrics.optJSONArray("lines")),
            lyricsEvents = parseEvents(lyrics.optJSONArray("events")),
            chords = parseChords(root.optJSONArray("chords")),
            current = CurrentInfo(
                lineIndex = current.optNullableInt("line_index"),
                line = current.optStringOrEmpty("line"),
                lineStart = current.optNullableDouble("line_start"),
                lineEnd = current.optNullableDouble("line_end"),
                eventIndex = current.optNullableInt("event_index"),
                sheetChord = current.optStringOrEmpty("sheet_chord"),
                aiChordIndex = current.optNullableInt("ai_chord_index"),
                aiChord = current.optStringOrEmpty("ai_chord"),
                chord = current.optStringOrEmpty("chord"),
            ),
            mix = MixInfo(
                vocalOn = mix.optBoolean("vocal_on", false),
                rhythmOn = mix.optBoolean("rhythm_on", true),
                track = mix.optStringOrEmpty("track"),
                model = mix.optStringOrEmpty("model"),
                device = mix.optStringOrEmpty("device"),
            ),
            sequence = root.optLong("sequence", 0L),
            serverTime = root.optDouble("server_time", 0.0).finiteOrZero(),
        )
    }

    private fun parseLines(array: JSONArray?): List<LyricLine> {
        if (array == null) return emptyList()
        val result = ArrayList<LyricLine>(array.length())
        for (index in 0 until array.length()) {
            val item = array.optJSONObject(index) ?: continue
            result.add(
                LyricLine(
                    text = item.optStringOrEmpty("text"),
                    start = item.optDouble("start", 0.0).finiteOrZero(),
                    end = item.optDouble("end", 0.0).finiteOrZero(),
                )
            )
        }
        return result
    }

    private fun parseEvents(array: JSONArray?): List<LyricEvent> {
        if (array == null) return emptyList()
        val result = ArrayList<LyricEvent>(array.length())
        for (index in 0 until array.length()) {
            val item = array.optJSONObject(index) ?: continue
            result.add(
                LyricEvent(
                    line = item.optInt("line", 0),
                    offset = item.optInt("offset", 0),
                    label = item.optStringOrEmpty("label"),
                    start = item.optDouble("start", 0.0).finiteOrZero(),
                    end = item.optDouble("end", 0.0).finiteOrZero(),
                )
            )
        }
        return result
    }

    private fun parseChords(array: JSONArray?): List<AiChord> {
        if (array == null) return emptyList()
        val result = ArrayList<AiChord>(array.length())
        for (index in 0 until array.length()) {
            val item = array.optJSONObject(index) ?: continue
            result.add(
                AiChord(
                    start = item.optDouble("start", 0.0).finiteOrZero(),
                    end = item.optDouble("end", 0.0).finiteOrZero(),
                    label = item.optStringOrEmpty("label"),
                )
            )
        }
        return result
    }
}

private fun JSONObject.optStringOrEmpty(name: String, fallback: String = ""): String {
    if (!has(name) || isNull(name)) return fallback
    return optString(name, fallback)
}

private fun JSONObject.optNullableInt(name: String): Int? {
    if (!has(name) || isNull(name)) return null
    return optInt(name)
}

private fun JSONObject.optNullableDouble(name: String): Double? {
    if (!has(name) || isNull(name)) return null
    val value = optDouble(name, Double.NaN)
    return if (value.isFinite()) value else null
}

private fun Double.finiteOrZero(): Double = if (isFinite()) this else 0.0
