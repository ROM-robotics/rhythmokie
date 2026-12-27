import Combine
import CryptoKit
import Darwin
import Foundation
import Network

enum ShareProtocol {
    static let magic = Array("RHYTHMOKIE-SHARE/1\n".utf8)
    static let tcpPort: UInt16 = 47830
    static let discoveryPort: UInt16 = 47831
    static let protocolName = "rkshare"
    static let protocolVersion = 1
    static let maxFrameBytes = 8 * 1024 * 1024
    static let maxPackBytes: UInt64 = 8 * 1024 * 1024 * 1024
    static let frameJSON: UInt8 = 1
    static let frameBinary: UInt8 = 2
    static let frameEnd: UInt8 = 3
}

struct ShareOffer {
    let playlist: String
    let filename: String
    let size: UInt64
    let sha256: String
    let sender: String
}

enum ShareReceiveError: LocalizedError {
    case socket(Int32)
    case invalidMagic
    case invalidMessage(String)
    case invalidOffer
    case packTooLarge
    case sizeMismatch
    case hashMismatch
    case receivingDisabled

    var errorDescription: String? {
        switch self {
        case .socket(let code):
            let detail = String(cString: strerror(code))
            return "Network socket error: \(detail)"
        case .invalidMagic:
            return "This device does not speak RKSHARE/1."
        case .invalidMessage(let detail):
            return "Invalid share message: \(detail)"
        case .invalidOffer:
            return "The playlist offer is invalid."
        case .packTooLarge:
            return "The playlist pack is too large."
        case .sizeMismatch:
            return "The pack size does not match the offer."
        case .hashMismatch:
            return "The pack SHA-256 does not match the offer."
        case .receivingDisabled:
            return "Receiving playlists is disabled on this device."
        }
    }
}

/// Model-free iPad receiver for RKSHARE/1 playlist packs from the desktop app.
final class ShareReceiver: ObservableObject {
    @Published private(set) var isListening = false
    @Published private(set) var statusMessage = "Not started"
    @Published private(set) var port: UInt16 = 0
    @Published private(set) var discoveryPort: UInt16 = 0
    @Published private(set) var localAddress = "127.0.0.1"
    @Published private(set) var receivedCount = 0

    let deviceID = UUID().uuidString.lowercased()
    var deviceName: String
    var onPackReceived: ((URL, ShareOffer) -> Result<[String], Error>)?

    private let stateLock = NSLock()
    private var tcpFD: Int32 = -1
    private var udpFD: Int32 = -1
    private var listeningPort: UInt16 = 0
    private var listeningDiscoveryPort: UInt16 = 0
    private var installedCount = 0
    private var stopping = false
    private var stopped = true
    private var permissionBrowser: NWBrowser?
    private let permissionQueue = DispatchQueue(
        label: "com.romrobotics.rhythmokie.local-network"
    )

    init(deviceName: String = "Rhythmokie iPad") {
        self.deviceName = deviceName
        self.localAddress = localIPv4()
    }

    /// Browse for the `_rhythmokie._udp` Bonjour service so iOS 14+ shows the
    /// Local Network permission prompt even before the first incoming packet.
    func startLocalNetworkPermissionProbe() {
        stateLock.lock()
        if permissionBrowser != nil {
            stateLock.unlock()
            return
        }
        stateLock.unlock()
        let parameters = NWParameters()
        parameters.includePeerToPeer = true
        let browser = NWBrowser(
            for: .bonjour(type: "_rhythmokie._udp", domain: "local."),
            using: parameters
        )
        browser.stateUpdateHandler = { _ in }
        browser.browseResultsChangedHandler = { _, _ in }
        stateLock.lock()
        if permissionBrowser != nil {
            stateLock.unlock()
            browser.cancel()
            return
        }
        permissionBrowser = browser
        let queue = permissionQueue
        stateLock.unlock()
        queue.async {
            browser.start(queue: queue)
        }
    }

    deinit {
        closeSockets()
    }

