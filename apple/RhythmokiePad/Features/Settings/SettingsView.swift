import SwiftUI

struct SettingsView: View {
    @EnvironmentObject private var appModel: AppModel

    var body: some View {
        NavigationStack {
            Form {
                Section("Audio Output") {
                    LabeledContent(
                        "Current route",
                        value: appModel.audioSession.routeDescription
                    )
                    HStack {
                        Text("Output route")
                        Spacer()
                        RoutePickerView()
                            .frame(width: 44, height: 44)
                    }
                    HStack {
                        Image(systemName: "speaker.wave.2.fill")
                        Slider(
                            value: Binding(
                                get: { appModel.playback.volume },
                                set: { appModel.playback.volume = $0 }
                            ),
                            in: 0...1
                        )
                        Image(systemName: "speaker.wave.3.fill")
                    }
                    if let error = appModel.audioSession.errorMessage {
                        Text(error)
                            .font(.footnote)
                            .foregroundStyle(.red)
                    }
                }

                Section {
                    HStack(spacing: 12) {
                        ForEach(BeepChannel.allCases, id: \.rawValue) { channel in
                            Button(channel.rawValue.capitalized) {
                                appModel.playback.playBeep(channel: channel)
                            }
                            .buttonStyle(.bordered)
                        }
                    }
                    Text(
                        "Plays a short 880 Hz test tone on the selected channel to check "
                            + "left/right routing. Volume follows the slider above."
                    )
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                    if let error = appModel.playback.audioError {
                        Text(error)
                            .font(.footnote)
                            .foregroundStyle(.red)
                    }
                } header: {
                    Text("Channel test")
                }

                Section("About") {
                    LabeledContent("App", value: "Rhythmokie Player")
                    LabeledContent("Version", value: appVersion)
                    Text(
                        "Model-free iPad player. Songs are separated, analysed and prepared "
                            + "on the desktop Rhythmokie app, then shared over the local WiFi "
                            + "as playlist packs. This iPad app only plays the pre-rendered "
                            + "tracks, stems, lyrics and chords — no separation models or "
                            + "downloader run on-device."
                    )
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                    Text("Created by Rom Robotics.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Settings")
        }
    }

    private var appVersion: String {
        let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String
            ?? "0.1.0"
        let build = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "1"
        return "\(version) (\(build))"
    }
}
