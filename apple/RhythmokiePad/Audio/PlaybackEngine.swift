import AVFoundation
import Combine
import Foundation

@MainActor
final class PlaybackEngine: ObservableObject {
    @Published var isPlaying = false
    @Published var duration: Double = 0
    @Published var position: Double = 0
    @Published var audioError: String?
    @Published var volume: Double = 0.8 {
        didSet {
            player.volume = Float(volume)
            beepPlayer.volume = Float(volume)
        }
    }

    private let engine: AVAudioEngine
    private let player = AVAudioPlayerNode()
    private let beepPlayer = AVAudioPlayerNode()
    private let outputFormat: AVAudioFormat
    private var audioFile: AVAudioFile?
    private var startFrame: AVAudioFramePosition = 0
    private var isScheduled = false
    private var positionTimer: Timer?

    init() {
        AudioSessionController.shared.configure()
        let engine = AVAudioEngine()
        self.engine = engine
        let hardwareFormat = engine.mainMixerNode.outputFormat(forBus: 0)
        if hardwareFormat.sampleRate > 0, hardwareFormat.channelCount > 0 {
            outputFormat = hardwareFormat
        } else {
            outputFormat = AVAudioFormat(
                standardFormatWithSampleRate: 44_100,
                channels: 2
            )!
        }
        engine.attach(player)
        engine.attach(beepPlayer)
        engine.connect(player, to: engine.mainMixerNode, format: outputFormat)
        engine.connect(
            beepPlayer,
            to: engine.mainMixerNode,
            format: outputFormat
        )
        player.volume = Float(volume)
        beepPlayer.volume = Float(volume)
    }

    /// Load a track. When ``startAt``/``autoplay`` are supplied the current
    /// position and play state are preserved, which lets the player switch
    /// between pre-rendered Vocal/Rhythm tracks without losing its place.
    func load(
        url: URL,
        startAt: Double = 0,
        autoplay: Bool = false
    ) throws {
        let file: AVAudioFile
        do {
            file = try AVAudioFile(forReading: url)
        } catch {
            audioError = "Cannot open audio: \(error.localizedDescription)"
            throw error
        }
        player.stop()
        beepPlayer.stop()
        isPlaying = false
        stopTimer()
        if engine.isRunning {
            engine.stop()
        }
        // The mixer converts the file's processing format to the current
        // hardware format, so 48 kHz and 44.1 kHz songs both play correctly.
        engine.disconnectNodeOutput(player)
        engine.connect(
            player,
            to: engine.mainMixerNode,
            format: file.processingFormat
        )
        audioFile = file
        let sampleRate = file.fileFormat.sampleRate > 0
            ? file.fileFormat.sampleRate
            : 44_100
        duration = Double(file.length) / sampleRate
        position = max(0, min(startAt, duration))
        startFrame = 0
        isScheduled = false
        audioError = nil
        if autoplay {
            play()
        }
    }

    func play() {
        guard audioFile != nil else {
            audioError = "Import and select a song first."
            return
        }
        do {
            try ensureEngineRunning()
        } catch {
            audioError = "Playback failed: \(error.localizedDescription)"
            return
        }
        if !isScheduled {
            if position >= duration - 0.01 {
                position = 0
            }
            schedule(from: position)
        }
        guard isScheduled else {
            return
        }
        if !player.isPlaying {
            player.play()
            isPlaying = true
            startTimer()
        }
        audioError = nil
    }

    func pause() {
        guard isPlaying else {
            return
        }
        updatePosition()
        player.pause()
        isPlaying = false
        stopTimer()
    }

    func stop() {
        player.stop()
        beepPlayer.stop()
        isPlaying = false
        isScheduled = false
        startFrame = 0
        position = 0
        stopTimer()
    }

    func seek(to seconds: Double) {
        let target = max(0, min(seconds, duration))
        let wasPlaying = isPlaying
        player.stop()
        stopTimer()
        isPlaying = false
        position = target
        isScheduled = false
        if wasPlaying {
            play()
        }
    }

    func playBeep(channel: BeepChannel) {
        do {
            try ensureEngineRunning()
        } catch {
            audioError = "Beep failed: \(error.localizedDescription)"
            return
        }
        let level = Float(max(0, min(1, volume))) * 0.4
        if level <= 0.001 {
            audioError = "Beep is silent: volume is 0%."
            return
        }
        guard let buffer = BeepGenerator.makeBuffer(
            channel: channel,
            format: outputFormat,
            level: level
        ) else {
            audioError = "Beep failed: unsupported audio format."
            return
        }
        beepPlayer.stop()
        beepPlayer.volume = Float(volume)
        beepPlayer.scheduleBuffer(
            buffer,
            at: nil,
            options: .interrupts,
            completionHandler: nil
        )
        beepPlayer.play()
        audioError = nil
    }

    private func ensureEngineRunning() throws {
        AudioSessionController.shared.activate()
        if !engine.isRunning {
            engine.prepare()
            try engine.start()
        }
    }

    private func schedule(from seconds: Double) {
        guard let file = audioFile else {
            return
        }
        let sampleRate = file.fileFormat.sampleRate > 0
            ? file.fileFormat.sampleRate
            : 44_100
        let requested = AVAudioFramePosition(max(0, seconds) * sampleRate)
        let frame = min(max(0, requested), file.length)
        let remaining = file.length - frame
        player.stop()
        startFrame = frame
        guard remaining > 0 else {
            isScheduled = false
            return
        }
        player.scheduleSegment(
            file,
            startingFrame: frame,
            frameCount: AVAudioFrameCount(remaining),
            at: nil
        )
        isScheduled = true
    }

    private func startTimer() {
        stopTimer()
        positionTimer = Timer.scheduledTimer(
            withTimeInterval: 0.1,
            repeats: true
        ) { [weak self] _ in
            Task { @MainActor in
                self?.updatePosition()
            }
        }
    }

    private func stopTimer() {
        positionTimer?.invalidate()
        positionTimer = nil
    }

    private func updatePosition() {
        guard isPlaying, let file = audioFile else {
            return
        }
        guard let nodeTime = player.lastRenderTime,
              nodeTime.isSampleTimeValid,
              let playerTime = player.playerTime(forNodeTime: nodeTime)
        else {
            return
        }
        let sampleRate = file.fileFormat.sampleRate > 0
            ? file.fileFormat.sampleRate
            : 44_100
        let startSeconds = Double(startFrame) / sampleRate
        let elapsed = Double(playerTime.sampleTime)
            / max(1, playerTime.sampleRate)
        position = min(
            max(0, startSeconds + max(0, elapsed)),
            duration
        )
        if position >= duration - 0.01 {
            stop()
        }
    }
}
