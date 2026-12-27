import AVFoundation
import Combine
import Foundation

final class AudioSessionController: ObservableObject {
    static let shared = AudioSessionController()

    @Published private(set) var routeDescription = "Built-in output"
    @Published var errorMessage: String?

    private var configured = false
    private var observers: [NSObjectProtocol] = []

    private init() {}

    deinit {
        for observer in observers {
            NotificationCenter.default.removeObserver(observer)
        }
    }

    func configure() {
        guard !configured else {
            return
        }
        configured = true
        let session = AVAudioSession.sharedInstance()
        do {
            try session.setCategory(
                .playback,
                mode: .default,
                options: [.allowBluetoothA2DP]
            )
            try session.setActive(true)
            updateRoute()
            observers.append(
                NotificationCenter.default.addObserver(
                    forName: AVAudioSession.routeChangeNotification,
                    object: nil,
                    queue: .main
                ) { [weak self] _ in
                    self?.updateRoute()
                }
            )
            observers.append(
                NotificationCenter.default.addObserver(
                    forName: AVAudioSession.interruptionNotification,
                    object: nil,
                    queue: .main
                ) { [weak self] notification in
                    self?.handleInterruption(notification)
                }
            )
        } catch {
            errorMessage = "Audio session error: \(error.localizedDescription)"
        }
    }

    func activate() {
        do {
            try AVAudioSession.sharedInstance().setActive(true)
        } catch {
            errorMessage = "Audio session error: \(error.localizedDescription)"
        }
    }

    func updateRoute() {
        let outputs = AVAudioSession.sharedInstance().currentRoute.outputs
        if outputs.isEmpty {
            routeDescription = "No output route"
        } else {
            routeDescription = outputs.map(\.portName).joined(separator: ", ")
        }
    }

    private func handleInterruption(_ notification: Notification) {
        guard let rawType = notification.userInfo?[
            AVAudioSessionInterruptionTypeKey
        ] as? UInt,
            let type = AVAudioSession.InterruptionType(rawValue: rawType)
        else {
            return
        }
        if type == .ended {
            activate()
            updateRoute()
        }
    }
}
