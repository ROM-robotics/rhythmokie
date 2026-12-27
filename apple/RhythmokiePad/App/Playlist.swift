import Foundation

struct ChordEvent: Codable, Equatable, Identifiable {
    var start: Double
    var end: Double
    var label: String
    var confidence: Double?

    var id: String { "\(start)-\(end)-\(label)" }
}

struct LyricLine: Codable, Equatable, Identifiable {
    var start: Double?
    var end: Double?
    var text: String
    var chords: [String]

    var id: String {
        if let start {
            return "\(start)-\(text)"
        }
        return "sheet-\(text)-\(chords.joined(separator: ","))"
    }
}

enum SongMode: String, CaseIterable, Codable, Hashable {
    case vocalOnRhythmOn = "vocal_on_rhythm_on"
    case vocalOffRhythmOn = "vocal_off_rhythm_on"
    case vocalOnRhythmOff = "vocal_on_rhythm_off"
    case vocalOffRhythmOff = "vocal_off_rhythm_off"

    static func mode(vocalOn: Bool, rhythmOn: Bool) -> SongMode {
        switch (vocalOn, rhythmOn) {
        case (true, true):
            return .vocalOnRhythmOn
        case (false, true):
            return .vocalOffRhythmOn
        case (true, false):
            return .vocalOnRhythmOff
        case (false, false):
            return .vocalOffRhythmOff
        }
    }

    var vocalOn: Bool {
        self == .vocalOnRhythmOn || self == .vocalOnRhythmOff
    }

    var rhythmOn: Bool {
        self == .vocalOnRhythmOn || self == .vocalOffRhythmOn
    }

    var title: String {
        switch self {
        case .vocalOnRhythmOn:
            return "Original mix"
        case .vocalOffRhythmOn:
            return "Instrumental"
        case .vocalOnRhythmOff:
            return "Vocals only"
        case .vocalOffRhythmOff:
            return "Rhythm only"
        }
    }
}

struct PlaylistSong: Identifiable, Codable, Equatable {
    let id: String
    var title: String
    var audio: String
    var tracks: [String: String]
    var stems: [String: String]
    var defaultMode: String
    var duration: Double?
    var key: String
    var bpm: Double?
    var chords: [ChordEvent]
    var lyricsText: String
    var lyricLines: [LyricLine]
    var separationMode: String
    var practiceReady: Bool

    var hasSeparatedTracks: Bool {
        !tracks.isEmpty
    }

    var resolvedDefaultMode: String {
        if tracks[defaultMode] != nil {
            return defaultMode
        }
        if tracks[SongMode.vocalOffRhythmOn.rawValue] != nil {
            return SongMode.vocalOffRhythmOn.rawValue
        }
        return tracks.keys.sorted().first ?? ""
    }

    func trackPath(for mode: SongMode) -> String? {
        if let path = tracks[mode.rawValue] {
            return path
        }
        if let path = tracks[resolvedDefaultMode] {
            return path
        }
        return audio
    }
}

struct Playlist: Identifiable, Codable, Equatable {
    let id: UUID
    var name: String
    var createdAt: Date
    var folderName: String
    var songs: [PlaylistSong]
}

final class SongLibrary {
    let root: URL
    let playlistsDirectory: URL
    private let fileManager = FileManager.default
    private let lock = NSLock()
    private var storedPlaylists: [Playlist] = []

    private var playlistsURL: URL {
        root.appendingPathComponent("playlists.json")
    }

    init() {
        let base = FileManager.default.urls(
            for: .applicationSupportDirectory,
            in: .userDomainMask
        )[0]
        root = base.appendingPathComponent("Rhythmokie", isDirectory: true)
        playlistsDirectory = root.appendingPathComponent("Playlists", isDirectory: true)
        try? fileManager.createDirectory(
            at: playlistsDirectory,
            withIntermediateDirectories: true
        )
        storedPlaylists = loadFromDisk()
    }

    func allPlaylists() -> [Playlist] {
        lock.lock()
        defer { lock.unlock() }
        return storedPlaylists
    }

    private func loadFromDisk() -> [Playlist] {
        guard let data = try? Data(contentsOf: playlistsURL) else {
            return []
        }
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let decoded = (try? decoder.decode([Playlist].self, from: data)) ?? []
        return decoded.filter {
            fileManager.fileExists(atPath: folderURL(for: $0).path)
        }
    }