    func start() throws {
        if isListening || !stopped {
            return
        }
        stopping = false
        stopped = false
        let tcp = socket(AF_INET, SOCK_STREAM, 0)
        guard tcp >= 0 else {
            stopped = true
            throw ShareReceiveError.socket(errno)
        }
        var reuse: Int32 = 1
        setsockopt(
            tcp,
            SOL_SOCKET,
            SO_REUSEADDR,
            &reuse,
            socklen_t(MemoryLayout<Int32>.size)
        )
        if !bindSocket(tcp, port: ShareProtocol.tcpPort) {
            _ = bindSocket(tcp, port: 0)
        }
        guard listen(tcp, 8) == 0 else {
            let code = errno
            _ = close(tcp)
            stopped = true
            throw ShareReceiveError.socket(code)
        }
        let activeTCPPort = boundPort(of: tcp)
        guard activeTCPPort > 0 else {
            _ = close(tcp)
            stopped = true
            throw ShareReceiveError.invalidMessage("Cannot determine listening port.")
        }

        let udp = socket(AF_INET, SOCK_DGRAM, 0)
        guard udp >= 0 else {
            let code = errno
            _ = Darwin.close(tcp)
            stopped = true
            throw ShareReceiveError.socket(code)
        }
        var reuseUDP: Int32 = 1
        setsockopt(
            udp,
            SOL_SOCKET,
            SO_REUSEADDR,
            &reuseUDP,
            socklen_t(MemoryLayout<Int32>.size)
        )
        var broadcast: Int32 = 1
        guard setsockopt(
            udp,
            SOL_SOCKET,
            SO_BROADCAST,
            &broadcast,
            socklen_t(MemoryLayout<Int32>.size)
        ) == 0 else {
            let code = errno
            _ = Darwin.close(udp)
            _ = Darwin.close(tcp)
            stopped = true
            throw ShareReceiveError.socket(code)
        }
        if !bindSocket(udp, port: ShareProtocol.discoveryPort) {
            if !bindSocket(udp, port: 0) {
                let code = errno
                _ = Darwin.close(udp)
                _ = Darwin.close(tcp)
                stopped = true
                throw ShareReceiveError.socket(code)
            }
        }
        let udpPort = boundPort(of: udp)
        guard udpPort > 0 else {
            _ = Darwin.close(udp)
            _ = Darwin.close(tcp)
            stopped = true
            throw ShareReceiveError.invalidMessage(
                "Cannot determine UDP discovery port."
            )
        }

        stateLock.lock()
        tcpFD = tcp
        udpFD = udp
        listeningPort = activeTCPPort
        listeningDiscoveryPort = udpPort
        stateLock.unlock()

        startLocalNetworkPermissionProbe()
        localAddress = localIPv4()
        isListening = true
        port = activeTCPPort
        discoveryPort = udpPort
        statusMessage = "Listening on WiFi · RKSHARE/1 · "
            + "\(localAddress):\(activeTCPPort) · UDP \(udpPort)"

        Thread.detachNewThread { [weak self] in
            self?.acceptLoop(fd: tcp)
        }
        Thread.detachNewThread { [weak self] in
            self?.udpLoop(fd: udp)
        }
    }

    func stop() {
        stateLock.lock()
        stopping = true
        let browser = permissionBrowser
        permissionBrowser = nil
        stateLock.unlock()
        browser?.cancel()
        closeSockets()
        stopped = true
        isListening = false
        discoveryPort = 0
        statusMessage = "Stopped"
    }

