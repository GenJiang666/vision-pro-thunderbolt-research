import Foundation

/// A minimal file-backed download using public APIs.
/// The caller supplies a verified wired endpoint and a destination in its app container.
/// Production callers should integrate their own cancellation, resume journal and hash check.
enum WiredFileDownload {
    static func download(from source: URL, to destination: URL,
                         session: URLSession = .shared) async throws -> URL {
        guard ["http", "https"].contains(source.scheme?.lowercased() ?? "") else {
            throw URLError(.unsupportedURL)
        }
        return try await withCheckedThrowingContinuation { continuation in
            session.downloadTask(with: source) { temporary, response, error in
                if let error { continuation.resume(throwing: error); return }
                guard let response = response as? HTTPURLResponse,
                      (200..<300).contains(response.statusCode), let temporary else {
                    continuation.resume(throwing: URLError(.badServerResponse))
                    return
                }
                do {
                    // Move before returning from the completion handler: this URL is temporary.
                    // moveItem fails when the destination already exists.
                    try FileManager.default.moveItem(at: temporary, to: destination)
                    continuation.resume(returning: destination)
                } catch { continuation.resume(throwing: error) }
            }.resume()
        }
    }
}
