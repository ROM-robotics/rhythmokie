import Foundation

enum PlaylistPackError: LocalizedError {
    case invalidManifest(String)
    case notAPlayerPlaylist
    case missingFile(String)

    var errorDescription: String? {
        switch self {
        case .invalidManifest(let detail):
            return "The playlist manifest is invalid: \(detail)"
        case .notAPlayerPlaylist:
            return "This ZIP has no player playlist data. Export it from the desktop Share tab."
        case .missingFile(let path):
            return "The playlist pack is missing \(path)."
        }
    }
}

enum PlaylistPackParser {
    static let supportedVersion = 1

    static func parseManifest(
        _ data: Data,
        folderName: String,
        fallbackName: String
    ) throws -> Playlist {
        guard let root = try JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            throw PlaylistPackError.invalidManifest("manifest.json is not a JSON object.")
        }
        guard let player = root["player"] as? [String: Any] else {
            throw PlaylistPackError.notAPlayerPlaylist
        }
        guard (player["format"] as? String) == "rhythmokie-playlist" else {
            throw PlaylistPackError.notAPlayerPlaylist
        }
        let version = intValue(player["version"]) ?? 0
        guard version == supportedVersion else {
            throw PlaylistPackError.invalidManifest(
                "Unsupported player playlist version \(version)."
            )
        }
        let playlistInfo = player["playlist"] as? [String: Any] ?? [:]
        let rawName = (playlistInfo["name"] as? String)?
            .trimmingCharacters(in: .whitespacesAndNewlines)
        let name = (rawName?.isEmpty == false ? rawName : nil) ?? fallbackName
        let rawSongs = player["songs"] as? [[String: Any]] ?? []
        guard !rawSongs.isEmpty else {
            throw PlaylistPackError.invalidManifest("The playlist has no songs.")
        }
        var songs: [PlaylistSong] = []
        for raw in rawSongs {
            guard let id = raw["id"] as? String, !id.isEmpty,
                  let title = raw["title"] as? String, !title.isEmpty,
                  let audio = raw["audio"] as? String, !audio.isEmpty
            else {
                throw PlaylistPackError.invalidManifest("A song entry is incomplete.")
            }
            let tracks = stringDictionary(raw["tracks"])
            let stems = stringDictionary(raw["stems"])
            let chords = parseChords(raw["chords"])
            let lyrics = parseLyrics(raw["lyrics"] as? [String: Any] ?? [:])
            let duration = doubleValue(raw["duration"])
            let bpm = doubleValue(raw["bpm"])
            songs.append(
                PlaylistSong(
                    id: id,
                    title: title,
                    audio: audio,
                    tracks: tracks,
                    stems: stems,
                    defaultMode: raw["default_mode"] as? String ?? "",
                    duration: duration,
                    key: raw["key"] as? String ?? "",
                    bpm: bpm,
                    chords: chords,
                    lyricsText: lyrics.text,
                    lyricLines: lyrics.lines,
                    separationMode: raw["separation_mode"] as? String ?? "",
                    practiceReady: (raw["practice_ready"] as? Bool) ?? !tracks.isEmpty
                )
            )
        }
        let createdAt = parseDate(playlistInfo["created_at"] as? String) ?? Date()
        return Playlist(
            id: UUID(),
            name: name,
            createdAt: createdAt,
            folderName: folderName,
            songs: songs
        )
    }

    private static func parseLyrics(
        _ lyrics: [String: Any]
    ) -> (text: String, lines: [LyricLine]) {
        let rawText = lyrics["text"] as? String ?? ""
        var lines: [LyricLine] = []
        if let segments = lyrics["segments"] as? [[String: Any]], !segments.isEmpty {
            for segment in segments {
                guard let text = segment["text"] as? String else {
                    continue
                }
                lines.append(
                    LyricLine(
                        start: doubleValue(segment["start"]),
                        end: doubleValue(segment["end"]),
                        text: text,
                        chords: []
                    )
                )
            }
            lines.sort { ($0.start ?? 0) < ($1.start ?? 0) }
        } else if let rawLines = lyrics["lines"] as? [[String: Any]], !rawLines.isEmpty {
            for rawLine in rawLines {
                let text = rawLine["text"] as? String ?? ""
                var labels: [String] = []
                if let rawChords = rawLine["chords"] as? [[String: Any]] {
                    for chord in rawChords {
                        if let label = chord["label"] as? String, !label.isEmpty {
                            labels.append(label)
                        }
                    }
                }
                lines.append(
                    LyricLine(start: nil, end: nil, text: text, chords: labels)
                )
            }
        }
        let text = rawText.isEmpty
            ? lines.map(\.text).joined(separator: "\n")
            : rawText
        return (text, lines)
    }

    private static func parseChords(_ raw: Any?) -> [ChordEvent] {
        guard let items = raw as? [[String: Any]] else {
            return []
        }
        var result: [ChordEvent] = []
        for item in items {
            guard let start = doubleValue(item["start"]),
                  let end = doubleValue(item["end"]),
                  let label = item["label"] as? String
            else {
                continue
            }
            result.append(
                ChordEvent(
                    start: start,
                    end: max(end, start),
                    label: label,
                    confidence: doubleValue(item["confidence"])
                )
            )
        }
        return result
    }

    private static func stringDictionary(_ raw: Any?) -> [String: String] {
        guard let dictionary = raw as? [String: Any] else {
            return [:]
        }
        var result: [String: String] = [:]
        for (key, value) in dictionary {
            if let text = value as? String, !text.isEmpty {
                result[key] = text
            }
        }
        return result
    }

    private static func doubleValue(_ raw: Any?) -> Double? {
        if let number = raw as? NSNumber {
            return number.doubleValue
        }
        if let text = raw as? String {
            return Double(text)
        }
        return nil
    }

    private static func intValue(_ raw: Any?) -> Int? {
        if let number = raw as? NSNumber {
            return number.intValue
        }
        if let text = raw as? String {
            return Int(text)
        }
        return nil
    }

    private static func parseDate(_ raw: String?) -> Date? {
        guard let raw else {
            return nil
        }
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = formatter.date(from: raw) {
            return date
        }
        formatter.formatOptions = [.withInternetDateTime]
        return formatter.date(from: raw)
    }
}

enum PlaylistPackImporter {
    static func importPack(from source: URL, library: SongLibrary) throws -> Playlist {
        let archive = try StoredZipArchive(url: source)
        defer { archive.close() }
        guard archive.entries["manifest.json"] != nil else {
            throw PlaylistPackError.invalidManifest("manifest.json is missing.")
        }
        let manifest = try archive.readEntry("manifest.json")
        let folderName = UUID().uuidString.lowercased()
        let fallbackName = source.deletingPathExtension().lastPathComponent
        let playlist = try PlaylistPackParser.parseManifest(
            manifest,
            folderName: folderName,
            fallbackName: fallbackName
        )
        for song in playlist.songs {
            var referenced = [song.audio]
            referenced.append(contentsOf: song.tracks.values)
            referenced.append(contentsOf: song.stems.values)
            for path in referenced {
                _ = try StoredZipArchive.safeRelativePath(path)
                guard archive.entries[path] != nil else {
                    throw PlaylistPackError.missingFile(path)
                }
            }
        }
        let destination = library.playlistsDirectory.appendingPathComponent(
            folderName,
            isDirectory: true
        )
        do {
            try archive.extract(to: destination)
        } catch {
            try? FileManager.default.removeItem(at: destination)
            throw error
        }
        return playlist
    }
}
