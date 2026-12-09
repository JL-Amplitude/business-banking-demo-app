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
    func testTreatmentDefersOptionalSetupUntilAfterActivation() {
        tap("Demo controls"); tap("Preview treatment"); tap("Back to scenario")
        tap("Open a business account")
        XCTAssertTrue(app.staticTexts["Step 1 of 18 • Your business account"].exists)
        XCTAssertTrue(app.staticTexts["Before you begin"].exists)
        for _ in 0..<3 { tap("Continue") }
        XCTAssertTrue(app.staticTexts["Glare-free capture"].exists)
        let capture = XCTAttachment(screenshot: app.screenshot()); capture.name = "Treatment document guidance"; capture.lifetime = .keepAlways; add(capture)
        tap("Capture document")
        for _ in 0..<13 { tap("Continue") }
        tap("Sign and confirm account"); tap("Go to my account")
        XCTAssertTrue(app.buttons["Finish optional setup"].exists)
        tap("Finish optional setup")
        XCTAssertTrue(app.staticTexts["Optional preferences • Your account is already active"].exists)
        tap("Do this later"); tap("Finish optional setup"); tap("Save optional preferences")
        XCTAssertFalse(app.buttons["Finish optional setup"].exists)
    }
    func testLiveExperimentExposureAndCompletion() {
        app.terminate(); app.launchArguments = []; app.launch()
        tap("Demo controls"); tap("Remote 50/50"); tap("Back to scenario"); tap("Open a business account")
        XCTAssertTrue(app.buttons["Continue"].waitForExistence(timeout: 15))
        // Both actual remote variants must retain all mandatory steps and reach activation.
        for _ in 0..<23 {
            if app.buttons["Sign and confirm account"].exists { break }
            if app.buttons["Capture document"].exists { tap("Capture document") } else { tap("Continue") }
        }
        tap("Sign and confirm account")
        XCTAssertTrue(app.staticTexts["Welcome to BT Go"].exists)
        tap("Go to my account"); tap("Demo controls")
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", "remote •")).firstMatch.exists)
        tap("Flush events and replay")
        app.terminate(); app.launchArguments = []; app.launch()
        tap("Log in to demo"); tap("Unlock demo")
        tap("Pay"); tap("Demo Studio SRL"); tap("Review payment"); tap("Sign payment"); tap("Confirm demo authentication")
        XCTAssertTrue(app.staticTexts["Payment processed"].exists)
        tap("Demo controls")
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", "remote •")).firstMatch.exists)
        tap("Flush events and replay")
        RunLoop.current.run(until: Date().addingTimeInterval(8))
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

/// Invoked only by replaybot.sh. Normal test runs skip this live-data generator.
final class BTGoReplayBotTests: XCTestCase {
    private struct Actor: Decodable {
        let persona: String
        let scenario: String
        let deviceID: String
        let userID: String
        let experimentMode: String
    }
    private struct Plan: Decodable {
        let runID: String
        let actors: [Actor]
        let pauseSeconds: Double
        let settleSeconds: Double
    }
    private var app: XCUIApplication!
    private var pauseSeconds = 1.0
    private func pause(_ multiplier: Double = 1) {
        RunLoop.current.run(until: Date().addingTimeInterval(pauseSeconds * multiplier))
    }
    private func tap(_ text: String) {
        let element = app.buttons[text].firstMatch
        XCTAssertTrue(element.waitForExistence(timeout: 12), "Missing action: " + text)
        for _ in 0..<12 { if element.isHittable { break }; app.swipeUp() }
        XCTAssertTrue(element.isHittable, "Action not visible: " + text)
        element.tap(); pause()
    }
    private func attach(_ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name; attachment.lifetime = .keepAlways; add(attachment)
    }
    private func transfer(_ scenario: String) {
        tap("Pay"); tap("Demo Studio SRL"); tap("Review payment"); pause(2)
        tap("Sign payment"); tap("Confirm demo authentication")
        if scenario.contains("timeout") {
            XCTAssertTrue(app.staticTexts["Payment status pending"].exists)
            pause(4); attach("Pending payment status")
            if scenario == "transfer_timeout_abandon" {
                tap("Leave payment"); return
            }
            tap("Check payment status"); pause(3)
            tap("Retry demo payment"); tap("Review payment"); tap("Sign payment"); tap("Confirm demo authentication")
        }
        XCTAssertTrue(app.staticTexts["Payment processed"].exists)
        pause(2)
        if scenario == "transfer_repeat" {
            tap("Go to payments"); tap("Latest demo payment"); pause(2)
            tap("Repeat payment"); tap("Review payment"); tap("Sign payment"); tap("Confirm demo authentication")
            XCTAssertTrue(app.staticTexts["Payment processed"].exists)
        }
    }
    func testGenerateSessions() throws {
        guard let raw = ProcessInfo.processInfo.environment["BTGO_REPLAY_BOT_CONFIG_JSON"], let data = raw.data(using: .utf8) else {
            throw XCTSkip("Live replay bot runs only through replaybot.sh.")
        }
        let plan = try JSONDecoder().decode(Plan.self, from: data)
        continueAfterFailure = false; pauseSeconds = plan.pauseSeconds
        for actor in plan.actors {
            try XCTContext.runActivity(named: actor.persona + " • " + actor.scenario) { _ in
                app = XCUIApplication()
                app.launchArguments = ["--replay-bot"]
                app.launchEnvironment = ["BTGO_REPLAY_BOT_RUN_ID": plan.runID,
                    "BTGO_REPLAY_BOT_PERSONA": actor.persona, "BTGO_REPLAY_BOT_SCENARIO": actor.scenario,
                    "BTGO_REPLAY_BOT_DEVICE_ID": actor.deviceID, "BTGO_REPLAY_BOT_USER_ID": actor.userID,
                    "BTGO_REPLAY_BOT_EXPERIMENT_MODE": actor.experimentMode]
                app.launch(); pause(2)
                if actor.scenario.hasPrefix("onboarding") {
                    tap("Open a business account")
                    XCTAssertTrue(app.buttons["Continue"].waitForExistence(timeout: 15))
                    var abandoned = false
                    for _ in 0..<24 {
                        if app.buttons["Sign and confirm account"].exists { break }
                        if app.buttons["Capture document"].exists {
                            pause(2); tap("Capture document")
                            if actor.scenario.contains("glare") {
                                XCTAssertTrue(app.staticTexts["We could not read the document. Avoid reflections and try again."].exists)
                                pause(4); attach(actor.persona + " document glare")
                                if actor.scenario == "onboarding_glare_abandon" {
                                    tap("Save and exit"); abandoned = true; break
                                }
                                tap("Capture document")
                            }
                        } else { tap("Continue") }
                    }
                    if !abandoned {
                        tap("Sign and confirm account")
                        XCTAssertTrue(app.staticTexts["Welcome to BT Go"].exists)
                        pause(2); tap("Go to my account")
                        if app.buttons["Finish optional setup"].exists {
                            tap("Finish optional setup"); pause(2)
                            tap(actor.scenario == "onboarding_success" ? "Save optional preferences" : "Do this later")
                        }
                        if actor.scenario == "onboarding_success" { transfer("transfer_success") }
                    }
                } else {
                    tap("Log in to demo"); tap("Unlock demo"); transfer(actor.scenario)
                }
                tap("Demo controls"); tap("Finish bot session")
                RunLoop.current.run(until: Date().addingTimeInterval(plan.settleSeconds))
                tap("Flush events and replay"); pause(2)
                let diagnostic = app.staticTexts["replay_bot_diagnostics"]
                XCTAssertTrue(diagnostic.exists)
                let raw = diagnostic.label
                let diagnosticData = try XCTUnwrap(raw.data(using: .utf8))
                let values = try XCTUnwrap(JSONSerialization.jsonObject(with: diagnosticData) as? [String: Any])
                XCTAssertEqual(values["actual_sdk_device_id"] as? String, actor.deviceID)
                XCTAssertGreaterThan((values["actual_sdk_session_id"] as? NSNumber)?.int64Value ?? -1, 0)
                if actor.scenario.hasPrefix("onboarding") {
                    XCTAssertEqual(values["actual_experiment_mode"] as? String, actor.experimentMode == "remote" ? "remote" : "preview")
                }
                let report = XCTAttachment(data: diagnosticData, uniformTypeIdentifier: "public.json")
                report.name = "ReplayBot-" + actor.persona + ".json"; report.lifetime = .keepAlways; add(report)
                attach(actor.persona + " completed")
                app.terminate()
            }
        }
    }
}
