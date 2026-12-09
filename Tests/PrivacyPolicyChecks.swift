import Foundation
@main struct PrivacyPolicyChecks {
    static func main() {
        let unsafe: [String: Any] = ["iban": "CANARY_SECRET_IBAN", "pin": "CANARY_SECRET_PIN", "otp": "CANARY_SECRET_OTP", "full_name": "CANARY_SECRET_NAME", "amount": 1234.56, "payment_description": "CANARY_SECRET_DESCRIPTION", "transfer_id": "trf_demo_001", "amount_band": "500_2000", EventPolicy.replayKey: "device/session"]
        let clean = EventPolicy.sanitize(unsafe, autocaptured: false)
        precondition(clean.count == 3 && clean["transfer_id"] as? String == "trf_demo_001")
        let auto = EventPolicy.sanitize(["[Amplitude] Target Text": "CANARY_SECRET_IBAN", "[Amplitude] Target Accessibility Label": "CANARY_SECRET_NAME", "[Amplitude] Target Accessibility Identifier": "demo.review_payment", EventPolicy.replayKey: "device/session"], autocaptured: true)
        precondition(auto.count == 2 && auto["control_id"] as? String == "demo.review_payment")
        let invalid = EventPolicy.sanitize(["[Amplitude] Target Accessibility Identifier": "customer.private@example.invalid"], autocaptured: true)
        precondition(invalid.isEmpty)
        let exposure = EventPolicy.sanitize(["flag_key": "btgo-guided-onboarding", "variant": "treatment", "experiment_key": "exp-1", "iban": "CANARY_SECRET_IBAN"], autocaptured: false)
        precondition(exposure.count == 3 && exposure["experiment_key"] as? String == "exp-1")
        let serialized = String(data: try! JSONSerialization.data(withJSONObject: [clean, auto]), encoding: .utf8)!
        precondition(!serialized.contains("CANARY_SECRET"))
        print("PASS: custom-event allowlist, autocapture text removal, controlled IDs, replay join preservation, and sensitive canary exclusion.")
    }
}
