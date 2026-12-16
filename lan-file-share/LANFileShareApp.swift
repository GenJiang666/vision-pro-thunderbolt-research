import AppKit
import SwiftUI
import UniformTypeIdentifiers

private let ink = Color(red: 0.10, green: 0.16, blue: 0.26)
private let accent = Color(red: 0.18, green: 0.39, blue: 0.84)

struct ShareWindow: View {
    @ObservedObject var model: ShareModel
    @State private var dragging = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                HStack(spacing: 12) {
                    Image(systemName: "folder.badge.person.crop")
                        .font(.system(size: 26, weight: .medium)).foregroundStyle(accent)
                    VStack(alignment: .leading, spacing: 4) {
                        Text("LAN File Share").font(.system(size: 21, weight: .semibold))
                        Text("Share files directly with devices on your network.")
                            .font(.system(size: 12)).foregroundStyle(.secondary)
                    }
                    Spacer()
                    HStack(spacing: 6) {
                        Circle().fill(model.running ? Color.green : Color.gray.opacity(0.5)).frame(width: 6, height: 6)
                        Text(model.status).font(.system(size: 11, weight: .medium))
                    }
                    .padding(.horizontal, 11).padding(.vertical, 7)
                    .background(model.running ? Color.green.opacity(0.08) : Color.gray.opacity(0.07), in: Capsule())
                }

                VStack(spacing: 12) {
                    Image(systemName: model.folder == nil ? "folder.badge.plus" : "folder.fill")
                        .font(.system(size: 43, weight: .light)).foregroundStyle(accent.opacity(0.8))
                    Text(model.folder?.lastPathComponent ?? "Drop a folder here")
                        .font(.system(size: 21, weight: .semibold)).lineLimit(1).truncationMode(.middle)
                    Text(model.folder?.path ?? "Browse and download its files from any nearby browser.")
                        .font(.system(size: 12)).foregroundStyle(.secondary).lineLimit(1)
                        .truncationMode(.middle).textSelection(.enabled)
                    HStack(spacing: 10) {
                        Button(model.folder == nil ? "Choose folder..." : "Change folder...", action: model.chooseFolder)
                            .buttonStyle(.borderedProminent).tint(accent).controlSize(.large)
                        if model.folder != nil {
                            if model.running || model.starting {
                                Button("Stop sharing", action: model.stop).buttonStyle(.bordered).controlSize(.large)
                            } else {
                                Button("Start sharing", action: model.restart).buttonStyle(.bordered).controlSize(.large)
                            }
                        }
                    }.padding(.top, 3)
                }
                .padding(28).frame(maxWidth: .infinity).frame(minHeight: 210)
                .background(dragging ? accent.opacity(0.09) : Color.white, in: RoundedRectangle(cornerRadius: 16))
                .overlay(RoundedRectangle(cornerRadius: 16).strokeBorder(dragging ? accent : Color(red: 0.76, green: 0.81, blue: 0.90), style: StrokeStyle(lineWidth: dragging ? 2 : 1, dash: [7, 5])))
                .onDrop(of: [UTType.fileURL.identifier], isTargeted: $dragging, perform: model.acceptDrop)

                if let error = model.error {
                    Label(error, systemImage: "exclamationmark.circle")
                        .font(.system(size: 12)).foregroundStyle(.red)
                        .padding(12).frame(maxWidth: .infinity, alignment: .leading)
                        .background(Color.red.opacity(0.04), in: RoundedRectangle(cornerRadius: 9))
                }

