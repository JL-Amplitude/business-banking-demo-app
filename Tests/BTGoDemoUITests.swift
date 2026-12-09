import XCTest
final class BTGoDemoUITests: XCTestCase {
    var app: XCUIApplication!
    override func setUp() {
        continueAfterFailure = false
        app = XCUIApplication(); app.launchArguments = ["--ui-testing"]; app.launch()
    }
    func tap(_ text: String) {
        let element = app.buttons[text].firstMatch
        for _ in 0..<8 { if element.isHittable { break }; app.swipeUp() }
        XCTAssertTrue(element.waitForExistence(timeout: 5), text); element.tap()
    }
    func testOnboardingWithRecoveryAndPrivacyControls() {
        tap("Demo controls"); tap("Document glare"); tap("Back to scenario")
        tap("Open a business account")
        for _ in 0..<4 { tap("Continue") }
        tap("Capture document")
        XCTAssertTrue(app.staticTexts["We could not read the document. Avoid reflections and try again."].exists)
        tap("Capture document")
        for _ in 0..<15 { tap("Continue") }
        tap("Sign and confirm account")
        XCTAssertTrue(app.staticTexts["Welcome to BT Go"].exists)
        tap("Go to my account")
        XCTAssertTrue(app.buttons["Pay"].exists)
    }
    func testTransferTimeoutRetryRepeatAndValidation() {
        tap("Demo controls"); tap("Network timeout"); tap("Start at home")
        tap("Pay"); tap("Demo Studio SRL")
        tap("Review payment"); tap("Sign payment"); tap("Confirm demo authentication")
        XCTAssertTrue(app.staticTexts["Payment status pending"].exists)
        tap("Retry demo payment"); tap("Confirm demo authentication")
        XCTAssertTrue(app.staticTexts["Payment processed"].exists)
        tap("Go to payments"); tap("Latest demo payment"); tap("Repeat payment")
        XCTAssertTrue(app.staticTexts["Payment details"].exists)
    }
    func testPrivacyControls() {
        tap("Demo controls"); tap("Pause Session Replay")
        XCTAssertTrue(app.buttons["Resume Session Replay"].exists)
        tap("Resume Session Replay"); tap("Enable collection"); tap("Disable all collection")
        XCTAssertTrue(app.buttons["Enable collection"].exists)
    }
    func testLiveReplaySmoke() {
        app.terminate(); app.launchArguments = []; app.launch()
        tap("Demo controls"); tap("Use historical demo customer")
        let home = XCTAttachment(screenshot: app.screenshot()); home.name = "BT Go Home"; home.lifetime = .keepAlways; add(home)
        tap("Pay"); tap("Demo Studio SRL")
        let details = XCTAttachment(screenshot: app.screenshot()); details.name = "BT Go Transfer Details"; details.lifetime = .keepAlways; add(details)
        tap("Review payment"); tap("Sign payment"); tap("Confirm demo authentication")
        XCTAssertTrue(app.staticTexts["Payment processed"].exists)
        tap("Demo controls"); tap("Flush events and replay")
        // Wait for the SDK upload interval while keeping the app active.
        RunLoop.current.run(until: Date().addingTimeInterval(8))
    }

}
