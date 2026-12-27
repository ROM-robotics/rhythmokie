import Foundation
import XCTest
@testable import RhythmokiePad

final class ShareProtocolTests: XCTestCase {
    func testShareProtocolMatchesDesktopConstants() {
        XCTAssertEqual(
            ShareProtocol.magic,
            Array("RHYTHMOKIE-SHARE/1\n".utf8)
        )
        XCTAssertEqual(ShareProtocol.protocolName, "rkshare")
        XCTAssertEqual(ShareProtocol.protocolVersion, 1)
        XCTAssertEqual(ShareProtocol.tcpPort, 47_830)
        XCTAssertEqual(ShareProtocol.discoveryPort, 47_831)
        XCTAssertEqual(ShareProtocol.frameJSON, 1)
        XCTAssertEqual(ShareProtocol.frameBinary, 2)
        XCTAssertEqual(ShareProtocol.frameEnd, 3)
        XCTAssertEqual(ShareProtocol.maxFrameBytes, 8 * 1024 * 1024)
    }

    func testLocalNetworkPermissionDescriptionExists() {
        let info = Bundle.main.infoDictionary ?? [:]
        let description = info["NSLocalNetworkUsageDescription"] as? String
        XCTAssertEqual(description?.isEmpty, false)
        XCTAssertEqual(info["ITSAppUsesNonExemptEncryption"] as? Bool, false)
    }
}
