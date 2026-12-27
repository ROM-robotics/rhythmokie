import Foundation

struct ZipEntry {
    let name: String
    let compressionMethod: UInt16
    let compressedSize: UInt32
    let uncompressedSize: UInt32
    let localHeaderOffset: UInt32
}

enum ZipArchiveError: LocalizedError {
    case notAZipArchive
    case corrupted(String)
    case unsupportedCompression(String)
    case unsafePath(String)
    case entryNotFound(String)

    var errorDescription: String? {
        switch self {
        case .notAZipArchive:
            return "This file is not a valid ZIP playlist pack."
        case .corrupted(let detail):
            return "The playlist pack is damaged: \(detail)"
        case .unsupportedCompression(let name):
            return "The playlist pack entry \(name) uses unsupported compression. Export it from the desktop Share tab."
        case .unsafePath(let name):
            return "The playlist pack contains an unsafe path: \(name)"
        case .entryNotFound(let name):
            return "The playlist pack is missing \(name)."
        }
    }
}

/// Minimal reader for stored (uncompressed) ZIP archives. Desktop share packs
/// use ZIP_STORED both for fast WiFi transfer and so the iPad needs no extra
/// compression dependency.
final class StoredZipArchive {
    private let fileHandle: FileHandle
    private let archiveSize: UInt64
    private var closed = false
    let entries: [String: ZipEntry]

    init(url: URL) throws {
        let handle = try FileHandle(forReadingFrom: url)
        let attributes = try FileManager.default.attributesOfItem(atPath: url.path)
        let size = (attributes[.size] as? NSNumber)?.uint64Value ?? 0
        guard size >= 22 else {
            try? handle.close()
            throw ZipArchiveError.notAZipArchive
        }
        let tailSize = min(size, UInt64(65_557))
        let tailOffset = size - tailSize
        try handle.seek(toOffset: tailOffset)
        let tail = handle.readData(ofLength: Int(tailSize))
        guard let signatureRange = tail.range(
            of: Data([0x50, 0x4B, 0x05, 0x06]),
            options: .backwards
        ) else {
            try? handle.close()
            throw ZipArchiveError.notAZipArchive
        }
        let eocd = signatureRange.lowerBound
        guard eocd + 22 <= tail.count else {
            try? handle.close()
            throw ZipArchiveError.corrupted("End of central directory is truncated.")
        }
        let directorySize = UInt64(tail.readUInt32LE(at: eocd + 12))
        let directoryOffset = UInt64(tail.readUInt32LE(at: eocd + 16))
        guard directoryOffset <= size, directorySize <= size - directoryOffset else {
            try? handle.close()
            throw ZipArchiveError.corrupted("Central directory is outside the archive.")
        }
        try handle.seek(toOffset: directoryOffset)
        let directory = handle.readData(ofLength: Int(directorySize))
        var cursor = 0
        var parsed: [String: ZipEntry] = [:]
        while cursor + 46 <= directory.count {
            guard directory.readUInt32LE(at: cursor) == 0x0201_4B50 else {
                break
            }
            let method = directory.readUInt16LE(at: cursor + 10)
            let compressedSize = directory.readUInt32LE(at: cursor + 20)
            let uncompressedSize = directory.readUInt32LE(at: cursor + 24)
            let nameLength = Int(directory.readUInt16LE(at: cursor + 28))
            let extraLength = Int(directory.readUInt16LE(at: cursor + 30))
            let commentLength = Int(directory.readUInt16LE(at: cursor + 32))
            let localOffset = directory.readUInt32LE(at: cursor + 42)
            let recordSize = 46 + nameLength + extraLength + commentLength
            guard cursor + recordSize <= directory.count else {
                try? handle.close()
                throw ZipArchiveError.corrupted("Central directory entry is truncated.")
            }
            let nameData = directory.subdata(
                in: (cursor + 46)..<(cursor + 46 + nameLength)
            )
            guard let name = String(data: nameData, encoding: .utf8) else {
                try? handle.close()
                throw ZipArchiveError.corrupted("Entry name is not UTF-8.")
            }
            if !name.hasSuffix("/") {
                parsed[name] = ZipEntry(
                    name: name,
                    compressionMethod: method,
                    compressedSize: compressedSize,
                    uncompressedSize: uncompressedSize,
                    localHeaderOffset: localOffset
                )
            }
            cursor += recordSize
        }
        self.fileHandle = handle
        self.archiveSize = size
        self.entries = parsed
    }

    deinit {
        close()
    }

    func close() {
        guard !closed else {
            return
        }
        closed = true
        try? fileHandle.close()
    }

