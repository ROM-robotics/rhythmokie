import SwiftUI
import UniformTypeIdentifiers

struct PlaylistsView: View {
    @EnvironmentObject private var appModel: AppModel
    @State private var showPackImporter = false
    @State private var showAudioImporter = false

    private var packTypes: [UTType] {
        var types: [UTType] = [.zip]
        if let rkpack = UTType(filenameExtension: "rkpack") {
            types.append(rkpack)
        }
        return types
    }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    statusRow
                }
                if appModel.playlists.isEmpty {
                    Section {
                        ContentUnavailableView {
                            Label("No playlists yet", systemImage: "music.note.list")
                        } description: {
                            Text(
                                "Send a playlist pack from the desktop Share tab "
                                    + "or import a .rkpack / ZIP file from Files."
                            )
                        } actions: {
                            Button("Import playlist pack…") {
                                showPackImporter = true
                            }
                            Button("Import audio file…") {
                                showAudioImporter = true
                            }
                        }
                    }
                } else {
                    ForEach(appModel.playlists) { playlist in
                        playlistSection(playlist)
                    }
                }
            }
            .navigationTitle("Playlists")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Button {
                            showPackImporter = true
                        } label: {
                            Label("Import playlist pack (.rkpack / ZIP)", systemImage: "shippingbox")
                        }
                        Button {
                            showAudioImporter = true
                        } label: {
                            Label("Import raw audio file", systemImage: "waveform")
                        }
                    } label: {
                        Label("Import", systemImage: "plus")
                    }
                    .disabled(appModel.isBusy)
                }
            }
            .fileImporter(
                isPresented: $showPackImporter,
                allowedContentTypes: packTypes
            ) { result in
                switch result {
                case .success(let url):
                    appModel.importPack(from: url)
                case .failure(let error):
                    appModel.statusMessage = "Import failed: \(error.localizedDescription)"
                }
            }
            .fileImporter(
                isPresented: $showAudioImporter,
                allowedContentTypes: [.audio]
            ) { result in
                switch result {
                case .success(let url):
                    appModel.importAudio(from: url)
                case .failure(let error):
                    appModel.statusMessage = "Import failed: \(error.localizedDescription)"
                }
            }
        }
    }

    private var statusRow: some View {
        HStack(spacing: 8) {
            if appModel.isBusy {
                ProgressView()
            }
            Text(appModel.statusMessage)
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
    }

    private func playlistSection(_ playlist: Playlist) -> some View {
        Section {
            ForEach(playlist.songs) { song in
                songRow(song, playlist: playlist)
            }
            .onDelete { offsets in
                for index in offsets {
                    guard playlist.songs.indices.contains(index) else {
                        continue
                    }
                    appModel.deleteSong(playlist.songs[index], from: playlist)
                }
            }
        } header: {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text(playlist.name)
                    Text(
                        "\(playlist.songs.count) songs · "
                            + playlist.createdAt.formatted(date: .abbreviated, time: .omitted)
                    )
                    .font(.caption)
                    .foregroundStyle(.secondary)
                }
                Spacer()
                Button(role: .destructive) {
                    appModel.deletePlaylist(playlist)
                } label: {
                    Image(systemName: "trash")
                }
                .buttonStyle(.borderless)
                .accessibilityLabel("Delete \(playlist.name)")
            }
        }
    }

    private func songRow(_ song: PlaylistSong, playlist: Playlist) -> some View {
        Button {
            appModel.selectSong(song, in: playlist)
        } label: {
            HStack(alignment: .top, spacing: 10) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(song.title)
                        .font(.headline)
                        .foregroundStyle(.primary)
                    HStack(spacing: 8) {
                        if !song.key.isEmpty {
                            Text(song.key)
                        }
                        if let bpm = song.bpm {
                            Text("\(Int(bpm.rounded())) BPM")
                        }
                        if let duration = song.duration {
                            Text(formatDuration(duration))
                        }
                    }
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    HStack(spacing: 6) {
                        badge(
                            song.hasSeparatedTracks ? "Practice pack" : "Full mix",
                            color: song.hasSeparatedTracks ? .green : .orange
                        )
                        if !song.lyricsText.isEmpty {
                            badge("Lyrics", color: .blue)
                        }
                        if !song.chords.isEmpty {
                            badge("Chords", color: .purple)
                        }
                    }
                }
                Spacer()
                if appModel.selectedSongID == song.id {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundStyle(Color.accentColor)
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private func badge(_ label: String, color: Color) -> some View {
        Text(label)
            .font(.caption2)
            .padding(.horizontal, 6)
            .padding(.vertical, 2)
            .background(color.opacity(0.15), in: Capsule())
            .foregroundStyle(color)
    }

    private func formatDuration(_ seconds: Double) -> String {
        let total = max(0, Int(seconds.rounded()))
        return String(format: "%d:%02d", total / 60, total % 60)
    }
}