    private func saveLocked(_ playlists: [Playlist]) throws {
        try fileManager.createDirectory(
            at: root,
            withIntermediateDirectories: true
        )
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let data = try encoder.encode(playlists)
        try data.write(to: playlistsURL, options: .atomic)
        storedPlaylists = playlists
    }

    func save(_ playlists: [Playlist]) throws {
        lock.lock()
        defer { lock.unlock() }
        try saveLocked(playlists)
    }

    func folderURL(for playlist: Playlist) -> URL {
        playlistsDirectory.appendingPathComponent(playlist.folderName, isDirectory: true)
    }

    func url(for relativePath: String, in playlist: Playlist) -> URL? {
        guard let parts = try? StoredZipArchive.safeRelativePath(relativePath) else {
            return nil
        }
        let base = folderURL(for: playlist)
        let url = parts.reduce(base) { $0.appendingPathComponent($1) }
        let basePath = base.standardizedFileURL.path
        let targetPath = url.standardizedFileURL.path
        guard targetPath == basePath || targetPath.hasPrefix(basePath + "/") else {
            return nil
        }
        return url
    }

    func importPack(from source: URL) throws -> Playlist {
        let accessing = source.startAccessingSecurityScopedResource()
        defer {
            if accessing {
                source.stopAccessingSecurityScopedResource()
            }
        }
        let playlist = try PlaylistPackImporter.importPack(from: source, library: self)
        lock.lock()
        defer { lock.unlock() }
        var updated = storedPlaylists
        updated.append(playlist)
        do {
            try saveLocked(updated)
        } catch {
            try? fileManager.removeItem(at: folderURL(for: playlist))
            throw error
        }
        return playlist
    }

    func importAudio(from source: URL) throws -> Playlist {
        let accessing = source.startAccessingSecurityScopedResource()
        defer {
            if accessing {
                source.stopAccessingSecurityScopedResource()
            }
        }
        let playlistID = UUID()
        let folderName = playlistID.uuidString.lowercased()
        let folder = playlistsDirectory.appendingPathComponent(folderName, isDirectory: true)
        let fileExtension = source.pathExtension.isEmpty ? "wav" : source.pathExtension
        let fileName = "audio.\(fileExtension)"
        let destination = folder.appendingPathComponent(fileName)
        let title = source.deletingPathExtension().lastPathComponent
        let song = PlaylistSong(
            id: UUID().uuidString.lowercased(),
            title: title,
            audio: fileName,
            tracks: [:],
            stems: [:],
            defaultMode: "",
            duration: nil,
            key: "",
            bpm: nil,
            chords: [],
            lyricsText: "",
            lyricLines: [],
            separationMode: "",
            practiceReady: false
        )
        let playlist = Playlist(
            id: playlistID,
            name: title,
            createdAt: Date(),
            folderName: folderName,
            songs: [song]
        )
        do {
            try fileManager.createDirectory(at: folder, withIntermediateDirectories: true)
            try fileManager.copyItem(at: source, to: destination)
        } catch {
            try? fileManager.removeItem(at: folder)
            throw error
        }
        lock.lock()
        defer { lock.unlock() }
        var updated = storedPlaylists
        updated.append(playlist)
        do {
            try saveLocked(updated)
        } catch {
            try? fileManager.removeItem(at: folder)
            throw error
        }
        return playlist
    }

    func removePlaylist(_ playlist: Playlist) throws {
        lock.lock()
        defer { lock.unlock() }
        let updated = storedPlaylists.filter { $0.id != playlist.id }
        try saveLocked(updated)
        try? fileManager.removeItem(at: folderURL(for: playlist))
    }

    @discardableResult
    func removeSong(_ song: PlaylistSong, from playlist: Playlist) throws -> Playlist? {
        lock.lock()
        defer { lock.unlock() }
        var updated = storedPlaylists
        guard let index = updated.firstIndex(where: { $0.id == playlist.id }) else {
            return nil
        }
        updated[index].songs.removeAll { $0.id == song.id }
        if updated[index].songs.isEmpty {
            let removed = updated.remove(at: index)
            try saveLocked(updated)
            try? fileManager.removeItem(at: folderURL(for: removed))
            return nil
        }
        try saveLocked(updated)
        return updated[index]
    }
}
