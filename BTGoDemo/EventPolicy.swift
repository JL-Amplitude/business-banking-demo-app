import Foundation

/// A deny-by-default payload boundary. Replay masking is configured independently.
enum EventPolicy {
    static let replayKey = "[Amplitude] Session Replay ID"
    static let allowed: Set<String> = [
        "onboarding_id", "step_name", "step_index", "attempt_number", "package_name", "entry_point",
        "error_code", "recoverable", "latency_ms", "verification_type", "duration_seconds",
        "transfer_id", "processing_type", "currency", "amount_band", "is_repeat", "beneficiary_type",
        "network_type", "payment_provider", "exit_reason", "retry_reason", "field_name", "transfer_status",
        "authentication_method", "authentication_attempt", "verification_provider", "screen_name",
        "feedback_text", "feedback_rating", "product_area", "replay_enabled", "demo_data", "data_source",
        "tracking_plan_version", "flag_key", "variant", "experiment_key", "experiment_variant",
        "experiment_mode", "experiment_dataset", "required_checks_passed", "within_24h", "within_7d",
        "step_count", replayKey
    ]
    static func sanitize(_ properties: [String: Any], autocaptured: Bool) -> [String: Any] {
        if autocaptured {
            var result: [String: Any] = [:]
            // Preserve the SDK-generated replay join key, never manufacture one.
            result[replayKey] = properties[replayKey]
            if let id = properties["[Amplitude] Target Accessibility Identifier"] as? String,
               id.hasPrefix("demo."), id.range(of: "^[a-z0-9._]+$", options: .regularExpression) != nil {
                result["control_id"] = id
            }
            return result
        }
        return properties.filter { allowed.contains($0.key) }
    }
}
