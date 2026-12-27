import Combine
import Foundation

@MainActor
final class AppModel: ObservableObject {
    let playback: PlaybackEngine
    let audioSession = AudioSessionController.shared
    let library: SongLibrary
    let shareReceiver: ShareReceiver

    private var cancellables = Set<AnyCancellable>()

    @Published var playlists: [Playlist] = []
    @Published var selectedPlaylistID: UUID?
    @Published var selectedSongID: String?
    @Published var activeMode: SongMode = .vocalOffRhythmOn
    @Published var activeStemName: String?
    @Published var statusMessage = "Ready"
    @Published var isBusy = false
    @Published var isSharingEnabled: Bool
    @Published var deviceName: String

    init(library: SongLibrary = SongLibrary()) {
        AudioSessionController.shared.configure()
        playback = PlaybackEngine()
        self.library = library
        let storedName = UserDefaults.standard.string(forKey: "deviceName")
        let resolvedName = (storedName?.isEmpty == false ? storedName : nil)
            ?? "Rhythmokie iPad"
        let storedSharing = UserDefaults.standard.object(
            forKey: "shareEnabled"
        ) as? Bool ?? true
        deviceName = resolvedName
        isSharingEnabled = storedSharing
        shareReceiver = ShareReceiver(deviceName: resolvedName)
        shareReceiver.startLocalNetworkPermissionProbe()

        playback.objectWillChange
            .sink { [weak self] _ in
                self?.objectWillChange.send()
            }
            .store(in: &cancellables)
        audioSession.objectWillChange
            .sink { [weak self] _ in
                self?.objectWillChange.send()
            }
            .store(in: &cancellables)
        shareReceiver.objectWillChange
            .sink { [weak self] _ in
                self?.objectWillChange.send()
            }
            .store(in: &cancellables)

        let songLibrary = self.library
        shareReceiver.onPackReceived = { [weak self] url, offer in
            // Called on the receiver's background connection thread.
            let result: Result<Playlist, Error>
            do {
                result = .success(try songLibrary.importPack(from: url))
            } catch {
                return .failure(error)
            }
            if case .success(let playlist) = result {
                Task { @MainActor in
                    guard let self else {
                        return
                    }
                    self.reloadPlaylists()
                    self.selectPlaylist(playlist, autoload: false)
                    self.statusMessage = "Installed shared playlist "
                        + "\(offer.playlist) (\(playlist.songs.count) songs)."
                }
            }
            return result.map { $0.songs.map(\.id) }
        }

        playlists = library.allPlaylists()
        selectedPlaylistID = playlists.first?.id
        selectedSongID = playlists.first?.songs.first?.id

        if isSharingEnabled {
            startSharing()
        }
        if let song = selectedSong, let playlist = selectedPlaylist {
            load(song, in: playlist, preferredMode: nil, autoplay: false)
        }
    }

    // MARK: - Selection

    var selectedPlaylist: Playlist? {
        guard let id = selectedPlaylistID else {
            return nil
        }
        return playlists.first { $0.id == id }
    }

    var selectedSong: PlaylistSong? {
        guard let playlist = selectedPlaylist, let id = selectedSongID else {
            return nil
        }
        return playlist.songs.first { $0.id == id }
    }

    func reloadPlaylists() {
        let currentPlaylistID = selectedPlaylistID
        let currentSongID = selectedSongID
        playlists = library.allPlaylists()
        if let currentPlaylistID,
           let playlist = playlists.first(where: { $0.id == currentPlaylistID }) {
            selectedPlaylistID = playlist.id
            if let currentSongID,
               playlist.songs.contains(where: { $0.id == currentSongID }) {
                selectedSongID = currentSongID
            } else {
                selectedSongID = playlist.songs.first?.id
            }
        } else {
            selectedPlaylistID = playlists.first?.id
            selectedSongID = playlists.first?.songs.first?.id
        }
    }

