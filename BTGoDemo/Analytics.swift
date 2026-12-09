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
            analyticsConfig: AnalyticsConfig(flushQueueSize: 10, flushIntervalMillis: 5000,
                callback: { [weak self] _, code, _ in
                    DispatchQueue.main.async { self?.status = code == 200 ? "Events accepted (HTTP 200)" : "Upload response: \(code)" }
                }, trackingOptions: tracking,
                autocapture: [.sessions, .appLifecycles, .screenViews, .elementInteractions, .frustrationInteractions],
                enableAutoCaptureRemoteConfig: false),
            experimentConfig: ExperimentPlugin.Config(fetchTimeoutMillis: 4000, retryFetchOnFailure: false,
                automaticExposureTracking: false, automaticFetchOnAmplitudeIdentityChange: false),
            sessionReplayConfig: SessionReplayPlugin.Config(sampleRate: 1, maskLevel: .conservative,
                enableRemoteConfig: false, captureWebViews: false))
        client?.add(plugin: PrivacyPlugin())
        status = "SDK configured • awaiting upload"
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
        let stored = UserDefaults.standard.string(forKey: "demo_user_id") ?? "btgo_live_\(UUID().uuidString)"
        UserDefaults.standard.set(stored, forKey: "demo_user_id")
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
        client?.reset()
        UserDefaults.standard.removeObject(forKey: "demo_user_id")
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