                VStack(alignment: .leading, spacing: 14) {
                    HStack {
                        Text("Share links").font(.system(size: 13, weight: .semibold))
                        Spacer()
                        if model.running {
                            Button(action: model.openLocal) { Label("Preview locally", systemImage: "arrow.up.right.square") }
                                .buttonStyle(.plain).font(.system(size: 11)).foregroundStyle(accent)
                        }
                    }
                    if model.starting {
                        HStack(spacing: 10) { ProgressView().controlSize(.small); Text("Preparing share links...").font(.system(size: 12)).foregroundStyle(.secondary) }
                            .frame(height: 70)
                    } else if model.endpoints.isEmpty {
                        HStack(spacing: 12) {
                            Image(systemName: "network").font(.system(size: 25)).foregroundStyle(.tertiary)
                            Text("Choose a folder to generate a local network link.")
                                .font(.system(size: 12)).foregroundStyle(.secondary)
                        }.frame(maxWidth: .infinity, minHeight: 82, alignment: .leading)
                    } else {
                        HStack(alignment: .center, spacing: 18) {
                            VStack(spacing: 9) {
                                ForEach(model.endpoints) { endpoint in
                                    HStack(spacing: 10) {
                                        VStack(alignment: .leading, spacing: 5) {
                                            Text(endpoint.label).font(.system(size: 10, weight: .medium)).foregroundStyle(.secondary)
                                            Text(endpoint.url.absoluteString).font(.system(size: 13, weight: .medium, design: .monospaced)).textSelection(.enabled)
                                        }
                                        Spacer(minLength: 5)
                                        Button { model.copy(endpoint.url) } label: {
                                            Image(systemName: model.copiedURL == endpoint.url.absoluteString ? "checkmark" : "doc.on.doc")
                                                .frame(width: 22, height: 22)
                                        }.buttonStyle(.plain).foregroundStyle(accent).help("Copy link")
                                    }
                                    .padding(.horizontal, 13).padding(.vertical, 10)
                                    .background(model.selectedURL == endpoint.url ? accent.opacity(0.045) : Color.white, in: RoundedRectangle(cornerRadius: 10))
                                    .overlay(RoundedRectangle(cornerRadius: 10).stroke(model.selectedURL == endpoint.url ? accent.opacity(0.35) : Color.gray.opacity(0.12)))
                                    .contentShape(Rectangle()).onTapGesture { model.select(endpoint.url) }
                                }
                            }
                            if let image = model.qrImage {
                                VStack(spacing: 7) {
                                    Image(nsImage: image).interpolation(.none).resizable().frame(width: 94, height: 94)
                                    Text("Scan to open").font(.system(size: 10)).foregroundStyle(.secondary)
                                }.padding(12).background(Color.white, in: RoundedRectangle(cornerRadius: 12))
                            }
                        }
                    }
                }

                HStack(spacing: 14) {
                    statCard("Active downloads", value: "\(model.activeTransfers.count)", symbol: "arrow.down.circle")
                    statCard("Sent this session", value: ByteCountFormatter.string(fromByteCount: model.sentBytes, countStyle: .file), symbol: "checkmark.circle")
                }
                if !model.activeTransfers.isEmpty, !model.recentFile.isEmpty {
                    Text("Sending: \(model.recentFile)").font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1)
                }
                Text("Open a link from the same local network. Closing the app stops sharing.")
                    .font(.system(size: 11)).foregroundStyle(.secondary).frame(maxWidth: .infinity)
            }
            .padding(28)
        }
        .foregroundStyle(ink)
        .background(Color(red: 0.965, green: 0.973, blue: 0.99))
        .frame(minWidth: 720, minHeight: 690)
        .preferredColorScheme(.light)
    }

    private func statCard(_ label: String, value: String, symbol: String) -> some View {
        HStack(spacing: 12) {
            Image(systemName: symbol).font(.system(size: 21, weight: .light)).foregroundStyle(accent.opacity(0.7))
            VStack(alignment: .leading, spacing: 5) {
                Text(label).font(.system(size: 10)).foregroundStyle(.secondary)
                Text(value).font(.system(size: 18, weight: .semibold, design: .rounded))
            }
            Spacer()
        }.padding(16).frame(maxWidth: .infinity).background(Color.white, in: RoundedRectangle(cornerRadius: 12))
    }
}

@MainActor
final class ShareAppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.activate(ignoringOtherApps: true)
        let args = CommandLine.arguments
        if let position = args.firstIndex(of: "--share"), args.count > position+1 {
            ShareModel.shared.share(URL(fileURLWithPath: args[position+1], isDirectory: true))
        }
    }
    func application(_ application: NSApplication, open urls: [URL]) {
        if let folder = urls.first { ShareModel.shared.share(folder) }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ notification: Notification) { ShareModel.shared.stop() }
}

#if !LAN_SHARE_CHECKS
@main
struct LANFileShareApp: App {
    @NSApplicationDelegateAdaptor(ShareAppDelegate.self) var delegate
    var body: some Scene {
        WindowGroup("LAN File Share") { ShareWindow(model: ShareModel.shared) }
            .defaultSize(width: 800, height: 760)
            .commands { CommandGroup(replacing: .newItem) {} }
    }
}
#endif
