import Foundation
import XCTest
@testable import RhythmokiePad

final class PlaylistPackTests: XCTestCase {
    func testStoredZipArchiveReadsEntriesAndExtracts() throws {
        let payload = Data("RIFF-fake-audio".utf8)
        let manifest = Data("{\"format\":\"rhythmokie-backup\"}".utf8)
        let archiveData = Self.makeStoredZip([
            "manifest.json": manifest,
            "songs/My Song/audio.wav": payload
        ])
        let archiveURL = FileManager.default.temporaryDirectory
            .appendingPathComponent("rkshare-test-\(UUID().uuidString).rkpack")
        try archiveData.write(to: archiveURL)
        defer {
            try? FileManager.default.removeItem(at: archiveURL)
        }

        let archive = try StoredZipArchive(url: archiveURL)
        defer { archive.close() }
        XCTAssertEqual(try archive.readEntry("manifest.json"), manifest)
        XCTAssertEqual(try archive.readEntry("songs/My Song/audio.wav"), payload)
        XCTAssertThrowsError(try archive.readEntry("missing.wav")) { error in
            guard let zipError = error as? ZipArchiveError,
                  case .entryNotFound(_) = zipError
            else {
                return XCTFail("Expected entryNotFound, got \(error)")
            }
        }

        let destination = FileManager.default.temporaryDirectory
            .appendingPathComponent("rkshare-extract-\(UUID().uuidString)")
        defer {
            try? FileManager.default.removeItem(at: destination)
        }
        try archive.extract(to: destination)
        let extracted = destination
            .appendingPathComponent("songs/My Song/audio.wav")
        XCTAssertEqual(try Data(contentsOf: extracted), payload)
    }

    func testStoredZipArchiveRejectsUnsafePaths() throws {
        XCTAssertThrowsError(try StoredZipArchive.safeRelativePath("../evil.mp3"))
        XCTAssertThrowsError(try StoredZipArchive.safeRelativePath("/absolute.mp3"))
        XCTAssertThrowsError(try StoredZipArchive.safeRelativePath("a\\b.mp3"))
        XCTAssertThrowsError(try StoredZipArchive.safeRelativePath(""))
        XCTAssertEqual(
            try StoredZipArchive.safeRelativePath("songs/My Song/lyrics.json"),
            ["songs", "My Song", "lyrics.json"]
        )
    }

    func testPlaylistPackParserBuildsPlayerPlaylist() throws {
        let manifest: [String: Any] = [
            "format": "rhythmokie-backup",
            "version": 1,
            "songs": [],
            "player": [
                "format": "rhythmokie-playlist",
                "version": 1,
                "playlist": [
                    "name": "Practice Pack",
                    "created_at": "2026-12-27T08:00:00Z"
                ],
                "songs": [
                    [
                        "id": "song-1",
                        "title": "My Song",
                        "audio": "songs/My Song/vocal_off_rhythm_on.wav",
                        "tracks": [
                            "vocal_on_rhythm_on": "songs/My Song/vocal_on_rhythm_on.wav",
                            "vocal_off_rhythm_on": "songs/My Song/vocal_off_rhythm_on.wav",
                            "vocal_on_rhythm_off": "songs/My Song/vocal_on_rhythm_off.wav",
                            "vocal_off_rhythm_off": "songs/My Song/vocal_off_rhythm_off.wav"
                        ],
                        "stems": [
                            "vocals": "songs/My Song/vocals.wav"
                        ],
                        "default_mode": "vocal_off_rhythm_on",
                        "duration": 12.5,
                        "key": "C Major",
                        "bpm": 120,
                        "chords": [
                            [
                                "start": 0,
                                "end": 1,
                                "label": "C",
                                "confidence": 0.9
                            ]
                        ],
                        "lyrics": [
                            "status": "linked",
                            "text": "Hello\nWorld",
                            "segments": [
                                ["start": 0, "end": 2, "text": "Hello"],
                                ["start": 2, "end": 4, "text": "World"]
                            ]
                        ],
                        "separation_mode": "spleeter-2stems",
                        "practice_ready": true
                    ]
                ]
            ]
        ]
        let data = try JSONSerialization.data(withJSONObject: manifest)
        let playlist = try PlaylistPackParser.parseManifest(
            data,
            folderName: "pack-folder",
            fallbackName: "Fallback"
        )
        XCTAssertEqual(playlist.name, "Practice Pack")
        XCTAssertEqual(playlist.folderName, "pack-folder")
        XCTAssertEqual(playlist.songs.count, 1)
        let song = try XCTUnwrap(playlist.songs.first)
        XCTAssertEqual(song.id, "song-1")
        XCTAssertEqual(song.title, "My Song")
        XCTAssertEqual(song.key, "C Major")
        XCTAssertEqual(song.bpm, 120)
        XCTAssertEqual(song.duration, 12.5)
        XCTAssertEqual(song.chords.map(\.label), ["C"])
        XCTAssertEqual(song.chords.first?.start, 0)
        XCTAssertEqual(song.chords.first?.end, 1)
        XCTAssertEqual(song.lyricLines.map(\.text), ["Hello", "World"])
        XCTAssertEqual(song.lyricsText, "Hello\nWorld")
        XCTAssertEqual(song.separationMode, "spleeter-2stems")
        XCTAssertTrue(song.practiceReady)
        XCTAssertEqual(song.resolvedDefaultMode, "vocal_off_rhythm_on")
        XCTAssertEqual(
            song.trackPath(for: .vocalOnRhythmOff),
            "songs/My Song/vocal_on_rhythm_off.wav"
        )
        XCTAssertEqual(song.tracks.count, 4)
        XCTAssertEqual(song.stems["vocals"], "songs/My Song/vocals.wav")
    }

