import Foundation
import AmplitudeUnified

/// Privacy applies independently to event payloads and to replay pixels.
final class PrivacyPlugin: Plugin {
    let type = PluginType.enrichment
    func execute(event: BaseEvent) -> BaseEvent? {
        var properties = EventPolicy.sanitize(event.eventProperties ?? [:], autocaptured: event.eventType.hasPrefix("[Amplitude]"))
        properties["demo_data"] = true
        properties["data_source"] = "ios_demo"
        properties["tracking_plan_version"] = "1.0"
        properties["screen_name"] = Analytics.shared.screen
        if let bot = ReplayBotContext.current { properties.merge(bot.properties) { _, value in value } }
        event.eventProperties = properties
        event.ip = "0.0.0.0"
        event.idfv = nil
        event.idfa = nil
        return event
    }
}
final class Analytics {
    static let shared = Analytics()
    private(set) var client: Amplitude?
    var screen = "Welcome"
    private(set) var recent: [String] = []
    private(set) var enabled = true
    private(set) var replayEnabled = true
    var status = "Configuration required"
    func configure() {
        guard let key = Bundle.main.object(forInfoDictionaryKey: "AmplitudeAPIKey") as? String,
              !key.isEmpty, !key.contains("$("), !key.contains("YOUR_") else { return }
        let zone = Bundle.main.object(forInfoDictionaryKey: "AmplitudeServerZone") as? String
        let tracking = TrackingOptions().disableTrackIpAddress().disableTrackIDFV().disableTrackCity().disableTrackDMA()
        client = Amplitude(apiKey: key, serverZone: zone == "EU" ? .EU : .US,
            instanceName: ReplayBotContext.current?.instanceName ?? "$default_instance",
            analyticsConfig: AnalyticsConfig(flushQueueSize: 10, flushIntervalMillis: 5000,
                callback: { [weak self] _, code, _ in
                    DispatchQueue.main.async { self?.status = code == 200 ? "Events accepted (HTTP 200)" : "Upload response: \(code)" }
                }, trackingOptions: tracking,
                autocapture: [.sessions, .appLifecycles, .screenViews, .elementInteractions, .frustrationInteractions],
                enableAutoCaptureRemoteConfig: false, deviceId: ReplayBotContext.current?.deviceID),
            experimentConfig: ExperimentPlugin.Config(fetchTimeoutMillis: 4000, retryFetchOnFailure: false,
                automaticExposureTracking: false, automaticFetchOnAmplitudeIdentityChange: false),
            sessionReplayConfig: SessionReplayPlugin.Config(sampleRate: 1, maskLevel: .conservative,
                enableRemoteConfig: false, captureWebViews: false))
        client?.add(plugin: PrivacyPlugin())
        status = "SDK configured • awaiting upload"
        if let bot = ReplayBotContext.current {
            let identify = Identify()
            for (name, value) in bot.properties { identify.set(property: name, value: value) }
            client?.identify(identify: identify)
        }
        track("Demo Opened")
    }
    func view(_ name: String) {
        screen = name
        track("Screen Viewed", ["screen_name": name])
    }
    func track(_ name: String, _ properties: [String: Any] = [:]) {
        // Call sites pass only controlled categorical values and opaque attempt IDs.
        recent.insert(name, at: 0)
        recent = Array(recent.prefix(16))
        client?.track(eventType: name, eventProperties: properties.merging([
            "demo_data": true, "data_source": "ios_demo", "tracking_plan_version": "1.0",
            "screen_name": screen, "network_type": "wifi", "verification_provider": "demo_identity_v1"
        ]) { a, _ in a })
    }
    func login(newAccount: Bool = false, properties: [String: Any] = [:]) {
        // Preserve the anonymous device ID at confirmation/login for identity stitching.
        let stored = ReplayBotContext.current?.userID ?? UserDefaults.standard.string(forKey: "demo_user_id") ?? "btgo_live_\(UUID().uuidString)"
        if ReplayBotContext.current == nil { UserDefaults.standard.set(stored, forKey: "demo_user_id") }
        client?.setUserId(userId: stored)
        client?.identify(identify: Identify().set(property: "customer_type", value: "small_business")
            .set(property: "demo_data", value: true).set(property: "account_role", value: "owner"))
        track(newAccount ? "Onboarding Completed" : "Login Completed", properties.merging(["authentication_method": "demo_pin"]) { a, _ in a })
    }
    var identityDescription: String { client?.getUserId() ?? "Anonymous device" }
    func useHistoricalCustomer() {
        OnboardingExperiment.shared.reset()
        client?.reset()
        UserDefaults.standard.set("btgo_customer_00_000", forKey: "demo_user_id")
        login()
    }
    func newProspect() {
        OnboardingExperiment.shared.reset()
        client?.experiment?.clear()
        if ReplayBotContext.current == nil {
            client?.reset()
            UserDefaults.standard.removeObject(forKey: "demo_user_id")
        } else {
            // A bot actor already has a fresh SDK namespace, device and session.
            client?.setUserId(userId: nil)
        }
        track("Demo Identity Reset")
    }
    func setCollection(_ value: Bool) { enabled = value; client?.optOut = !value }
    func setReplay(_ value: Bool) {
        replayEnabled = value
        if value { client?.sessionReplay?.start() } else { client?.sessionReplay?.stop() }
        track("Replay Preference Changed", ["replay_enabled": value])
    }
    func restricted(_ value: Bool) {
        if value { client?.sessionReplay?.stop() }
        else if replayEnabled { client?.sessionReplay?.start() }
    }
    func flush() { client?.flush(); client?.sessionReplay?.flush() }
}

