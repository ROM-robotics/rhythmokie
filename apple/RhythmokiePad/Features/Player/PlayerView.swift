import SwiftUI

struct PlayerView: View {
    @EnvironmentObject private var appModel: AppModel

    var body: some View {
        NavigationStack {
            Form {
                if let song = appModel.selectedSong,
                   let playlist = appModel.selectedPlaylist {
                    nowPlayingSection(song: song, playlist: playlist)
                    playbackSection
                    if song.hasSeparatedTracks {
                        modeSection(song: song)
                    }
                    if !song.stems.isEmpty {
                        stemsSection(song: song)
                    }
                    if !song.key.isEmpty || !song.chords.isEmpty {
                        chordSection(song: song)
                    }
                    lyricsSection(song: song)
                    if let error = appModel.playback.audioError {
                        Section("Audio") {
                            Text(error)
                                .foregroundStyle(.red)
                        }
                    }
                } else {
                    Section {
                        ContentUnavailableView {
                            Label("Nothing selected", systemImage: "music.note")
                        } description: {
                            Text("Choose a song from Playlists or receive a pack on the Share tab.")
                        }
                    }
                }
            }
            .navigationTitle("Player")
        }
    }

    private func nowPlayingSection(
        song: PlaylistSong,
        playlist: Playlist
    ) -> some View {
        Section("Now playing") {
            LabeledContent("Title", value: song.title)
            LabeledContent("Playlist", value: playlist.name)
            if !song.separationMode.isEmpty {
                LabeledContent("Prepared on desktop", value: song.separationMode)
            }
            if let stem = appModel.activeStemName {
                LabeledContent("Playing source", value: "Stem: \(stem)")
            } else if song.hasSeparatedTracks {
                LabeledContent("Playing source", value: appModel.activeMode.title)
            }
        }
    }

    private var playbackSection: some View {
        Section("Playback") {
            HStack(spacing: 16) {
                Button {
                    if appModel.playback.isPlaying {
                        appModel.playback.pause()
                    } else {
                        appModel.playback.play()
                    }
                } label: {
                    Label(
                        appModel.playback.isPlaying ? "Pause" : "Play",
                        systemImage: appModel.playback.isPlaying
                            ? "pause.fill"
                            : "play.fill"
                    )
                }
                Button {
                    appModel.playback.stop()
                } label: {
                    Label("Stop", systemImage: "stop.fill")
                }
            }
            .buttonStyle(.bordered)

            Slider(
                value: Binding(
                    get: { appModel.playback.position },
                    set: { appModel.playback.seek(to: $0) }
                ),
                in: 0...max(appModel.playback.duration, 0.01)
            )
            .disabled(appModel.playback.duration <= 0)

            HStack {
                Text(timeString(appModel.playback.position))
                Spacer()
                Text(timeString(appModel.playback.duration))
            }
            .font(.caption.monospacedDigit())
            .foregroundStyle(.secondary)
        }
    }

    private func modeSection(song: PlaylistSong) -> some View {
        let vocalTarget = SongMode.mode(
            vocalOn: !appModel.activeMode.vocalOn,
            rhythmOn: appModel.activeMode.rhythmOn
        )
        let rhythmTarget = SongMode.mode(
            vocalOn: appModel.activeMode.vocalOn,
            rhythmOn: !appModel.activeMode.rhythmOn
        )
        let available = Set(appModel.availableModes(for: song))
        return Section {
            HStack(spacing: 12) {
                modeToggle(
                    title: "Vocals",
                    isOn: appModel.activeMode.vocalOn,
                    target: vocalTarget,
                    enabled: available.contains(vocalTarget)
                        || vocalTarget == appModel.activeMode
                )
                modeToggle(
                    title: "Rhythm",
                    isOn: appModel.activeMode.rhythmOn,
                    target: rhythmTarget,
                    enabled: available.contains(rhythmTarget)
                        || rhythmTarget == appModel.activeMode
                )
            }
            Text(
                "Pre-rendered tracks in this pack switch without moving the playhead "
                    + "or pausing playback."
            )
            .font(.caption)
            .foregroundStyle(.secondary)
        } header: {
            Text("Practice mode")
        }
    }

