import AppKit
import Foundation
import SwiftUI
import UniformTypeIdentifiers
import WebKit

@MainActor
final class DesktopCheckDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate {
    let fixture: URL
    let output: URL
    let model: ShareModel
    var window: NSWindow!
    var browser: WKWebView!
    var navigation: CheckedContinuation<Void, Error>?
    var checks: [String] = []

    init(fixture: URL, output: URL, backend: URL) {
        self.fixture = fixture
        self.output = output
        model = ShareModel(backend: backend, bind: "127.0.0.1", port: 0)
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 800, height: 760),
                          styleMask: [.titled, .closable, .resizable], backing: .buffered, defer: false)
        window.title = "LAN File Share - Verification"
        window.contentView = NSHostingView(rootView: ShareWindow(model: model))
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        Task { await verify() }
    }

    func require(_ value: Bool, _ message: String) throws {
        if !value { throw NSError(domain: "LANShareChecks", code: 1, userInfo: [NSLocalizedDescriptionKey: message]) }
        checks.append(message)
    }

    func ready() async throws {
        let deadline = Date().addingTimeInterval(12)
        while !model.running, Date() < deadline, model.error == nil {
            try await Task.sleep(nanoseconds: 100_000_000)
        }
        try require(model.running, "The sharing process starts")
    }

    func nativeScreenshot() throws {
        window.displayIfNeeded()
        let view = window.contentView!
        if let rep = view.bitmapImageRepForCachingDisplay(in: view.bounds) {
            view.cacheDisplay(in: view.bounds, to: rep)
            if let png = rep.representation(using: .png, properties: [:]) {
                try png.write(to: output.appendingPathComponent("desktop.png"))
            }
        }
    }

    func load(_ url: URL) async throws {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            navigation = continuation
            browser.load(URLRequest(url: url))
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        self.navigation?.resume()
        self.navigation = nil
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        self.navigation?.resume(throwing: error)
        self.navigation = nil
    }

    func browserScreenshot(_ name: String) async throws {
        let image: NSImage = try await withCheckedThrowingContinuation { continuation in
            browser.takeSnapshot(with: nil) { image, error in
                if let image { continuation.resume(returning: image) }
                else { continuation.resume(throwing: error ?? NSError(domain: "Snapshot", code: 1)) }
            }
        }
        if let tiff = image.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff),
           let png = bitmap.representation(using: .png, properties: [:]) {
            try png.write(to: output.appendingPathComponent(name))
        }
    }

    func verify() async {
        do {
            try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
            let provider = NSItemProvider(object: fixture as NSURL)
            try require(model.acceptDrop([provider]), "Finder folder drop type is accepted")
            try await ready()
            try require(model.folder?.standardizedFileURL == fixture.resolvingSymlinksInPath().standardizedFileURL, "The dropped folder becomes the share root")
            try require(!model.endpoints.isEmpty && model.qrImage != nil, "Links and QR code are generated")
            let base = URL(string: "http://127.0.0.1:\(model.port)/")!
            let (page, response) = try await URLSession.shared.data(from: base)
            try require((response as? HTTPURLResponse)?.statusCode == 200 && String(decoding: page, as: UTF8.self).contains("Sunset"), "The real server returns a directory page")
            var request = URLRequest(url: base.appendingPathComponent("download/Sunset.mp4"))
            request.setValue("bytes=0-4095", forHTTPHeaderField: "Range")
            let (bytes, partial) = try await URLSession.shared.data(for: request)
            try require((partial as? HTTPURLResponse)?.statusCode == 206 && bytes == Data((0..<4096).map { UInt8($0 % 256) }), "Downloaded range bytes match")
            try await Task.sleep(nanoseconds: 300_000_000)
            try require(model.sentBytes >= 4096, "Download events update desktop counters")
            model.copy(model.endpoints[0].url)
            try require(NSPasteboard.general.string(forType: .string) == model.endpoints[0].url.absoluteString, "Copy writes the correct link")
            try await Task.sleep(nanoseconds: 300_000_000)
            try nativeScreenshot()

            let configuration = WKWebViewConfiguration()
            configuration.websiteDataStore = .nonPersistent()
            browser = WKWebView(frame: NSRect(x: 0, y: 0, width: 1120, height: 900), configuration: configuration)
            browser.navigationDelegate = self
            window.contentView = browser
            window.contentMinSize = NSSize(width: 320, height: 400)
            window.setContentSize(NSSize(width: 1120, height: 900))
            try await load(base)
            let rows = try await browser.evaluateJavaScript("document.querySelectorAll('.entry-row').length") as? Int
            try require(rows == 6, "The browser lists all fixture files and folders")
            let visible = try await browser.evaluateJavaScript("document.querySelector('#search').value='Sunset';document.querySelector('#search').dispatchEvent(new Event('input'));[...document.querySelectorAll('.entry-row')].filter(x=>!x.hidden).length") as? Int
            try require(visible == 1, "Browser search filters the current folder")
            _ = try await browser.evaluateJavaScript("document.querySelector('#search').value='';document.querySelector('#search').dispatchEvent(new Event('input'))")
            try await browserScreenshot("browser-desktop.png")
            window.setContentSize(NSSize(width: 430, height: 820))
            try await Task.sleep(nanoseconds: 250_000_000)
            let compact = try await browser.evaluateJavaScript("getComputedStyle(document.querySelector('.modified')).display") as? String
            try require(compact == "none", "The compact layout hides secondary columns")
            let actionsFit = try await browser.evaluateJavaScript("[...document.querySelectorAll('.action a')].every(a=>a.getBoundingClientRect().right<=document.querySelector('.browser').getBoundingClientRect().right)") as? Bool
            try require(actionsFit == true, "English download actions fit the compact layout")
            try await browserScreenshot("browser-mobile.png")
            let directory = try await browser.evaluateJavaScript("document.querySelector('a.file-name[href$=\"/Videos/\"]').href") as! String
            try await load(URL(string: directory)!)
            let child = try await browser.evaluateJavaScript("document.body.textContent") as? String ?? ""
            try require(child.contains("Notes.txt"), "Browser navigation enters a subfolder")

            model.stop()
            try await Task.sleep(nanoseconds: 700_000_000)
            var stopped = false
            // Use a fresh uncached URL: a cached directory page cannot prove liveness.
            let probeSession = URLSession(configuration: .ephemeral)
            var probe = URLRequest(url: base.appendingPathComponent("shutdown-check-" + UUID().uuidString))
            probe.cachePolicy = .reloadIgnoringLocalCacheData
            probe.timeoutInterval = 2
            do { _ = try await probeSession.data(for: probe) } catch { stopped = true }
            probeSession.invalidateAndCancel()
            try require(stopped, "Stopping sharing closes the HTTP service")
            model.share(fixture.appendingPathComponent("Videos", isDirectory: true))
            try await ready()
            let other = URL(string: "http://127.0.0.1:\(model.port)/")!
            let (_, missing) = try await URLSession.shared.data(from: other.appendingPathComponent("download/Sunset.mp4"))
            try require((missing as? HTTPURLResponse)?.statusCode == 404, "Changing the root removes access to the previous folder")
            finish(success: true, error: nil)
        } catch { finish(success: false, error: error.localizedDescription) }
    }

    func finish(success: Bool, error: String?) {
        model.stop()
        let result: [String: Any] = ["success": success, "checks": checks, "error": error as Any? ?? NSNull()]
        if let json = try? JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]) {
            try? json.write(to: output.appendingPathComponent("result.json"))
        }
        print(success ? "PASS: \(checks.count) desktop and browser checks" : "FAIL: \(error ?? "unknown")", terminator: "\n")
        DispatchQueue.main.asyncAfter(deadline: .now()+0.5) { exit(success ? 0 : 1) }
    }
}

@main
struct DesktopChecks {
    @MainActor static func main() {
        let args = CommandLine.arguments
        guard args.count == 4 else { fatalError("desktop-checks FIXTURE OUTPUT BACKEND") }
        let app = NSApplication.shared
        app.setActivationPolicy(.regular)
        let delegate = DesktopCheckDelegate(fixture: URL(fileURLWithPath: args[1]), output: URL(fileURLWithPath: args[2]), backend: URL(fileURLWithPath: args[3]))
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }
}