    func selectPlaylist(_ playlist: Playlist, autoload: Bool = true) {
        if let updated = playlists.first(where: { $0.id == playlist.id }) {
            selectedPlaylistID = updated.id
            selectedSongID = updated.songs.first?.id
            if autoload, let song = updated.songs.first {
                load(song, in: updated, preferredMode: nil, autoplay: false)
            }
        } else {
            selectedPlaylistID = playlist.id
            selectedSongID = playlist.songs.first?.id
            if autoload, let song = playlist.songs.first {
                load(song, in: playlist, preferredMode: nil, autoplay: false)
            }
        }
    }

    func selectSong(_ song: PlaylistSong, in playlist: Playlist) {
        selectedPlaylistID = playlist.id
        selectedSongID = song.id
        load(song, in: playlist, preferredMode: nil, autoplay: false)
    }

    // MARK: - Playback tracks and modes

    func availableModes(for song: PlaylistSong) -> [SongMode] {
        SongMode.allCases.filter { song.tracks[$0.rawValue] != nil }
    }

    func resolvedMode(for song: PlaylistSong, preferred: SongMode?) -> SongMode {
        if let preferred, song.tracks[preferred.rawValue] != nil {
            return preferred
        }
        if song.tracks[song.defaultMode] != nil,
           let mode = SongMode(rawValue: song.defaultMode) {
            return mode
        }
        if song.tracks[SongMode.vocalOffRhythmOn.rawValue] != nil {
            return .vocalOffRhythmOn
        }
        if let first = song.tracks.keys.sorted().first,
           let mode = SongMode(rawValue: first) {
            return mode
        }
        return .vocalOffRhythmOn
    }

    func relativePath(for song: PlaylistSong, mode: SongMode?) -> String {
        if let mode, let path = song.tracks[mode.rawValue] {
            return path
        }
        if let path = song.tracks[song.resolvedDefaultMode] {
            return path
        }
        return song.audio
    }

    private func resolvedURL(
        path: String,
        in playlist: Playlist
    ) throws -> URL {
        guard let url = library.url(for: path, in: playlist) else {
            throw PlaylistPackError.missingFile(path)
        }
        return url
    }

    private func load(
        _ song: PlaylistSong,
        in playlist: Playlist,
        preferredMode: SongMode?,
        autoplay: Bool,
        startAt: Double = 0
    ) {
        let mode = resolvedMode(for: song, preferred: preferredMode)
        let path = relativePath(for: song, mode: mode)
        do {
            let url = try resolvedURL(path: path, in: playlist)
            try playback.load(url: url, startAt: startAt, autoplay: autoplay)
            activeMode = mode
            activeStemName = nil
            statusMessage = "Loaded \(song.title) · \(mode.title)"
        } catch {
            statusMessage = "Cannot open audio: \(error.localizedDescription)"
        }
    }

    /// Switch pre-rendered practice tracks while keeping playback position and
    /// play/pause state (used by the Vocal / Rhythm mode toggles).
    func setMode(_ mode: SongMode) {
        guard let song = selectedSong, let playlist = selectedPlaylist else {
            statusMessage = "Choose a song in Playlists first."
            return
        }
        guard !song.tracks.isEmpty else {
            statusMessage = "This song only has the full mix."
            return
        }
        guard let path = song.tracks[mode.rawValue] else {
            statusMessage = "\(mode.title) is not included in this playlist pack."
            return
        }
        guard mode != activeMode || activeStemName != nil else {
            return
        }
        let position = playback.position
        let wasPlaying = playback.isPlaying
        do {
            let url = try resolvedURL(path: path, in: playlist)
            try playback.load(url: url, startAt: position, autoplay: wasPlaying)
            activeMode = mode
            activeStemName = nil
            statusMessage = "Mode: \(mode.title)"
        } catch {
            statusMessage = "Cannot switch mode: \(error.localizedDescription)"
        }
    }