    private func modeToggle(
        title: String,
        isOn: Bool,
        target: SongMode,
        enabled: Bool
    ) -> some View {
        Button {
            appModel.setMode(target)
        } label: {
            Label(
                title,
                systemImage: isOn ? "checkmark.circle.fill" : "circle"
            )
            .frame(maxWidth: .infinity)
        }
        .buttonStyle(.bordered)
        .tint(isOn ? Color.accentColor : Color.secondary)
        .disabled(!enabled)
    }

    private func stemsSection(song: PlaylistSong) -> some View {
        Section("Stems") {
            ForEach(song.stems.keys.sorted(), id: \.self) { name in
                HStack {
                    Text(name)
                    Spacer()
                    Button(appModel.activeStemName == name ? "Playing" : "Audition") {
                        appModel.auditionStem(name)
                    }
                    .buttonStyle(.bordered)
                }
            }
            if appModel.activeStemName != nil {
                Button("Return to practice track") {
                    appModel.setMode(appModel.activeMode)
                }
            }
        }
    }

    private func chordSection(song: PlaylistSong) -> some View {
        Section("Chords") {
            HStack {
                if !song.key.isEmpty {
                    Label(song.key, systemImage: "music.quarternote.3")
                }
                Spacer()
                if let bpm = song.bpm {
                    Text("\(Int(bpm.rounded())) BPM")
                }
            }
            .font(.subheadline.weight(.semibold))

            if !song.chords.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 10) {
                        ForEach(song.chords) { chord in
                            let current = isCurrentChord(chord)
                            VStack(spacing: 2) {
                                Text(chord.label)
                                    .font(.headline)
                                Text(timeString(chord.start))
                                    .font(.caption2.monospacedDigit())
                            }
                            .padding(.horizontal, 12)
                            .padding(.vertical, 6)
                            .background(
                                current
                                    ? Color.accentColor.opacity(0.22)
                                    : Color.secondary.opacity(0.10),
                                in: RoundedRectangle(cornerRadius: 10)
                            )
                            .overlay(
                                RoundedRectangle(cornerRadius: 10)
                                    .stroke(
                                        current ? Color.accentColor : Color.clear,
                                        lineWidth: 1.5
                                    )
                            )
                        }
                    }
                    .padding(.vertical, 2)
                }
            }
        }
    }

    private func lyricsSection(song: PlaylistSong) -> some View {
        Section("Lyrics") {
            if song.lyricLines.isEmpty {
                Text(
                    song.lyricsText.isEmpty
                        ? "No lyrics in this playlist pack."
                        : song.lyricsText
                )
                .foregroundStyle(
                    song.lyricsText.isEmpty ? Color.secondary : Color.primary
                )
            } else {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 10) {
                        ForEach(song.lyricLines) { line in
                            let current = isCurrentLine(line, song: song)
                            VStack(alignment: .leading, spacing: 2) {
                                if !line.chords.isEmpty {
                                    Text(line.chords.joined(separator: "  "))
                                        .font(.caption.weight(.semibold))
                                        .foregroundStyle(.secondary)
                                }
                                Text(line.text)
                                    .font(.body)
                                    .fontWeight(current ? .bold : .regular)
                                    .foregroundStyle(
                                        current ? Color.accentColor : Color.primary
                                    )
                                if let start = line.start {
                                    Text(timeString(start))
                                        .font(.caption2.monospacedDigit())
                                        .foregroundStyle(.secondary)
                                }
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                    .padding(.vertical, 4)
                }
                .frame(minHeight: 120, maxHeight: 320)
            }
        }
    }

    private func isCurrentChord(_ chord: ChordEvent) -> Bool {
        let position = appModel.playback.position
        return chord.start <= position && position < chord.end
    }

    private func isCurrentLine(
        _ line: LyricLine,
        song: PlaylistSong
    ) -> Bool {
        let position = appModel.playback.position
        guard let start = line.start else {
            return false
        }
        if let end = line.end {
            return start <= position && position < end
        }
        let nextStart = song.lyricLines
            .compactMap(\.start)
            .first { $0 > start }
        let end = nextStart ?? start + 6
        return start <= position && position < end
    }

    private func timeString(_ seconds: Double) -> String {
        let total = max(0, Int(seconds.rounded(.down)))
        return String(format: "%d:%02d", total / 60, total % 60)
    }
}