    static func safeRelativePath(_ path: String) throws -> [String] {
        guard !path.isEmpty,
              !path.hasPrefix("/"),
              !path.contains("\\")
        else {
            throw ZipArchiveError.unsafePath(path)
        }
        let parts = path.split(separator: "/", omittingEmptySubsequences: false).map(String.init)
        guard !parts.isEmpty,
              parts.allSatisfy({ !$0.isEmpty && $0 != "." && $0 != ".." })
        else {
            throw ZipArchiveError.unsafePath(path)
        }
        return parts
    }

    func readEntry(_ name: String) throws -> Data {
        guard let entry = entries[name] else {
            throw ZipArchiveError.entryNotFound(name)
        }
        return try readData(for: entry)
    }

    func extract(to destination: URL) throws {
        let fileManager = FileManager.default
        let basePath = destination.standardizedFileURL.path
        for entry in entries.values {
            let parts = try Self.safeRelativePath(entry.name)
            let target = parts.reduce(destination) {
                $0.appendingPathComponent($1)
            }
            let targetPath = target.standardizedFileURL.path
            guard targetPath == basePath || targetPath.hasPrefix(basePath + "/") else {
                throw ZipArchiveError.unsafePath(entry.name)
            }
            let offset = try dataOffset(for: entry)
            guard entry.compressionMethod == 0 else {
                throw ZipArchiveError.unsupportedCompression(entry.name)
            }
            guard entry.compressedSize == entry.uncompressedSize else {
                throw ZipArchiveError.corrupted("Stored entry size mismatch: \(entry.name)")
            }
            try fileManager.createDirectory(
                at: target.deletingLastPathComponent(),
                withIntermediateDirectories: true
            )
            if fileManager.fileExists(atPath: target.path) {
                try fileManager.removeItem(at: target)
            }
            guard fileManager.createFile(atPath: target.path, contents: nil) else {
                throw ZipArchiveError.corrupted("Cannot create \(entry.name).")
            }
            let output = try FileHandle(forWritingTo: target)
            defer { try? output.close() }
            try fileHandle.seek(toOffset: offset)
            var remaining = UInt64(entry.compressedSize)
            while remaining > 0 {
                let requested = Int(min(remaining, UInt64(1_048_576)))
                let chunk = fileHandle.readData(ofLength: requested)
                guard !chunk.isEmpty else {
                    throw ZipArchiveError.corrupted("Unexpected end of archive.")
                }
                try output.write(contentsOf: chunk)
                remaining -= UInt64(chunk.count)
            }
        }
    }

    private func dataOffset(for entry: ZipEntry) throws -> UInt64 {
        let headerOffset = UInt64(entry.localHeaderOffset)
        guard headerOffset + 30 <= archiveSize else {
            throw ZipArchiveError.corrupted("Local header is outside the archive.")
        }
        try fileHandle.seek(toOffset: headerOffset)
        let header = fileHandle.readData(ofLength: 30)
        guard header.count == 30, header.readUInt32LE(at: 0) == 0x0403_4B50 else {
            throw ZipArchiveError.corrupted("Local file header is invalid.")
        }
        let nameLength = UInt64(header.readUInt16LE(at: 26))
        let extraLength = UInt64(header.readUInt16LE(at: 28))
        let start = headerOffset + 30 + nameLength + extraLength
        let end = start + UInt64(entry.compressedSize)
        guard start <= archiveSize, end <= archiveSize else {
            throw ZipArchiveError.corrupted("Entry data is outside the archive.")
        }
        return start
    }

    private func readData(for entry: ZipEntry) throws -> Data {
        guard entry.compressionMethod == 0 else {
            throw ZipArchiveError.unsupportedCompression(entry.name)
        }
        guard entry.compressedSize == entry.uncompressedSize else {
            throw ZipArchiveError.corrupted("Stored entry size mismatch: \(entry.name)")
        }
        let offset = try dataOffset(for: entry)
        try fileHandle.seek(toOffset: offset)
        let data = fileHandle.readData(ofLength: Int(entry.compressedSize))
        guard data.count == Int(entry.compressedSize) else {
            throw ZipArchiveError.corrupted("Entry data is truncated.")
        }
        return data
    }
}

private extension Data {
    func readUInt16LE(at offset: Int) -> UInt16 {
        guard offset >= 0, offset + 2 <= count else {
            return 0
        }
        let first = UInt16(self[startIndex + offset])
        let second = UInt16(self[startIndex + offset + 1])
        return first | (second << 8)
    }

    func readUInt32LE(at offset: Int) -> UInt32 {
        guard offset >= 0, offset + 4 <= count else {
            return 0
        }
        let b0 = UInt32(self[startIndex + offset])
        let b1 = UInt32(self[startIndex + offset + 1])
        let b2 = UInt32(self[startIndex + offset + 2])
        let b3 = UInt32(self[startIndex + offset + 3])
        return b0 | (b1 << 8) | (b2 << 16) | (b3 << 24)
    }
}
