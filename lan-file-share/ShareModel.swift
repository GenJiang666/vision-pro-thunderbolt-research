import AppKit
import Combine
import CoreImage.CIFilterBuiltins
import Foundation
import UniformTypeIdentifiers

struct ShareEndpoint: Identifiable {
    let label: String
    let interface: String
    let url: URL
    var id: String { url.absoluteString }
}

@MainActor
final class ShareModel: ObservableObject {
    static let shared = ShareModel()
    @Published private(set) var folder: URL?
    @Published private(set) var running = false
    @Published private(set) var starting = false
    @Published private(set) var endpoints: [ShareEndpoint] = []
    @Published private(set) var error: String?
    @Published private(set) var activeTransfers: [String: Int64] = [:]
    @Published private(set) var completedBytes: Int64 = 0
    @Published private(set) var recentFile = ""
    @Published private(set) var copiedURL: String?
    @Published private(set) var qrImage: NSImage?
    @Published private(set) var selectedURL: URL?
    private(set) var port = 0
    private let backend: URL?
    private let bind: String
    private let requestedPort: Int
    private var process: Process?
    private var output: Pipe?
    private var buffer = Data()
    private var generation = UUID()

    init(backend: URL? = Bundle.main.url(forResource: "vision-stock-transfer", withExtension: "py"), bind: String = "0.0.0.0", port: Int = 8765) {
        self.backend = backend
        self.bind = bind
        self.requestedPort = port
    }

    var sentBytes: Int64 { completedBytes + activeTransfers.values.reduce(0, +) }
    var status: String {
        if starting { return "Starting" }
        if running { return "Sharing" }
        return error == nil ? "Not sharing" : "Could not start"
    }

    func chooseFolder() {
        let panel = NSOpenPanel()
        panel.title = "Choose a folder to share"
        panel.prompt = "Share this folder"
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        panel.directoryURL = folder
        if panel.runModal() == .OK, let url = panel.url { share(url) }
    }

    func acceptDrop(_ providers: [NSItemProvider]) -> Bool {
        guard let provider = providers.first(where: { $0.hasItemConformingToTypeIdentifier(UTType.fileURL.identifier) }) else { return false }
        if provider.canLoadObject(ofClass: NSURL.self) {
            provider.loadObject(ofClass: NSURL.self) { [weak self] item, _ in
                let url = (item as? NSURL).map { $0 as URL }
                Task { @MainActor in self?.receiveDrop(url) }
            }
        } else {
            provider.loadDataRepresentation(forTypeIdentifier: UTType.fileURL.identifier) { [weak self] data, _ in
                let url = data.flatMap { URL(dataRepresentation: $0, relativeTo: nil) }
                Task { @MainActor in self?.receiveDrop(url) }
            }
        }
        return true
    }

    private func receiveDrop(_ url: URL?) {
        guard let url, url.isFileURL else { error = "Drag a folder from Finder."; return }
        share(url)
    }

