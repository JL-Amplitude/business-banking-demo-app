import UIKit
import AmplitudeUnified

private let navy = UIColor(red: 0.045, green: 0.08, blue: 0.29, alpha: 1)
private let blue = UIColor(red: 0.28, green: 0.48, blue: 1, alpha: 1)
private let canvas = UIColor(red: 0.96, green: 0.97, blue: 0.985, alpha: 1)

private final class ActionButton: UIButton {
    var handler: (() -> Void)?
    @objc func performTap() { handler?() }
}

/// All banking operations are local simulations. No real credentials or banking APIs.
final class BankingController: UIViewController {
    private var botSessionMarked = false
    private var stack = UIStackView()
    private var scroll = UIScrollView()
    private var footer = UIStackView()
    private var page = "Welcome"
    private var onboardingIndex = 0
    private var onboardingID = UUID().uuidString
    private var transferID = UUID().uuidString
    private var transferStep = 0
    private var attempt = 0
    private var authenticationAttempt = 0
    private var repeatPayment = false
    private var failed = false
    private var paymentMode = "instant"
    private var fieldValues: [String: String] = [:]
    private var amountField: UITextField?
    private var outcome = "Success"
    private var started = Date()
    private var onboardingAttempt = 0
    private var validationLabel: UILabel?
    private var selectedBeneficiary = "Demo Studio SRL"
    private var selectedPackage = "Business Start"
    private let controlSteps = [
        "Before You Start", "Company Identifier", "Personal Details", "Terms and Consents",
        "Identity Document", "Video Verification", "Security PIN", "Company Contact",
        "SMS Verification", "Email Verification", "Company Details", "Registered Office",
        "Annual Turnover", "Source of Funds", "Business Operations", "Trading Countries",
        "Account Currencies", "Business Package", "Card Delivery", "Account Alerts", "Document Signing"
    ]
    private var onboardingSteps: [String] {
        OnboardingExperiment.shared.treatment ? controlSteps.filter { !OnboardingExperiment.optionalSteps.contains($0) } : controlSteps
    }
    override func viewDidLoad() {
        super.viewDidLoad()
        if ProcessInfo.processInfo.arguments.contains("--ui-testing") { Analytics.shared.setCollection(false) }
        if ProcessInfo.processInfo.arguments.contains("--ui-testing") { OnboardingExperiment.shared.preview = "control" }
        if let bot = ReplayBotContext.current {
            outcome = bot.failureMode
            OnboardingExperiment.shared.preview = bot.preview
        }
        welcome()
    }
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        guard ReplayBotContext.current != nil, !botSessionMarked else { return }
        botSessionMarked = true
        // Wait for the first visible replay frame before the searchable run marker.
        DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
            Analytics.shared.track("Replay Bot Session Started")
        }
    }
    private func render(_ name: String, subtitle: String? = nil, dark: Bool = false) {
        page = name
        view.subviews.forEach { $0.removeFromSuperview() }
        Analytics.shared.restricted(["Video Verification", "Security PIN", "SMS Verification", "Email Verification", "Authorize payment"].contains(name))
        Analytics.shared.view(name)
        view.backgroundColor = dark ? navy : canvas
        stack = UIStackView(); stack.axis = .vertical; stack.spacing = 18
        stack.translatesAutoresizingMaskIntoConstraints = false
        scroll = UIScrollView(); scroll.translatesAutoresizingMaskIntoConstraints = false
        scroll.keyboardDismissMode = .onDrag
        view.addSubview(scroll); scroll.addSubview(stack)
        footer = UIStackView(); footer.axis = .vertical; footer.spacing = 10
        footer.translatesAutoresizingMaskIntoConstraints = false; view.addSubview(footer)
        NSLayoutConstraint.activate([
            scroll.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor, constant: 12),
            scroll.leadingAnchor.constraint(equalTo: view.leadingAnchor), scroll.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: footer.topAnchor, constant: -12),
            stack.topAnchor.constraint(equalTo: scroll.contentLayoutGuide.topAnchor),
            stack.leadingAnchor.constraint(equalTo: scroll.contentLayoutGuide.leadingAnchor, constant: 24),
            stack.trailingAnchor.constraint(equalTo: scroll.contentLayoutGuide.trailingAnchor, constant: -24),
            stack.bottomAnchor.constraint(equalTo: scroll.contentLayoutGuide.bottomAnchor, constant: -20),
            stack.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -48),
            footer.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 24),
            footer.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -24),
            footer.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -8)
        ])
        let bar = UIStackView(); bar.distribution = .equalSpacing
        let brand = label("bt Go", size: 23, weight: .heavy, color: dark ? .white : navy)
        bar.addArrangedSubview(brand)
        bar.addArrangedSubview(button("Demo controls", secondary: true) { [weak self] in self?.controls() })
        stack.addArrangedSubview(bar)
        stack.addArrangedSubview(label("BUSINESS. BANKING. ALL INCLUSIVE.", size: 10, weight: .bold, color: dark ? .systemGray3 : .secondaryLabel))
        stack.addArrangedSubview(label(name, size: 32, weight: .bold, color: dark ? .white : navy))
        if let subtitle { stack.addArrangedSubview(label(subtitle, size: 15, color: dark ? .systemGray3 : .secondaryLabel)) }
        let disclaimer = label("DEMO • Synthetic data • No real banking", size: 10, color: dark ? .systemGray3 : .secondaryLabel)
        footer.addArrangedSubview(disclaimer)
    }
    private func label(_ text: String, size: CGFloat = 16, weight: UIFont.Weight = .regular, color: UIColor = navy, sensitive: Bool = false) -> UILabel {
        let label = UILabel(); label.text = text; label.numberOfLines = 0
        label.font = .systemFont(ofSize: size, weight: weight); label.textColor = color
        // Only developer-authored static copy is unmasked. Dynamic account values stay blocked.
        label.amp_isBlocked = sensitive
        return label
    }
    private func button(_ title: String, secondary: Bool = false, action: @escaping () -> Void) -> UIButton {
        let button = ActionButton(type: .system)
        var config = secondary ? UIButton.Configuration.bordered() : UIButton.Configuration.filled()
        config.title = title; config.baseBackgroundColor = secondary ? .white : blue
        config.baseForegroundColor = secondary ? blue : .white
        config.cornerStyle = .medium
        config.contentInsets = NSDirectionalEdgeInsets(top: 15, leading: 14, bottom: 15, trailing: 14)
        button.configuration = config
        button.accessibilityIdentifier = "demo." + title.lowercased().replacingOccurrences(of: " ", with: "_")
        button.amp_isBlocked = false
        button.handler = action
        button.addTarget(button, action: #selector(ActionButton.performTap), for: .touchUpInside)
        return button
    }
    private func cta(_ title: String, secondary: Bool = false, _ action: @escaping () -> Void) {
        footer.addArrangedSubview(button(title, secondary: secondary, action: action))
    }
    private func card(_ heading: String, _ detail: String, icon: String = "building.2", sensitive: Bool = false) {
        let box = UIStackView(); box.axis = .vertical; box.spacing = 12
        box.backgroundColor = .white; box.layer.cornerRadius = 18
        box.isLayoutMarginsRelativeArrangement = true
        box.layoutMargins = UIEdgeInsets(top: 20, left: 20, bottom: 20, right: 20)
        let symbol = UIImageView(image: UIImage(systemName: icon)); symbol.tintColor = blue
        symbol.contentMode = .scaleAspectFit; symbol.heightAnchor.constraint(equalToConstant: 30).isActive = true
        box.addArrangedSubview(symbol)
        box.addArrangedSubview(label(heading, size: 18, weight: .semibold, sensitive: sensitive))
        box.addArrangedSubview(label(detail, size: 14, color: .secondaryLabel, sensitive: sensitive))
        stack.addArrangedSubview(box)
    }
    @discardableResult private func field(_ title: String, value: String, secure: Bool = false) -> UITextField {
        stack.addArrangedSubview(label(title, size: 12, weight: .semibold))
        let input = UITextField(); input.borderStyle = .roundedRect; input.text = fieldValues[title] ?? value
        input.font = .systemFont(ofSize: 17); input.isSecureTextEntry = secure
        input.accessibilityIdentifier = "sensitive_input"; input.amp_isBlocked = true
        input.autocorrectionType = .no
        input.addAction(UIAction { [weak self, weak input] _ in self?.fieldValues[title] = input?.text }, for: .editingChanged)
        input.heightAnchor.constraint(equalToConstant: 50).isActive = true
        stack.addArrangedSubview(input)
        return input
    }
    private func info(_ message: String, error: Bool = false) {
        let text = label(message, size: 14, color: error ? .systemRed : blue)
        text.accessibilityIdentifier = "validation_message"; stack.addArrangedSubview(text)
    }
    private func welcome() {
        render("Your business\ndeserves the best start", subtitle: "Business banking that moves with you.", dark: true)
        card("Your business, in one place", "Accounts, payments, invoices and business cards. Built around your day.", icon: "building.2.crop.circle.fill")
        card("Open your account online", "A guided application, identity verification and digital signing.", icon: "person.crop.rectangle.badge.checkmark")
        cta("Open a business account") { [weak self] in
            guard let self else { return }
            Analytics.shared.newProspect(); self.onboardingID = UUID().uuidString; self.onboardingIndex = 0; self.onboardingAttempt = 0; self.started = Date()
            Analytics.shared.track("Onboarding Started", ["onboarding_id": self.onboardingID, "entry_point": "welcome"])
            self.render("Preparing your application", subtitle: "Finding your guided onboarding experience…")
            OnboardingExperiment.shared.resolve(intent: self.onboardingID) { [weak self] in
                self?.onboarding(); OnboardingExperiment.shared.expose()
            }
        }
        cta("Log in to demo", secondary: true) { [weak self] in self?.login() }
    }
    private func login() {
        render("Welcome back", subtitle: "Use the prefilled demo PIN.", dark: true)
        field("Security PIN", value: "123456", secure: true)
        cta("Unlock demo") { [weak self] in Analytics.shared.login(); self?.home() }
        cta("Back", secondary: true) { [weak self] in self?.welcome() }
    }
    private func home() {
        render("Your business at a glance", subtitle: "Demo Studio SRL • Current account", dark: true)
        card("Available balance", "51,200.00 RON\nDEMO ACCOUNT • •••• 2401", icon: "creditcard.fill", sensitive: true)
        let quick = UIStackView(); quick.spacing = 10; quick.distribution = .fillEqually
        quick.addArrangedSubview(button("Pay") { [weak self] in self?.beginTransfer() })
        quick.addArrangedSubview(button("Payments", secondary: true) { [weak self] in self?.payments() })
        stack.addArrangedSubview(quick)
        if OnboardingExperiment.shared.pendingSetup {
            card("Finish setting up your business", "Your account is active. Set your card delivery and optional payment alerts whenever you are ready.", icon: "checklist")
            stack.addArrangedSubview(button("Finish optional setup", secondary: true) { [weak self] in self?.optionalSetup() })
        }
        card("Business Start", "Your everyday banking, together. Accounts, cards and payments.", icon: "sparkles")
        card("Invoices & business tools", "Manage your cash flow and keep your business moving.", icon: "doc.text")
        cta("Home  •  Payments  •  Accounts  •  Cards", secondary: true) { [weak self] in self?.payments() }
    }
    private func onboarding() {
        let step = onboardingSteps[onboardingIndex]
        render(step, subtitle: "Step \(onboardingIndex + 1) of \(onboardingSteps.count) • Your business account")
        let progress = UIProgressView(progressViewStyle: .default); progress.progressTintColor = blue
        progress.progress = Float(onboardingIndex + 1) / Float(onboardingSteps.count); stack.addArrangedSubview(progress)
        Analytics.shared.track("Onboarding Step Viewed", onboardProps())
        switch step {
        case "Before You Start": card("Ready in a few steps", "Have your identity document and company details ready. You must be an authorized representative.", icon: "checklist")
        case "Company Identifier":
            if OnboardingExperiment.shared.treatment { card("Before you begin", "Have your identity document and company details ready. You must be an authorized representative.", icon: "checklist") }
            field("Company tax identifier", value: "DEMO-100024")
        case "Personal Details": field("Full name", value: "Alex Demo"); field("Email", value: "alex@example.invalid")
        case "Terms and Consents": card("Review and accept", "I accept the demo terms and privacy notice. No real account will be created.", icon: "checkmark.shield")
        case "Identity Document":
            card("Photograph your identity card", OnboardingExperiment.shared.treatment ? "Avoid direct light and reflections. Place the card on a dark surface, tilt it slightly and keep all four corners inside the frame. Preview and recapture if any detail is unclear." : "Use good lighting. Keep all four corners visible.", icon: "person.text.rectangle")
            if OnboardingExperiment.shared.treatment { card("Glare-free capture", "① Flat surface  ② No reflections  ③ All corners visible", icon: "viewfinder") }
            card("DEMO IDENTITY DOCUMENT", "Alex Demo • Document DEMO-0001", icon: "person.crop.rectangle", sensitive: true)
            info("The capture area is excluded from Session Replay.")
        case "Video Verification":
            card("Position your face in the frame", "Follow the prompts to complete the demo liveness check.", icon: "faceid", sensitive: true)
            info("Camera and face content are excluded. This demo never opens the camera.")
        case "Security PIN": field("Create PIN", value: "123456", secure: true)
        case "Company Contact": field("Business email", value: "office@example.invalid"); field("Phone", value: "+40 700 000 000")
        case "SMS Verification", "Email Verification": field("One-time verification code", value: "123456", secure: true)
        case "Company Details": field("Company name", value: "Demo Studio SRL"); card("Company type", "Limited liability company", icon: "building.2")
        case "Registered Office": field("Registered address", value: "1 Demo Street, Cluj-Napoca")
        case "Annual Turnover": card("Estimated annual turnover", "100,000–500,000 RON", icon: "chart.bar")
        case "Source of Funds": card("Source of funds", "Business revenue", icon: "briefcase")
        case "Business Operations": card("Expected operations", "Domestic supplier payments and customer collections", icon: "arrow.left.arrow.right")
        case "Trading Countries": card("Countries of operation", "Romania • European Union", icon: "globe.europe.africa")
        case "Account Currencies": card("Choose your accounts", "RON current account • EUR account", icon: "eurosign.circle")
        case "Business Package":
            for name in ["Business Start", "Business Plus"] { stack.addArrangedSubview(button("Choose \(name)", secondary: true) { [weak self] in self?.selectedPackage = name; self?.info("Package selected") }) }
        case "Card Delivery": field("Card delivery address", value: "1 Demo Street, Cluj-Napoca")
        case "Account Alerts": card("Stay informed", "Choose optional payment updates. Essential security notifications always stay enabled.", icon: "bell.badge")
        default:
            card("Review your documents", "Business account agreement\nServices and pricing\nPrivacy information", icon: "signature")
            card("DEMO CONTRACT", "Alex Demo • Demo Studio SRL • DEMO-100024", icon: "doc.richtext", sensitive: true)
        }
        cta(step == "Document Signing" ? "Sign and confirm account" : (step == "Identity Document" ? "Capture document" : "Continue")) { [weak self] in self?.completeOnboardingStep() }
        if onboardingIndex > 0 { cta("Previous step", secondary: true) { [weak self] in self?.onboardingIndex -= 1; self?.onboarding() } }
        cta("Save and exit", secondary: true) { [weak self] in
            guard let self else { return }; Analytics.shared.track("Onboarding Abandoned", self.onboardProps().merging(["exit_reason": "explicit_exit"]) { a, _ in a }); self.welcome()
        }
        // Stop replay for an entire restricted screen, in addition to blocking sensitive views.
        if ["Video Verification", "Security PIN", "SMS Verification", "Email Verification"].contains(step) { Analytics.shared.restricted(true) }
    }
    private func onboardProps() -> [String: Any] {
        ["onboarding_id": onboardingID, "step_name": onboardingSteps[onboardingIndex], "step_index": onboardingIndex + 1,
         "attempt_number": onboardingAttempt + 1, "package_name": selectedPackage,
         "experiment_variant": OnboardingExperiment.shared.variant, "experiment_mode": OnboardingExperiment.shared.mode, "step_count": onboardingSteps.count]
    }
    private func completeOnboardingStep() {
        let step = onboardingSteps[onboardingIndex]
        if step == "Identity Document", outcome == "Document glare", onboardingAttempt == 0 {
            onboardingAttempt += 1
            Analytics.shared.track("Identity Verification Failed", onboardProps().merging(["error_code": "document_glare", "recoverable": true, "latency_ms": 3200]) { a, _ in a })
            info("We could not read the document. Avoid reflections and try again.", error: true)
            if OnboardingExperiment.shared.treatment { info("Move away from direct light, tilt the card and retake the photo.") }
            return
        }
        if step == "Identity Document" || step == "Video Verification" {
            Analytics.shared.track("Identity Verification Completed", onboardProps().merging(["verification_type": step == "Identity Document" ? "document" : "liveness"]) { a, _ in a })
        }
        OnboardingExperiment.shared.stepCompleted(step)
        Analytics.shared.track("Onboarding Step Completed", onboardProps())
        if onboardingIndex == onboardingSteps.count - 1 {
            guard OnboardingExperiment.shared.requiredChecksPassed else { info("Complete all required verification, company, consent and signing steps before activation.", error: true); return }
            Analytics.shared.login(newAccount: true, properties: ["onboarding_id": onboardingID, "package_name": selectedPackage])
            Analytics.shared.track("Account Activated", ["onboarding_id": onboardingID, "duration_seconds": Int(Date().timeIntervalSince(started))])
            OnboardingExperiment.shared.activate(duration: Int(Date().timeIntervalSince(started)))
            render("Welcome to BT Go", subtitle: "Your demo account is ready.")
            card("All set for business", "Explore your account and make your first demo payment.", icon: "checkmark.seal.fill")
            cta("Go to my account") { [weak self] in self?.home() }
        } else { onboardingIndex += 1; onboardingAttempt = 0; onboarding() }
    }
    private func optionalSetup() {
        render("Finish setting up your business", subtitle: "Optional preferences • Your account is already active")
        field("Card delivery address", value: "1 Demo Street, Cluj-Napoca")
        card("Optional payment alerts", "Payment updates enabled. Essential security notifications always stay enabled.", icon: "bell.badge")
        cta("Save optional preferences") { [weak self] in OnboardingExperiment.shared.finishSetup(); self?.home() }
        cta("Do this later", secondary: true) { [weak self] in self?.home() }
    }
    private func beginTransfer() {
        transferID = UUID().uuidString; transferStep = 0; attempt = 0; authenticationAttempt = 0; failed = false; repeatPayment = false; paymentMode = "instant"; started = Date()
        Analytics.shared.track("Transfer Started", transferProps()); transfer()
    }
    private var amountBand: String {
        let amount = Double((fieldValues["Amount (RON)"] ?? "1000.00").replacingOccurrences(of: ",", with: ".")) ?? 0
        return amount < 500 ? "under_500" : (amount <= 2000 ? "500_2000" : (amount <= 10000 ? "2000_10000" : "over_10000"))
    }
    private func transferProps() -> [String: Any] {
        ["transfer_id": transferID, "attempt_number": max(1, attempt), "processing_type": paymentMode,
         "currency": "RON", "amount_band": amountBand, "authentication_attempt": authenticationAttempt, "is_repeat": repeatPayment, "beneficiary_type": "saved",
         "network_type": outcome == "Network timeout" ? "cellular" : "wifi", "payment_provider": "demo_instant_gateway"]
    }
    private func transfer() {
        switch transferStep {
        case 0:
            render("Transfer money", subtitle: "Choose a saved beneficiary")
            for name in ["Demo Studio SRL", "Demo Paper SRL", "Demo Travel SRL", "Demo Express SRL"] {
                stack.addArrangedSubview(button(name, secondary: true) { [weak self] in
                    guard let self else { return }; self.selectedBeneficiary = name
                    Analytics.shared.track("Transfer Beneficiary Selected", self.transferProps()); self.transferStep = 1; self.transfer()
                })
            }
        case 1:
            render("Payment details", subtitle: "Domestic bank transfer")
            card("From current account", "51,200.00 RON • DEMO ••••2401", icon: "creditcard", sensitive: true)
            card("Beneficiary", selectedBeneficiary + "\nDEMO ACCOUNT ••••8850", icon: "building.2", sensitive: true)
            amountField = field("Amount (RON)", value: "1000.00"); amountField?.keyboardType = .decimalPad
            field("Payment description", value: "Demo supplier invoice")
            stack.addArrangedSubview(label("Processing type", size: 12, weight: .semibold))
            let modes = UISegmentedControl(items: ["Instant", "Urgent", "Normal"])
            modes.selectedSegmentIndex = ["instant", "urgent", "normal"].firstIndex(of: paymentMode) ?? 0
            modes.amp_isBlocked = false
            modes.addAction(UIAction { [weak self, weak modes] _ in
                guard let self, let modes else { return }; self.paymentMode = ["instant", "urgent", "normal"][modes.selectedSegmentIndex]
                Analytics.shared.track("Transfer Processing Type Selected", self.transferProps())
            }, for: .valueChanged); stack.addArrangedSubview(modes)
            info("Instant • Estimated arrival in seconds • Demo fee 5.00 RON")
            cta("Review payment") { [weak self] in
                guard let self else { return }
                let amount = Double((self.amountField?.text ?? "").replacingOccurrences(of: ",", with: ".")) ?? 0
                guard amount > 0 && amount <= 51200 else {
                    Analytics.shared.track("Transfer Validation Failed", self.transferProps().merging(["error_code": amount <= 0 ? "invalid_amount" : "insufficient_funds", "field_name": "amount"]) { a, _ in a })
                    self.info("Enter an amount above zero and within the available balance.", error: true); return
                }
                Analytics.shared.track("Transfer Details Submitted", self.transferProps()); self.transferStep = 2; self.transfer()
            }
        default:
            render("Review payment", subtitle: "Check the details before signing")
            card("Amount", (fieldValues["Amount (RON)"] ?? "1000.00") + " RON", icon: "banknote", sensitive: true)
            card("Beneficiary", selectedBeneficiary + "\nDEMO ACCOUNT ••••8850", icon: "building.2", sensitive: true)
            card("Processing", paymentMode.capitalized + "\nDemo fee: 5.00 RON", icon: "bolt.circle")
            Analytics.shared.track("Transfer Review Viewed", transferProps())
            cta("Sign payment") { [weak self] in self?.authenticateTransfer() }
            cta("Edit details", secondary: true) { [weak self] in self?.transferStep = 1; self?.transfer() }
        }
        cta("Cancel transfer", secondary: true) { [weak self] in
            guard let self else { return }; Analytics.shared.track("Transfer Abandoned", self.transferProps().merging(["step_name": self.transferStep == 0 ? "beneficiary" : (self.transferStep == 1 ? "details" : "review"), "exit_reason": "explicit_exit"]) { a, _ in a }); self.home()
        }
    }
    private func authenticateTransfer() {
        authenticationAttempt += 1
        render("Authorize payment", subtitle: "Demo authentication • No real biometrics", dark: true)
        card("Confirm it's you", "This local simulation never reads biometric data.", icon: "faceid")
        Analytics.shared.track("Transfer Authentication Started", transferProps())
        cta("Confirm demo authentication") { [weak self] in
            guard let self else { return }
            if self.outcome == "Authentication failed", self.authenticationAttempt == 1 {
                Analytics.shared.track("Transfer Authentication Failed", self.transferProps().merging(["error_code": "biometric_cancelled"]) { a, _ in a })
                self.info("Authentication was cancelled. Try again or use the demo PIN.", error: true)
            } else {
                Analytics.shared.track("Transfer Authentication Completed", self.transferProps()); self.submitTransfer()
            }
        }
        cta("Use demo PIN", secondary: true) { [weak self] in self?.submitTransfer() }
        Analytics.shared.restricted(true)
    }
    private func submitTransfer() {
        attempt += 1
        Analytics.shared.track("Transfer Submitted", transferProps())
        failed = (outcome == "Network timeout" || outcome == "Bank rejected") && attempt == 1
        if failed {
            let timeout = outcome == "Network timeout"
            Analytics.shared.track("Transfer Failed", transferProps().merging(["error_code": timeout ? "gateway_timeout" : "bank_rejected", "latency_ms": timeout ? 12000 : 1800, "recoverable": true, "transfer_status": timeout ? "unknown" : "failed"]) { a, _ in a })
            render(timeout ? "Payment status pending" : "Payment not completed", subtitle: timeout ? "We couldn't confirm the result. Check status before trying again." : "The demo bank rejected this payment.")
            card("Your payment needs attention", "No real funds have moved. Review the status or try the recovery flow.", icon: "exclamationmark.triangle")
            cta("Check payment status") { [weak self] in Analytics.shared.track("Transfer Status Checked", self?.transferProps() ?? [:]); self?.paymentDetails() }
            cta("Retry demo payment", secondary: true) { [weak self] in
                guard let self else { return }; Analytics.shared.track("Transfer Retried", self.transferProps().merging(["retry_reason": "user_requested"]) { a, _ in a }); self.authenticateTransfer()
            }
            cta("Leave payment", secondary: true) { [weak self] in
                guard let self else { return }; Analytics.shared.track("Transfer Abandoned", self.transferProps().merging(["step_name": "result", "exit_reason": "after_error"]) { a, _ in a }); self.home()
            }
        } else {
            Analytics.shared.track("Transfer Completed", transferProps().merging(["duration_seconds": Int(Date().timeIntervalSince(started)), "latency_ms": 850, "transfer_status": "completed"]) { a, _ in a })
            OnboardingExperiment.shared.transferCompleted()
            render("Payment processed", subtitle: "Your demo transfer has been completed.")
            card("You're all done", "View your payment details or return to your account.", icon: "checkmark.circle.fill")
            cta("Go to payments") { [weak self] in self?.payments() }
            cta("Leave feedback", secondary: true) { [weak self] in self?.feedback() }
        }
        Analytics.shared.flush()
    }
    private func payments() {
        render("Payments", subtitle: "Transactions and signed operations")
        stack.addArrangedSubview(button("Latest demo payment", secondary: true) { [weak self] in self?.paymentDetails() })
        card("Awaiting signature", "No pending demo requests", icon: "signature")
        cta("New transfer") { [weak self] in self?.beginTransfer() }
        cta("Home", secondary: true) { [weak self] in self?.home() }
    }
    private func paymentDetails() {
        render("Payment status", subtitle: failed ? "Pending confirmation • Demo" : "Completed • Demo")
        Analytics.shared.track("Transfer Status Viewed", transferProps().merging(["transfer_status": failed ? "unknown" : "completed"]) { a, _ in a })
        card("Payment details", "1,000.00 RON\n" + selectedBeneficiary + "\nDEMO ACCOUNT ••••8850", icon: "doc.text", sensitive: true)
        card("Processing type", paymentMode.capitalized + "\nDemo fee: 5.00 RON", icon: "bolt")
        cta(failed ? "Retry demo payment" : "Repeat payment") { [weak self] in
            guard let self else { return }
            Analytics.shared.track(self.failed ? "Transfer Retried" : "Transfer Repeated", self.transferProps())
            if !self.failed { self.transferID = UUID().uuidString; self.attempt = 0; self.started = Date(); self.repeatPayment = true; Analytics.shared.track("Transfer Started", self.transferProps()) }
            self.transferStep = 1; self.transfer()
        }
        cta("Home", secondary: true) { [weak self] in self?.home() }
    }
    private func feedback() {
        render("How was your experience?", subtitle: "Choose a synthetic comment for this demo.")
        for (comment, rating) in [("The payment status was clear and easy to follow.", 5), ("I was unsure whether to retry after the timeout.", 2), ("Document reflections made verification difficult.", 2)] {
            stack.addArrangedSubview(button(comment, secondary: true) { [weak self] in
                Analytics.shared.track("Feedback Submitted", ["feedback_text": "[SYNTHETIC] " + comment, "feedback_rating": rating, "product_area": "payments"])
                self?.home()
            })
        }
    }
    private func controls(returnTo: String? = nil) {
        let previous = returnTo ?? page
        render("Demo controls", subtitle: "Create a repeatable investigation. All failures are simulated.")
        info("SDK: " + Analytics.shared.status)
        if let bot = ReplayBotContext.current {
            var diagnostics = bot.properties
            diagnostics["actual_sdk_device_id"] = Analytics.shared.client?.getDeviceId() ?? ""
            diagnostics["actual_sdk_session_id"] = Analytics.shared.client?.getSessionId() ?? -1
            diagnostics["actual_user_id"] = Analytics.shared.client?.getUserId() ?? ""
            diagnostics["actual_variant"] = OnboardingExperiment.shared.variant
            diagnostics["actual_experiment_mode"] = OnboardingExperiment.shared.mode
            diagnostics["analytics_status"] = Analytics.shared.status
            if let data = try? JSONSerialization.data(withJSONObject: diagnostics, options: [.sortedKeys]),
               let text = String(data: data, encoding: .utf8) {
                let diagnostic = label(text, size: 10, sensitive: true)
                diagnostic.accessibilityIdentifier = "replay_bot_diagnostics"
                stack.addArrangedSubview(diagnostic)
            }
            stack.addArrangedSubview(button("Finish bot session", secondary: true) { [weak self] in
                Analytics.shared.track("Replay Bot Session Completed")
                Analytics.shared.flush()
                self?.info("Bot session marked complete")
            })
        }
        card("Onboarding experiment", OnboardingExperiment.shared.summary + "\nPreview modes are excluded from experiment statistics. Selection applies to the next new application.", icon: "testtube.2")
        for mode in ["Remote 50/50", "Preview control", "Preview treatment"] {
            let preview = mode == "Remote 50/50" ? nil : (mode == "Preview control" ? "control" : "treatment")
            let selected = OnboardingExperiment.shared.preview == preview
            let option = button(mode, secondary: true) { [weak self] in
                OnboardingExperiment.shared.preview = preview
                self?.controls(returnTo: previous)
            }
            var configuration = option.configuration
            configuration?.title = (selected ? "✓ " : "") + mode
            option.configuration = configuration
            option.accessibilityLabel = mode
            option.accessibilityValue = selected ? "Selected" : "Not selected"
            stack.addArrangedSubview(option)
        }
        card("Current analytics identity", Analytics.shared.identityDescription, icon: "person.crop.circle", sensitive: true)
        for option in ["Success", "Document glare", "Network timeout", "Bank rejected", "Authentication failed"] {
            stack.addArrangedSubview(button((option == outcome ? "✓ " : "") + option, secondary: true) { [weak self] in self?.outcome = option; self?.controls() })
        }
        stack.addArrangedSubview(button(Analytics.shared.replayEnabled ? "Pause Session Replay" : "Resume Session Replay", secondary: true) { [weak self] in Analytics.shared.setReplay(!Analytics.shared.replayEnabled); self?.controls() })
        stack.addArrangedSubview(button(Analytics.shared.enabled ? "Disable all collection" : "Enable collection", secondary: true) { [weak self] in Analytics.shared.setCollection(!Analytics.shared.enabled); self?.controls() })
        stack.addArrangedSubview(button("Flush events and replay", secondary: true) { [weak self] in Analytics.shared.flush(); self?.info("Flush requested") })
        card("Privacy configuration", "Conservative masking • Explicit sensitive-view blocks • Restricted-screen recording paused • No input values in events • Network autocapture off", icon: "lock.shield")
        card("Recent custom events", Analytics.shared.recent.joined(separator: "\n"), icon: "waveform.path.ecg")
        cta("Back to scenario") { [weak self] in
            guard let self else { return }
            if self.onboardingSteps.contains(previous) { self.onboarding() }
            else if ["Payment details", "Review payment", "Transfer money"].contains(previous) { self.transfer() }
            else { self.welcome() }
        }
        cta("Use historical demo customer", secondary: true) { [weak self] in Analytics.shared.useHistoricalCustomer(); self?.home() }
        cta("Start at home", secondary: true) { [weak self] in Analytics.shared.login(); self?.home() }
    }
}
