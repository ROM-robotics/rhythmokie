import SwiftUI

struct RootTabView: View {
    var body: some View {
        TabView {
            PlaylistsView()
                .tabItem {
                    Label("Playlists", systemImage: "music.note.list")
                }
            PlayerView()
                .tabItem {
                    Label("Player", systemImage: "play.circle")
                }
            ShareView()
                .tabItem {
                    Label("Share", systemImage: "wifi")
                }
            SettingsView()
                .tabItem {
                    Label("Settings", systemImage: "gearshape")
                }
        }
    }
}