/// Simulator-only automation inputs. All metadata is synthetic and explicitly labeled.
struct ReplayBotContext {
    let runID: String
    let persona: String
    let scenario: String
    let deviceID: String
    let userID: String
    let experimentMode: String
    var instanceName: String { "replay_bot_" + runID + "_" + persona }
    var preview: String? { experimentMode == "remote" ? nil : experimentMode }
    var failureMode: String {
        switch scenario {
        case "onboarding_glare_recovery", "onboarding_glare_abandon": return "Document glare"
        case "transfer_timeout_retry", "transfer_timeout_abandon": return "Network timeout"
        default: return "Success"
        }
    }
    var properties: [String: Any] {
        ["replay_bot": true, "replay_bot_run_id": runID, "replay_bot_persona": persona,
         "replay_bot_scenario": scenario, "replay_bot_experiment_mode": experimentMode]
    }
    static let current: ReplayBotContext? = {
        #if DEBUG && targetEnvironment(simulator)
        let process = ProcessInfo.processInfo
        guard process.arguments.contains("--replay-bot") else { return nil }
        let environment = process.environment
        func value(_ key: String) -> String? {
            guard let text = environment["BTGO_REPLAY_BOT_" + key],
                  text.range(of: "^[a-zA-Z0-9_]{1,140}$", options: .regularExpression) != nil else { return nil }
            return text
        }
        guard let run = value("RUN_ID"), let persona = value("PERSONA"), let scenario = value("SCENARIO"),
              let device = value("DEVICE_ID"), let user = value("USER_ID"), let mode = value("EXPERIMENT_MODE"),
              device.hasPrefix("btgo_replay_device_"), user.hasPrefix("btgo_"),
              ["remote", "control", "treatment"].contains(mode),
              ["onboarding_success", "onboarding_glare_recovery", "onboarding_glare_abandon",
               "transfer_success", "transfer_timeout_retry", "transfer_timeout_abandon", "transfer_repeat"].contains(scenario)
        else { return nil }
        return ReplayBotContext(runID: run, persona: persona, scenario: scenario, deviceID: device, userID: user, experimentMode: mode)
        #else
        return nil
        #endif
    }()
}