    func updateDeviceName(_ name: String) {
        let trimmed = name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            return
        }
        stateLock.lock()
        deviceName = trimmed
        stateLock.unlock()
    }

    private func closeSockets() {
        stateLock.lock()
        let tcp = tcpFD
        let udp = udpFD
        tcpFD = -1
        udpFD = -1
        stateLock.unlock()
        if tcp >= 0 {
            shutdown(tcp, SHUT_RDWR)
            _ = close(tcp)
        }
        if udp >= 0 {
            shutdown(udp, SHUT_RDWR)
            _ = close(udp)
        }
    }

    private func shouldStop() -> Bool {
        stateLock.lock()
        defer { stateLock.unlock() }
        return stopping
    }

    private func isActive(fd: Int32, tcp: Bool) -> Bool {
        stateLock.lock()
        defer { stateLock.unlock() }
        if stopping {
            return false
        }
        return tcp ? tcpFD == fd : udpFD == fd
    }

    private func bindSocket(_ fd: Int32, port: UInt16) -> Bool {
        var address = sockaddr_in()
        address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        address.sin_family = sa_family_t(AF_INET)
        address.sin_port = port.bigEndian
        address.sin_addr = in_addr(s_addr: 0)
        let result = withUnsafePointer(to: &address) { pointer in
            pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { sockaddrPointer in
                bind(fd, sockaddrPointer, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }
        return result == 0
    }

    private func boundPort(of fd: Int32) -> UInt16 {
        var address = sockaddr_in()
        var length = socklen_t(MemoryLayout<sockaddr_in>.size)
        let result = withUnsafeMutablePointer(to: &address) { pointer in
            pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { sockaddrPointer in
                getsockname(fd, sockaddrPointer, &length)
            }
        }
        guard result == 0 else {
            return 0
        }
        return UInt16(bigEndian: address.sin_port)
    }

    private func acceptLoop(fd: Int32) {
        while isActive(fd: fd, tcp: true) {
            var descriptor = pollfd(fd: fd, events: Int16(POLLIN), revents: 0)
            let ready = poll(&descriptor, 1, 500)
            if ready <= 0 {
                continue
            }
            var address = sockaddr_in()
            var length = socklen_t(MemoryLayout<sockaddr_in>.size)
            let client = withUnsafeMutablePointer(to: &address) { pointer in
                pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { sockaddrPointer in
                    accept(fd, sockaddrPointer, &length)
                }
            }
            if client < 0 {
                if shouldStop() {
                    break
                }
                continue
            }
            DispatchQueue.global(qos: .userInitiated).async { [weak self] in
                self?.handleConnection(client)
            }
        }
    }

    private func deviceInfo() -> [String: Any] {
        stateLock.lock()
        let tcpPort = listeningPort
        let discoveryPort = listeningDiscoveryPort
        let name = deviceName
        let playlists = installedCount
        stateLock.unlock()
        return [
            "service": "rhythmokie",
            "protocol": ShareProtocol.protocolName,
            "protocol_label": "RKSHARE/1",
            "version": ShareProtocol.protocolVersion,
            "type": "device",
            "id": deviceID,
            "name": name,
            "platform": "ios",
            "tcp_port": Int(tcpPort),
            "discovery_port": Int(discoveryPort),
            "ip": localIPv4(),
            "playlists": playlists
        ]
    }

    private func udpLoop(fd: Int32) {
        var buffer = [UInt8](repeating: 0, count: 65_535)
        while isActive(fd: fd, tcp: false) {
            var descriptor = pollfd(fd: fd, events: Int16(POLLIN), revents: 0)
            let ready = poll(&descriptor, 1, 500)
            if ready <= 0 {
                continue
            }
            var sender = sockaddr_in()
            var senderLength = socklen_t(MemoryLayout<sockaddr_in>.size)
            let count = withUnsafeMutablePointer(to: &sender) { pointer -> Int in
                pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { sockaddrPointer in
                    buffer.withUnsafeMutableBytes { rawBuffer in
                        recvfrom(
                            fd,
                            rawBuffer.baseAddress,
                            rawBuffer.count,
                            0,
                            sockaddrPointer,
                            &senderLength
                        )
                    }
                }
            }
            if count <= 0 {
                continue
            }
            let data = Data(buffer[0..<count])
            guard let object = try? JSONSerialization.jsonObject(with: data),
                  let message = object as? [String: Any],
                  (message["service"] as? String) == "rhythmokie",
                  (message["protocol"] as? String) == ShareProtocol.protocolName,
                  (message["type"] as? String) == "discover"
            else {
                continue
            }
            guard let reply = try? JSONSerialization.data(
                withJSONObject: deviceInfo(),
                options: []
            ) else {
                continue
            }
            _ = reply.withUnsafeBytes { rawBuffer in
                withUnsafePointer(to: &sender) { pointer in
                    pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { sockaddrPointer in
                        sendto(
                            fd,
                            rawBuffer.baseAddress,
                            reply.count,
                            0,
                            sockaddrPointer,
                            senderLength
                        )
                    }
                }
            }
        }
    }

    private func localIPv4() -> String {
        var candidate = "127.0.0.1"
        var interfaces: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&interfaces) == 0, let first = interfaces else {
            return candidate
        }
        defer {
            freeifaddrs(interfaces)
        }
        var pointer = first
        while true {
            let interface = pointer.pointee
            if let address = interface.ifa_addr,
               address.pointee.sa_family == UInt8(AF_INET)
            {
                let name = String(cString: interface.ifa_name)
                if name != "lo0" {
                    var hostname = [CChar](repeating: 0, count: Int(NI_MAXHOST))
                    let result = hostname.withUnsafeMutableBufferPointer { buffer in
                        getnameinfo(
                            address,
                            socklen_t(address.pointee.sa_len),
                            buffer.baseAddress,
                            socklen_t(buffer.count),
                            nil,
                            0,
                            NI_NUMERICHOST
                        )
                    }
                    if result == 0 {
                        let ip = String(cString: hostname)
                        if !ip.isEmpty, !ip.hasPrefix("127.") {
                            if name == "en0" {
                                return ip
                            }
                            if candidate == "127.0.0.1" {
                                candidate = ip
                            }
                        }
                    }
                }
            }
            guard let next = interface.ifa_next else {
                break
            }
            pointer = next
        }
        return candidate
    }

    private func handleConnection(_ fd: Int32) {
        defer {
            _ = Darwin.close(fd)
        }
        var timeout = timeval(tv_sec: 120, tv_usec: 0)
        setsockopt(
            fd,
            SOL_SOCKET,
            SO_RCVTIMEO,
            &timeout,
            socklen_t(MemoryLayout<timeval>.size)
        )
        var noSignals: Int32 = 1
        setsockopt(
            fd,
            SOL_SOCKET,
            SO_NOSIGPIPE,
            &noSignals,
            socklen_t(MemoryLayout<Int32>.size)
        )
        var temporaryURL: URL?
        defer {
            if let temporaryURL {
                try? FileManager.default.removeItem(at: temporaryURL)
            }
        }
        do {
            let message = try readMessage(fd: fd)
            if (message["type"] as? String) == "discover" {
                try sendJSON(fd: fd, deviceInfo())
                return
            }
            let offer = try validateOffer(message)
            try sendJSON(fd: fd, ["type": "accept", "ok": true])

            let temp = FileManager.default.temporaryDirectory
                .appendingPathComponent(".rhythmokie-receive-\(UUID().uuidString).rkpack")
            temporaryURL = temp
            guard FileManager.default.createFile(atPath: temp.path, contents: nil) else {
                throw ShareReceiveError.invalidMessage("Cannot store the incoming pack.")
            }
            let writer = try FileHandle(forWritingTo: temp)
            var hasher = SHA256()
            var total: UInt64 = 0
            do {
                while true {
                    let (type, chunk) = try receiveFrame(fd: fd)
                    if type == ShareProtocol.frameEnd {
                        break
                    }
                    guard type == ShareProtocol.frameBinary else {
                        throw ShareReceiveError.invalidMessage("Unexpected frame during transfer.")
                    }
                    total += UInt64(chunk.count)
                    guard total <= offer.size else {
                        throw ShareReceiveError.sizeMismatch
                    }
                    try writer.write(contentsOf: chunk)
                    hasher.update(data: chunk)
                }
                try writer.close()
            } catch {
                try? writer.close()
                throw error
            }
            guard total == offer.size else {
                throw ShareReceiveError.sizeMismatch
            }
            let digest = hasher.finalize()
                .map { String(format: "%02x", $0) }
                .joined()
            guard digest == offer.sha256 else {
                throw ShareReceiveError.hashMismatch
            }
            guard let handler = onPackReceived else {
                throw ShareReceiveError.receivingDisabled
            }
            switch handler(temp, offer) {
            case .success(let songs):
                stateLock.lock()
                installedCount += 1
                stateLock.unlock()
                DispatchQueue.main.async { [weak self] in
                    guard let self else { return }
                    self.receivedCount += 1
                    self.statusMessage = "Installed \(offer.playlist) (\(songs.count) songs)."
                }
                try sendJSON(
                    fd: fd,
                    [
                        "type": "result",
                        "ok": true,
                        "songs": songs,
                        "playlist": offer.playlist
                    ]
                )
            case .failure(let error):
                try sendJSON(
                    fd: fd,
                    [
                        "type": "result",
                        "ok": false,
                        "error": error.localizedDescription
                    ]
                )
            }
        } catch {
            try? sendJSON(
                fd: fd,
                [
                    "type": "result",
                    "ok": false,
                    "error": error.localizedDescription
                ]
            )
        }
    }

    private func readMessage(fd: Int32) throws -> [String: Any] {
        let magic = [UInt8](try readExact(fd: fd, count: ShareProtocol.magic.count))
        guard magic == ShareProtocol.magic else {
            throw ShareReceiveError.invalidMagic
        }
        let (type, payload) = try receiveFrame(fd: fd)
        guard type == ShareProtocol.frameJSON else {
            throw ShareReceiveError.invalidMessage("Expected a JSON frame.")
        }
        let object = try JSONSerialization.jsonObject(with: payload)
        guard let message = object as? [String: Any] else {
            throw ShareReceiveError.invalidMessage("Expected a JSON object.")
        }
        return message
    }

    private func validateOffer(_ message: [String: Any]) throws -> ShareOffer {
        guard (message["type"] as? String) == "offer",
              (message["protocol"] as? String) == ShareProtocol.protocolName,
              (message["version"] as? NSNumber)?.intValue == ShareProtocol.protocolVersion,
              let sizeNumber = message["size"] as? NSNumber,
              sizeNumber.int64Value > 0,
              UInt64(sizeNumber.int64Value) <= ShareProtocol.maxPackBytes,
              let digest = message["sha256"] as? String,
              digest.count == 64
        else {
            throw ShareReceiveError.invalidOffer
        }
        let normalized = digest.lowercased()
        guard normalized.allSatisfy({ $0.isHexDigit }) else {
            throw ShareReceiveError.invalidOffer
        }
        return ShareOffer(
            playlist: message["playlist"] as? String ?? "Playlist",
            filename: message["filename"] as? String ?? "playlist.rkpack",
            size: UInt64(sizeNumber.int64Value),
            sha256: normalized,
            sender: message["sender"] as? String ?? ""
        )
    }

    private func receiveFrame(fd: Int32) throws -> (UInt8, Data) {
        let header = [UInt8](try readExact(fd: fd, count: 5))
        let length = (Int(header[0]) << 24)
            | (Int(header[1]) << 16)
            | (Int(header[2]) << 8)
            | Int(header[3])
        guard length <= ShareProtocol.maxFrameBytes else {
            throw ShareReceiveError.invalidMessage("Frame is too large.")
        }
        let payload: Data
        if length > 0 {
            payload = try readExact(fd: fd, count: length)
        } else {
            payload = Data()
        }
        return (header[4], payload)
    }

    private func sendJSON(fd: Int32, _ object: [String: Any]) throws {
        let data = try JSONSerialization.data(withJSONObject: object, options: [])
        try sendFrame(fd: fd, type: ShareProtocol.frameJSON, payload: data)
    }

    private func sendFrame(fd: Int32, type: UInt8, payload: Data) throws {
        guard payload.count <= ShareProtocol.maxFrameBytes else {
            throw ShareReceiveError.invalidMessage("Frame is too large.")
        }
        let length = UInt32(payload.count)
        var header = Data(capacity: 5)
        header.append(UInt8((length >> 24) & 0xFF))
        header.append(UInt8((length >> 16) & 0xFF))
        header.append(UInt8((length >> 8) & 0xFF))
        header.append(UInt8(length & 0xFF))
        header.append(type)
        try writeAll(fd: fd, data: header)
        if !payload.isEmpty {
            try writeAll(fd: fd, data: payload)
        }
    }

    private func readExact(fd: Int32, count: Int) throws -> Data {
        var data = Data()
        data.reserveCapacity(count)
        while data.count < count {
            let remaining = count - data.count
            var buffer = [UInt8](repeating: 0, count: remaining)
            let received = buffer.withUnsafeMutableBytes { rawBuffer in
                recv(fd, rawBuffer.baseAddress, remaining, 0)
            }
            if received < 0 {
                if errno == EINTR {
                    continue
                }
                throw ShareReceiveError.socket(errno)
            }
            if received == 0 {
                throw ShareReceiveError.invalidMessage("Connection closed unexpectedly.")
            }
            data.append(contentsOf: buffer[0..<received])
        }
        return data
    }

    private func writeAll(fd: Int32, data: Data) throws {
        try data.withUnsafeBytes { rawBuffer in
            guard let base = rawBuffer.baseAddress else {
                return
            }
            var sent = 0
            while sent < data.count {
                let written = send(fd, base.advanced(by: sent), data.count - sent, 0)
                if written < 0 {
                    if errno == EINTR {
                        continue
                    }
                    throw ShareReceiveError.socket(errno)
                }
                if written == 0 {
                    throw ShareReceiveError.invalidMessage("Connection closed unexpectedly.")
                }
                sent += written
            }
        }
    }
}