    func testPlaylistPackParserRejectsMissingPlayerManifest() throws {
        let backupOnly = Data("{\"format\":\"rhythmokie-backup\",\"version\":1}".utf8)
        XCTAssertThrowsError(
            try PlaylistPackParser.parseManifest(
                backupOnly,
                folderName: "folder",
                fallbackName: "Backup"
            )
        ) { error in
            guard let packError = error as? PlaylistPackError,
                  case .notAPlayerPlaylist = packError
            else {
                return XCTFail("Expected notAPlayerPlaylist, got \(error)")
            }
        }
    }

    func testFullMixSongFallsBackToAudioPath() {
        let song = PlaylistSong(
            id: "raw",
            title: "Raw",
            audio: "audio.wav",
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
        XCTAssertFalse(song.hasSeparatedTracks)
        XCTAssertEqual(song.resolvedDefaultMode, "")
        XCTAssertEqual(song.trackPath(for: .vocalOffRhythmOn), "audio.wav")
    }

    func testSongModeMapping() {
        XCTAssertEqual(
            SongMode.mode(vocalOn: false, rhythmOn: true),
            .vocalOffRhythmOn
        )
        XCTAssertEqual(
            SongMode.mode(vocalOn: true, rhythmOn: true),
            .vocalOnRhythmOn
        )
        XCTAssertTrue(SongMode.vocalOnRhythmOff.vocalOn)
        XCTAssertFalse(SongMode.vocalOnRhythmOff.rhythmOn)
    }

    /// Builds a minimal stored (method 0) ZIP archive that matches the format
    /// the desktop Share tab writes. CRC fields are left zero because the
    /// stored-ZIP reader validates structure and sizes, not CRC.
    private static func makeStoredZip(_ entries: [String: Data]) -> Data {
        var archive = Data()
        var central = Data()
        for (name, payload) in entries {
            let nameData = Data(name.utf8)
            let localOffset = UInt32(archive.count)
            appendUInt32(&archive, 0x0403_4B50)
            appendUInt16(&archive, 20)
            appendUInt16(&archive, 0)
            appendUInt16(&archive, 0)
            appendUInt16(&archive, 0)
            appendUInt16(&archive, 0)
            appendUInt32(&archive, 0)
            appendUInt32(&archive, UInt32(payload.count))
            appendUInt32(&archive, UInt32(payload.count))
            appendUInt16(&archive, UInt16(nameData.count))
            appendUInt16(&archive, 0)
            archive.append(nameData)
            archive.append(payload)

            appendUInt32(&central, 0x0201_4B50)
            appendUInt16(&central, 20)
            appendUInt16(&central, 20)
            appendUInt16(&central, 0)
            appendUInt16(&central, 0)
            appendUInt16(&central, 0)
            appendUInt16(&central, 0)
            appendUInt32(&central, 0)
            appendUInt32(&central, UInt32(payload.count))
            appendUInt32(&central, UInt32(payload.count))
            appendUInt16(&central, UInt16(nameData.count))
            appendUInt16(&central, 0)
            appendUInt16(&central, 0)
            appendUInt16(&central, 0)
            appendUInt16(&central, 0)
            appendUInt32(&central, 0)
            appendUInt32(&central, localOffset)
            central.append(nameData)
        }
        let centralOffset = UInt32(archive.count)
        archive.append(central)
        appendUInt32(&archive, 0x0605_4B50)
        appendUInt16(&archive, 0)
        appendUInt16(&archive, 0)
        appendUInt16(&archive, UInt16(entries.count))
        appendUInt16(&archive, UInt16(entries.count))
        appendUInt32(&archive, UInt32(central.count))
        appendUInt32(&archive, centralOffset)
        appendUInt16(&archive, 0)
        return archive
    }

    private static func appendUInt16(_ data: inout Data, _ value: UInt16) {
        data.append(UInt8(value & 0xFF))
        data.append(UInt8((value >> 8) & 0xFF))
    }

    private static func appendUInt32(_ data: inout Data, _ value: UInt32) {
        data.append(UInt8(value & 0xFF))
        data.append(UInt8((value >> 8) & 0xFF))
        data.append(UInt8((value >> 16) & 0xFF))
        data.append(UInt8((value >> 24) & 0xFF))
    }
}
