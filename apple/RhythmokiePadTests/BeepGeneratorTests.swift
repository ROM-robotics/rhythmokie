import AVFoundation
import XCTest
@testable import RhythmokiePad

final class BeepGeneratorTests: XCTestCase {
    func testLeftChannelBeepKeepsRightSilent() throws {
        let format = AVAudioFormat(
            standardFormatWithSampleRate: 44_100,
            channels: 2
        )!
        let buffer = try XCTUnwrap(
            BeepGenerator.makeBuffer(
                channel: .left,
                format: format,
                level: 0.4,
                duration: 0.1
            )
        )
        let channels = try XCTUnwrap(buffer.floatChannelData)
        let frames = Int(buffer.frameLength)
        XCTAssertGreaterThan(frames, 0)
        var leftPeak: Float = 0
        var rightPeak: Float = 0
        for frame in 0..<frames {
            leftPeak = max(leftPeak, abs(channels[0][frame]))
            rightPeak = max(rightPeak, abs(channels[1][frame]))
        }
        XCTAssertGreaterThan(leftPeak, 0.1)
        XCTAssertEqual(rightPeak, 0, accuracy: 0.0001)
    }

    func testRightChannelBeepKeepsLeftSilent() throws {
        let format = AVAudioFormat(
            standardFormatWithSampleRate: 48_000,
            channels: 2
        )!
        let buffer = try XCTUnwrap(
            BeepGenerator.makeBuffer(
                channel: .right,
                format: format,
                level: 0.4,
                duration: 0.1
            )
        )
        let channels = try XCTUnwrap(buffer.floatChannelData)
        let frames = Int(buffer.frameLength)
        var leftPeak: Float = 0
        var rightPeak: Float = 0
        for frame in 0..<frames {
            leftPeak = max(leftPeak, abs(channels[0][frame]))
            rightPeak = max(rightPeak, abs(channels[1][frame]))
        }
        XCTAssertEqual(leftPeak, 0, accuracy: 0.0001)
        XCTAssertGreaterThan(rightPeak, 0.1)
    }
}