    func share(_ url: URL) {
        let resolved = url.standardizedFileURL.resolvingSymlinksInPath()
        var directory: ObjCBool = false
        guard FileManager.default.fileExists(atPath: resolved.path, isDirectory: &directory), directory.boolValue else {
            error = "Choose a folder. To share one file, place it in a folder first."
            return
        }
        stop()
        folder = resolved
        error = nil
        completedBytes = 0
        recentFile = ""
        guard let backend else { error = "Application resources are missing. Rebuild the app."; return }
        let candidates = ["/opt/homebrew/bin/python3", "/usr/local/bin/python3", "/usr/bin/python3"]
        guard let python = candidates.first(where: { FileManager.default.isExecutableFile(atPath: $0) }) else {
            error = "Python 3 was not found. Install it and reopen the app."
            return
        }
        let task = Process()
        let pipe = Pipe()
        let id = generation
        task.executableURL = URL(fileURLWithPath: python)
        task.arguments = ["-B", backend.path, "share", resolved.path, "--bind", bind, "--port", String(requestedPort), "--fallback-port", "--json"]
        task.environment = ProcessInfo.processInfo.environment.merging(["PYTHONUNBUFFERED": "1"]) { _, new in new }
        task.standardOutput = pipe
        task.standardError = pipe
        pipe.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil; return }
            Task { @MainActor in self?.consume(data, generation: id) }
        }
        task.terminationHandler = { [weak self] task in
            let status = task.terminationStatus
            Task { @MainActor in
                guard let self, self.generation == id else { return }
                self.running = false
                self.starting = false
                self.activeTransfers.removeAll()
                if status != 0, self.error == nil { self.error = "The server could not run. Check folder permissions and the Python installation." }
            }
        }
        process = task
        output = pipe
        starting = true
        do { try task.run() }
        catch {
            starting = false
            self.error = "Could not start the sharing server: \(error.localizedDescription)"
        }
    }

    private func consume(_ data: Data, generation id: UUID) {
        guard id == generation else { return }
        buffer.append(data)
        while let newline = buffer.firstIndex(of: 10) {
            let line = buffer.prefix(upTo: newline)
            let parsed = try? JSONSerialization.jsonObject(with: Data(line)) as? [String: Any]
            buffer.removeSubrange(...newline)
            if let parsed { event(parsed) }
        }
        if buffer.count > 1_048_576 { buffer.removeAll() }
    }

    private func event(_ object: [String: Any]) {
        switch object["event"] as? String {
        case "ready":
            port = (object["port"] as? NSNumber)?.intValue ?? 0
            endpoints = (object["urls"] as? [[String: Any]] ?? []).compactMap { item in
                guard let text = item["url"] as? String, let url = URL(string: text) else { return nil }
                return ShareEndpoint(label: item["label"] as? String ?? "Local network", interface: item["interface"] as? String ?? "", url: url)
            }
            select(endpoints.first?.url)
            starting = false
            running = true
        case "error":
            error = object["message"] as? String ?? "The sharing server reported an error."
            starting = false
        case "download_started":
            if let id = object["id"] as? String {
                activeTransfers[id] = 0
                recentFile = object["name"] as? String ?? ""
            }
        case "download_progress":
            if let id = object["id"] as? String { activeTransfers[id] = (object["bytes"] as? NSNumber)?.int64Value ?? 0 }
        case "download_finished", "download_aborted":
            if let id = object["id"] as? String {
                completedBytes += (object["bytes"] as? NSNumber)?.int64Value ?? 0
                activeTransfers.removeValue(forKey: id)
            }
        default: break
        }
    }

    func select(_ url: URL?) {
        selectedURL = url
        guard let url else { qrImage = nil; return }
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(url.absoluteString.utf8)
        filter.correctionLevel = "M"
        guard let output = filter.outputImage?.transformed(by: CGAffineTransform(scaleX: 8, y: 8)),
              let image = CIContext().createCGImage(output, from: output.extent) else { qrImage = nil; return }
        qrImage = NSImage(cgImage: image, size: NSSize(width: image.width, height: image.height))
    }

    func copy(_ url: URL) {
        select(url)
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(url.absoluteString, forType: .string)
        copiedURL = url.absoluteString
        Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 1_600_000_000)
            if self?.copiedURL == url.absoluteString { self?.copiedURL = nil }
        }
    }

    func openLocal() {
        guard running, let url = URL(string: "http://127.0.0.1:\(port)/") else { return }
        NSWorkspace.shared.open(url)
    }

    func stop() {
        generation = UUID()
        output?.fileHandleForReading.readabilityHandler = nil
        process?.terminationHandler = nil
        if process?.isRunning == true { process?.terminate() }
        process = nil
        output = nil
        buffer.removeAll()
        running = false
        starting = false
        activeTransfers.removeAll()
        endpoints = []
        select(nil)
        error = nil
    }

    func restart() {
        if let folder { share(folder) }
    }
}