    func auditionStem(_ name: String) {
        guard let song = selectedSong, let playlist = selectedPlaylist else {
            return
        }
        guard let path = song.stems[name] else {
            statusMessage = "Stem \(name) is not included in this playlist pack."
            return
        }
        if activeStemName == name {
            setMode(activeMode)
            return
        }
        let position = playback.position
        let wasPlaying = playback.isPlaying
        do {
            let url = try resolvedURL(path: path, in: playlist)
            try playback.load(url: url, startAt: position, autoplay: wasPlaying)
            activeStemName = name
            statusMessage = "Stem: \(name)"
        } catch {
            statusMessage = "Cannot play stem: \(error.localizedDescription)"
        }
    }

    // MARK: - Library import / delete

    func importAudio(from url: URL) {
        do {
            let playlist = try library.importAudio(from: url)
            reloadPlaylists()
            selectPlaylist(playlist)
            statusMessage = "Imported \(playlist.name) as a full-mix playlist."
        } catch {
            statusMessage = "Import failed: \(error.localizedDescription)"
        }
    }

    func importPack(from url: URL) {
        guard !isBusy else {
            return
        }
        isBusy = true
        statusMessage = "Importing playlist pack…"
        let songLibrary = library
        Task.detached(priority: .userInitiated) { [weak self] in
            let result: Result<Playlist, Error>
            do {
                result = .success(try songLibrary.importPack(from: url))
            } catch {
                result = .failure(error)
            }
            await MainActor.run {
                guard let self else {
                    return
                }
                self.isBusy = false
                switch result {
                case .success(let playlist):
                    self.reloadPlaylists()
                    self.selectPlaylist(playlist)
                    self.statusMessage = "Imported \(playlist.name) "
                        + "(\(playlist.songs.count) songs)."
                case .failure(let error):
                    self.statusMessage = "Import failed: \(error.localizedDescription)"
                }
            }
        }
    }

    func deletePlaylist(_ playlist: Playlist) {
        do {
            try library.removePlaylist(playlist)
            if selectedPlaylistID == playlist.id {
                playback.stop()
                selectedSongID = nil
            }
            reloadPlaylists()
            if let selected = selectedPlaylist, let song = selectedSong {
                load(song, in: selected, preferredMode: nil, autoplay: false)
            } else if playlists.isEmpty {
                playback.stop()
            }
            statusMessage = "Deleted \(playlist.name)"
        } catch {
            statusMessage = "Delete failed: \(error.localizedDescription)"
        }
    }

    func deleteSong(_ song: PlaylistSong, from playlist: Playlist) {
        do {
            _ = try library.removeSong(song, from: playlist)
            if selectedSongID == song.id {
                playback.stop()
                selectedSongID = nil
            }
            reloadPlaylists()
            if let selected = selectedPlaylist, let current = selectedSong {
                load(current, in: selected, preferredMode: nil, autoplay: false)
            } else if selectedSongID == nil {
                playback.stop()
            }
            statusMessage = "Deleted \(song.title)"
        } catch {
            statusMessage = "Delete failed: \(error.localizedDescription)"
        }
    }

    // MARK: - Sharing

    func startSharing() {
        do {
            try shareReceiver.start()
        } catch {
            isSharingEnabled = false
            UserDefaults.standard.set(false, forKey: "shareEnabled")
            statusMessage = "WiFi sharing unavailable: \(error.localizedDescription)"
        }
    }

    func setSharingEnabled(_ enabled: Bool) {
        isSharingEnabled = enabled
        UserDefaults.standard.set(enabled, forKey: "shareEnabled")
        if enabled {
            startSharing()
        } else {
            shareReceiver.stop()
        }
    }

    func saveDeviceName() {
        let trimmed = deviceName.trimmingCharacters(in: .whitespacesAndNewlines)
        let resolved = trimmed.isEmpty ? "Rhythmokie iPad" : trimmed
        deviceName = resolved
        UserDefaults.standard.set(resolved, forKey: "deviceName")
        shareReceiver.updateDeviceName(resolved)
    }
}
