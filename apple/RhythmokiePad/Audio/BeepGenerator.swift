import AVFoundation
import Foundation

enum BeepChannel: String, CaseIterable {
    case left
    case right
    case both
}

enum BeepGenerator {
    static let defaultFrequency = 880.0
    static let defaultDuration = 0.32

    static func makeBuffer(
        channel: BeepChannel,
        format: AVAudioFormat,
        level: Float = 0.4,
        frequency: Double = defaultFrequency,
        duration: Double = defaultDuration
    ) -> AVAudioPCMBuffer? {
        guard format.commonFormat == .pcmFormatFloat32 else {
            return nil
        }
        let sampleRate = format.sampleRate
        let channelCount = Int(format.channelCount)
        guard sampleRate > 0, channelCount > 0 else {
            return nil
        }
        let frameCount = AVAudioFrameCount(
            max(1, Int(sampleRate * max(0.01, duration)))
        )
        guard let buffer = AVAudioPCMBuffer(
            pcmFormat: format,
            frameCapacity: frameCount
        ) else {
            return nil
        }
        buffer.frameLength = frameCount
        guard let channels = buffer.floatChannelData else {
            return nil
        }

        let gain = max(0, min(1, level))
        let fadeFrames = min(
            Int(frameCount) / 2,
            max(1, Int(sampleRate * 0.010))
        )
        for frame in 0..<Int(frameCount) {
            let time = Double(frame) / sampleRate
            var value = Float(
                sin(2.0 * Double.pi * frequency * time)
            ) * gain
            if frame < fadeFrames {
                value *= Float(frame) / Float(fadeFrames)
            }
            let tail = Int(frameCount) - 1 - frame
            if tail < fadeFrames {
                value *= Float(tail) / Float(fadeFrames)
            }
            for channelIndex in 0..<channelCount {
                let enabled: Bool
                if channelCount == 1 || channel == .both {
                    enabled = true
                } else if channel == .left {
                    enabled = channelIndex == 0
                } else {
                    enabled = channelIndex == 1
                }
                channels[channelIndex][frame] = enabled ? value : 0
            }
        }
        return buffer
    }
}
