import Foundation
import AmplitudeUnified

/// One assignment per onboarding intent. Preview never contributes experiment exposures or metrics.
final class OnboardingExperiment {
    static let shared = OnboardingExperiment()
    static let key = "btgo-guided-onboarding"
    static let optionalSteps: Set<String> = ["Before You Start", "Card Delivery", "Account Alerts"]
    static let requiredSteps: Set<String> = ["Company Identifier", "Personal Details", "Terms and Consents",
        "Identity Document", "Video Verification", "Security PIN", "Company Contact", "SMS Verification",
        "Email Verification", "Company Details", "Registered Office", "Annual Turnover", "Source of Funds",
        "Business Operations", "Trading Countries", "Account Currencies", "Business Package", "Document Signing"]
    var preview: String?
    private(set) var variant = "control"
    private(set) var mode = "fallback"
    private var exposed = false
    private(set) var completed: Set<String> = []
    private var verified: Set<String> = []
    private(set) var pendingSetup = false
    private var activatedAt: Date?
    private var firstTransfer = false
    private var intentID = ""
    private var intentStarted = Date()
    private let storageKey = ReplayBotContext.current.map { "btgo_onboarding_experiment_" + $0.instanceName } ?? "btgo_onboarding_experiment_v1"
    private init() {
        guard let state = UserDefaults.standard.dictionary(forKey: storageKey),
              state["mode"] as? String == "remote", let savedVariant = state["variant"] as? String,
              ["control", "treatment"].contains(savedVariant), let id = state["intent_id"] as? String,
              let timestamp = state["intent_started"] as? Double else { return }
        variant = savedVariant; mode = "remote"; intentID = id; intentStarted = Date(timeIntervalSince1970: timestamp)
        exposed = state["exposed"] as? Bool ?? false
        completed = Set(state["completed"] as? [String] ?? []); verified = Set(state["verified"] as? [String] ?? [])
        pendingSetup = state["pending_setup"] as? Bool ?? false; firstTransfer = state["first_transfer"] as? Bool ?? false
        if let activation = state["activated_at"] as? Double { activatedAt = Date(timeIntervalSince1970: activation) }
    }
    private func persist() {
        guard mode == "remote" else { return }
        var state: [String: Any] = ["mode": mode, "variant": variant, "intent_id": intentID,
            "intent_started": intentStarted.timeIntervalSince1970, "exposed": exposed,
            "completed": Array(completed), "verified": Array(verified), "pending_setup": pendingSetup, "first_transfer": firstTransfer]
        if let activatedAt { state["activated_at"] = activatedAt.timeIntervalSince1970 }
        UserDefaults.standard.set(state, forKey: storageKey)
    }
    var treatment: Bool { variant == "treatment" }
    var summary: String { "\(mode) • \(variant) • 100% eligible, 50/50 remote allocation" }
    func reset() {
        UserDefaults.standard.removeObject(forKey: storageKey)
        variant = "control"; mode = "fallback"; exposed = false; completed = []; verified = []
        pendingSetup = false; activatedAt = nil; firstTransfer = false; intentID = ""; intentStarted = Date()
    }
    func resolve(intent: String, completion: @escaping () -> Void) {
        intentID = intent; intentStarted = Date()
        if let preview { variant = preview; mode = "preview"; completion(); return }
        guard Analytics.shared.enabled, let client = Analytics.shared.client?.experiment else { completion(); return }
        client.fetch(user: nil) { [weak self] fetched, error in
            DispatchQueue.main.async {
                guard let self else { return }
                // Ignore cached assignment on failure. A fallback is not an exposure.
                if error == nil, let value = fetched.variant(Self.key).value, ["control", "treatment"].contains(value) {
                    self.variant = value; self.mode = "remote"
                }
                completion()
            }
        }
    }
    var properties: [String: Any] {
        ["experiment_key": Self.key, "experiment_variant": variant, "experiment_mode": mode,
         "experiment_dataset": "live", "onboarding_id": intentID]
    }
    func expose() {
        guard !exposed, mode == "remote" else { return }
        exposed = true
        // Called only after the assigned onboarding screen is rendered, while still anonymous.
        Analytics.shared.client?.experiment?.exposure(key: Self.key)
        Analytics.shared.client?.identify(identify: Identify().set(property: "[Experiment] " + Self.key, value: variant))
        metric("Onboarding Started"); persist()
    }
    func metric(_ name: String, _ extra: [String: Any] = [:]) {
        guard exposed, mode == "remote" else { return }
        Analytics.shared.track("[Experiment Demo] " + name, properties.merging(extra) { _, b in b })
    }
    func stepCompleted(_ step: String) {
        defer { persist() }
        completed.insert(step)
        if ["Identity Document", "Video Verification"].contains(step) {
            verified.insert(step)
            if verified.count == 2 { metric("Verification Completed", ["within_24h": Date().timeIntervalSince(intentStarted) <= 86400]) }
        }
    }
    var requiredChecksPassed: Bool { Self.requiredSteps.isSubset(of: completed) }
    func activate(duration: Int) {
        activatedAt = Date(); pendingSetup = treatment
        defer { persist() }
        metric("Onboarding Completed", ["duration_seconds": duration, "required_checks_passed": requiredChecksPassed,
            "within_24h": Date().timeIntervalSince(intentStarted) <= 86400])
        if !requiredChecksPassed { metric("Required Checks Missing") }
        if !treatment { metric("Optional Setup Completed", ["within_7d": true]) }
    }
    func finishSetup() { pendingSetup = false; defer { persist() }; metric("Optional Setup Completed", ["within_7d": Date().timeIntervalSince(intentStarted) <= 604800]) }
    func transferCompleted() {
        guard activatedAt != nil, !firstTransfer else { return }; firstTransfer = true; defer { persist() }
        metric("First Transfer Completed", ["within_7d": Date().timeIntervalSince(intentStarted) <= 604800])
    }
}
