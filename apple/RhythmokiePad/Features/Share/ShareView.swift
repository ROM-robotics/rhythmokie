import SwiftUI
import UniformTypeIdentifiers

struct ShareView: View {
    @EnvironmentObject private var appModel: AppModel
    @State private var showImporter = false

    private var packTypes: [UTType] {
        var types: [UTType] = [.zip]
        if let rkpack = UTType(filenameExtension: "rkpack") {
            types.append(rkpack)
        }
        return types
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Toggle(
                        "Receive playlists on WiFi",
                        isOn: Binding(
                            get: { appModel.isSharingEnabled },
                            set: { appModel.setSharingEnabled($0) }
                        )
                    )
                    LabeledContent(
                        "Status",
                        value: appModel.shareReceiver.isListening ? "ON" : "OFF"
                    )
                    LabeledContent(
                        "IP address",
                        value: appModel.shareReceiver.localAddress
                    )
                    if appModel.shareReceiver.isListening {
                        LabeledContent("TCP port", value: String(appModel.shareReceiver.port))
                        LabeledContent(
                            "UDP discovery",
                            value: String(appModel.shareReceiver.discoveryPort)
                        )
                        LabeledContent("Protocol", value: "RKSHARE/1")
                        LabeledContent(
                            "Receiver message",
                            value: appModel.shareReceiver.statusMessage
                        )
                    } else {
                        Text(appModel.shareReceiver.statusMessage)
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    }
                } header: {
                    Text("Receive from desktop")
                } footer: {
                    Text(
                        "Keep the desktop Rhythmokie app and this iPad on the same WiFi/subnet. "
                            + "The desktop Share tab discovers this device on the LAN and "
                            + "installs it as a playlist after the pack is verified (SHA-256). "
                            + "If the desktop cannot find this iPad, allow Rhythmokie in "
                            + "Settings → Privacy & Security → Local Network and disable "
                            + "Guest WiFi or router AP/client isolation."
                    )
                }

                Section("Device name") {
                    TextField("Rhythmokie iPad", text: $appModel.deviceName)
                        .textInputAutocapitalization(.words)
                    Button("Save device name") {
                        appModel.saveDeviceName()
                    }
                }

                Section("Import from Files") {
                    Button {
                        showImporter = true
                    } label: {
                        Label(
                            "Import .rkpack / ZIP playlist pack",
                            systemImage: "shippingbox.and.arrow.backward"
                        )
                    }
                    .disabled(appModel.isBusy)
                    if appModel.isBusy {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("Importing…")
                        }
                    }
                }

                Section("Installed") {
                    LabeledContent("Playlists", value: String(appModel.playlists.count))
                    LabeledContent(
                        "Songs",
                        value: String(appModel.playlists.reduce(0) { $0 + $1.songs.count })
                    )
                    LabeledContent(
                        "Received this session",
                        value: String(appModel.shareReceiver.receivedCount)
                    )
                    Text(appModel.statusMessage)
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Share")
            .fileImporter(
                isPresented: $showImporter,
                allowedContentTypes: packTypes
            ) { result in
                switch result {
                case .success(let url):
                    appModel.importPack(from: url)
                case .failure(let error):
                    appModel.statusMessage = "Import failed: \(error.localizedDescription)"
                }
            }
        }
    }
}
