// "Mac Printer Drivers AirPrint": guided printer setup wizard and AirPrint sharing.
// All CUPS/driver work lives in printer-setup and airprint-share; this UI displays state and invokes them.
import AppKit
import SwiftUI

#if DEBUG
let helper = ProcessInfo.processInfo.environment["AIRPRINT_SHARE"] ?? "/Library/Printers/Gutenprint/bin/airprint-share"
let setupHelper = ProcessInfo.processInfo.environment["PRINTER_SETUP"] ?? "/Library/Printers/Gutenprint/bin/printer-setup"
#else
let helper = "/Library/Printers/Gutenprint/bin/airprint-share"
let setupHelper = "/Library/Printers/Gutenprint/bin/printer-setup"
#endif

let german = Locale.preferredLanguages.first?.hasPrefix("de") ?? false
func t(_ en: String, _ de: String) -> String { german ? de : en }

struct CommandResult {
    let status: Int32
    let stdout: String
    let stderr: String
}

func runProcess(_ executable: String, _ args: [String]) -> CommandResult {
    let p = Process()
    let out = Pipe()
    let err = Pipe()
    p.executableURL = URL(fileURLWithPath: executable)
    p.arguments = args
    p.standardOutput = out
    p.standardError = err
    guard (try? p.run()) != nil else {
        return CommandResult(status: -1, stdout: "", stderr: "Failed to launch \(executable)")
    }
    let outData = out.fileHandleForReading.readDataToEndOfFile()
    let errData = err.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    return CommandResult(
        status: p.terminationStatus,
        stdout: String(decoding: outData, as: UTF8.self),
        stderr: String(decoding: errData, as: UTF8.self)
    )
}

@discardableResult
func run(_ args: [String]) -> String {
    runProcess(helper, args).stdout
}

// Requests macOS administrator privileges only for explicit user-triggered CUPS mutations.
// Arguments are passed via argv and quoted by AppleScript's `quoted form of` to avoid shell injection.
func runPrivilegedSetup(_ args: [String]) -> CommandResult {
    let script = """
    on run argv
        set cmd to ""
        repeat with a in argv
            if cmd is not "" then set cmd to cmd & " "
            set cmd to cmd & quoted form of a
        end repeat
        do shell script cmd with administrator privileges
    end run
    """
    return runProcess("/usr/bin/osascript", ["-e", script, "--", setupHelper] + args)
}

func sanitizeQueueName(_ raw: String) -> String {
    var result = ""
    var lastUnderscore = false
    for scalar in raw.unicodeScalars {
        let valid = (scalar.value >= 48 && scalar.value <= 57) ||
                    (scalar.value >= 65 && scalar.value <= 90) ||
                    (scalar.value >= 97 && scalar.value <= 122) ||
                    scalar == "_" || scalar == "-"
        if valid {
            result.unicodeScalars.append(scalar)
            lastUnderscore = (scalar == "_")
        } else if !lastUnderscore && !result.isEmpty {
            result.append("_")
            lastUnderscore = true
        }
    }
    while result.hasSuffix("_") || result.hasSuffix("-") {
        result.removeLast()
    }
    if result.count > 120 {
        result = String(result.prefix(120))
    }
    return result.isEmpty ? "Printer" : result
}

// MARK: - AirPrint Model (unchanged behavior)

struct Printer: Identifiable {
    let id: String, name: String
    var shared: Bool
    let reachable: Bool
}

final class Model: ObservableObject {
    @Published var printers: [Printer] = []
    @Published var loaded = false

    private let worker = DispatchQueue(label: "com.macprinterdrivers.airprint.helper", qos: .userInitiated)
    private var generation: UInt64 = 0
    private var workerBusy = false
    private var refreshInFlight = false
    private var pendingRefresh = false
    private var pendingWanted: [String]?

    func refresh() {
        guard !refreshInFlight && !pendingRefresh else { return }
        pendingRefresh = true
        generation += 1
        drain()
    }

    func toggle(_ id: String, _ on: Bool) {
        guard let i = printers.firstIndex(where: { $0.id == id }) else { return }
        printers[i].shared = on
        generation += 1
        pendingWanted = printers.filter(\.shared).map(\.id)
        pendingRefresh = true
        drain()
    }

    private func drain() {
        guard !workerBusy else { return }
        if let wanted = pendingWanted {
            pendingWanted = nil
            workerBusy = true
            worker.async {
                run(["set"] + wanted)
                DispatchQueue.main.async {
                    self.workerBusy = false
                    self.drain()
                }
            }
            return
        }
        guard pendingRefresh else { return }
        pendingRefresh = false
        workerBusy = true
        refreshInFlight = true
        let gen = generation
        worker.async {
            let list = run(["info"]).split(separator: "\n").compactMap { line -> Printer? in
                let f = line.split(separator: "\t", omittingEmptySubsequences: false).map(String.init)
                return f.count == 4 ? Printer(id: f[0], name: f[1], shared: f[2] == "1", reachable: f[3] == "1") : nil
            }
            DispatchQueue.main.async {
                self.workerBusy = false
                self.refreshInFlight = false
                if gen == self.generation {
                    self.printers = list
                    self.loaded = true
                }
                self.drain()
            }
        }
    }
}

// MARK: - Setup Wizard Models

enum AppTab: String, CaseIterable, Identifiable {
    case setup
    case airprint
    var id: String { rawValue }
}

enum IPProtocol: String, CaseIterable, Identifiable {
    case socket
    case lpd
    case ipp

    var id: String { rawValue }

    var label: String {
        switch self {
        case .socket: return t("JetDirect Socket", "JetDirect Socket")
        case .lpd: return "LPD"
        case .ipp: return "IPP"
        }
    }

    func buildURI(host: String, queuePath: String) -> String {
        var trimmedHost = host.trimmingCharacters(in: .whitespacesAndNewlines)
        for prefix in ["socket://", "lpd://", "ipp://", "ipps://", "http://", "https://"] {
            if trimmedHost.lowercased().hasPrefix(prefix) {
                trimmedHost = String(trimmedHost.dropFirst(prefix.count))
                break
            }
        }
        let trimmedPath = queuePath.trimmingCharacters(in: .whitespacesAndNewlines)
            .trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        switch self {
        case .socket:
            return "socket://\(trimmedHost)"
        case .lpd:
            return trimmedPath.isEmpty ? "lpd://\(trimmedHost)" : "lpd://\(trimmedHost)/\(trimmedPath)"
        case .ipp:
            let path = trimmedPath.isEmpty ? "ipp/print" : trimmedPath
            return "ipp://\(trimmedHost)/\(path)"
        }
    }
}

struct PrinterModelItem: Identifiable, Hashable {
    let id: String
    let name: String
}

struct DiscoveredPrinter: Identifiable {
    let id: String
    let transport: String
    let name: String
    let uri: String
    let suggestedModelId: String
    let suggestedModelName: String

    var transportLabel: String {
        switch transport {
        case "usb": return "USB"
        case "bonjour": return "Bonjour"
        case "ipp": return "IPP"
        case "lpd": return "LPD"
        case "socket": return "Socket"
        default: return t("Network", "Netzwerk")
        }
    }

    var transportIcon: String {
        switch transport {
        case "usb": return "cable.connector"
        case "bonjour": return "wifi"
        default: return "network"
        }
    }
}

struct LegacyQueue: Identifiable {
    let id: String
    let queue: String
    let description: String
    let vendor: String
    let uri: String
    let issue: String
    let filterPath: String
    let suggestedModelId: String
    let suggestedModelName: String

    var issueLabel: String {
        switch issue {
        case "x86_64_only":
            return t("Intel-only (x86_64) filter — cannot run on Apple Silicon",
                     "Nur Intel (x86_64) Filter — funktioniert nicht auf Apple Silicon")
        case "missing":
            return t("Missing CUPS filter binary", "Fehlender CUPS-Filter")
        default:
            return t("Incompatible legacy driver", "Inkompatibler alter Treiber")
        }
    }
}

struct PostInstallStatus {
    var needReboot = false
    var createdQueues: [String] = []
    var unmatchedUSB: [String] = []
    var legacyQueues: [String] = []
}

struct PickerTarget: Identifiable {
    let id: String
    let title: String
    let currentModelId: String
}

final class SetupModel: ObservableObject {
    @Published var status = PostInstallStatus()
    @Published var discovered: [DiscoveredPrinter] = []
    @Published var legacyQueues: [LegacyQueue] = []
    @Published var allModels: [PrinterModelItem] = []
    @Published var isRefreshing = false
    @Published var isBusy = false
    @Published var feedbackMessage: String?
    @Published var feedbackIsError = false
    @Published var lastCreatedQueue: String?

    private let worker = DispatchQueue(label: "com.macprinterdrivers.setup.helper", qos: .userInitiated)
    private var refreshInFlight = false

    func refresh() {
        guard !refreshInFlight else { return }
        refreshInFlight = true
        isRefreshing = true
        let needModels = allModels.isEmpty

        worker.async {
            let parsedStatus = Self.loadStatus()
            let parsedDiscovered = Self.loadDiscovered()
            let parsedLegacy = Self.loadAudit()
            let parsedModels = needModels ? Self.loadModels() : nil

            DispatchQueue.main.async {
                self.status = parsedStatus
                self.discovered = parsedDiscovered
                self.legacyQueues = parsedLegacy
                if let models = parsedModels {
                    self.allModels = models
                }
                self.isRefreshing = false
                self.refreshInFlight = false
            }
        }
    }

    func addPrinter(modelId: String, queueName: String, uri: String, onComplete: @escaping () -> Void) {
        let queue = sanitizeQueueName(queueName)
        isBusy = true
        feedbackMessage = nil
        worker.async {
            let res = runPrivilegedSetup(["add", modelId, queue, uri])
            DispatchQueue.main.async {
                self.isBusy = false
                if res.status == 0 {
                    self.feedbackIsError = false
                    self.lastCreatedQueue = queue
                    self.feedbackMessage = t(
                        "Printer \"\(queue)\" added and ready to print.",
                        "Drucker „\(queue)“ hinzugefügt und bereit zum Drucken."
                    )
                    self.refresh()
                    onComplete()
                } else {
                    self.feedbackIsError = true
                    let detail = res.stderr.trimmingCharacters(in: .whitespacesAndNewlines)
                    self.feedbackMessage = detail.isEmpty
                        ? t("Could not add printer (cancelled or permission denied).",
                            "Drucker konnte nicht hinzugefügt werden (abgebrochen oder keine Berechtigung).")
                        : detail
                }
            }
        }
    }

    func replaceQueue(queue: String, modelId: String, uri: String, onComplete: @escaping () -> Void) {
        isBusy = true
        feedbackMessage = nil
        worker.async {
            var args = ["replace", queue, modelId]
            if !uri.isEmpty { args.append(uri) }
            let res = runPrivilegedSetup(args)
            DispatchQueue.main.async {
                self.isBusy = false
                if res.status == 0 {
                    self.feedbackIsError = false
                    self.lastCreatedQueue = queue
                    self.feedbackMessage = t(
                        "Replaced driver for \"\(queue)\" with native Apple Silicon PPD.",
                        "Treiber für „\(queue)“ durch nativen Apple Silicon Treiber ersetzt."
                    )
                    self.refresh()
                    onComplete()
                } else {
                    self.feedbackIsError = true
                    let detail = res.stderr.trimmingCharacters(in: .whitespacesAndNewlines)
                    self.feedbackMessage = detail.isEmpty
                        ? t("Could not replace driver (cancelled or permission denied).",
                            "Treiber konnte nicht ersetzt werden (abgebrochen oder keine Berechtigung).")
                        : detail
                }
            }
        }
    }

    func removeQueue(queue: String, onComplete: @escaping () -> Void) {
        isBusy = true
        feedbackMessage = nil
        worker.async {
            let res = runPrivilegedSetup(["remove", queue])
            DispatchQueue.main.async {
                self.isBusy = false
                if res.status == 0 {
                    self.feedbackIsError = false
                    if self.lastCreatedQueue == queue { self.lastCreatedQueue = nil }
                    self.feedbackMessage = t(
                        "Removed stale queue \"\(queue)\".",
                        "Veraltete Warteschlange „\(queue)“ entfernt."
                    )
                    self.refresh()
                    onComplete()
                } else {
                    self.feedbackIsError = true
                    let detail = res.stderr.trimmingCharacters(in: .whitespacesAndNewlines)
                    self.feedbackMessage = detail.isEmpty
                        ? t("Could not remove queue (cancelled or permission denied).",
                            "Warteschlange konnte nicht entfernt werden (abgebrochen oder keine Berechtigung).")
                        : detail
                }
            }
        }
    }

    func printTestPage(queue: String) {
        isBusy = true
        worker.async {
            let res = runProcess(setupHelper, ["test-page", queue])
            DispatchQueue.main.async {
                self.isBusy = false
                if res.status == 0 {
                    self.feedbackIsError = false
                    self.feedbackMessage = t(
                        "Test page sent to \"\(queue)\".",
                        "Testseite an „\(queue)“ gesendet."
                    )
                } else {
                    self.feedbackIsError = true
                    let detail = res.stderr.trimmingCharacters(in: .whitespacesAndNewlines)
                    self.feedbackMessage = detail.isEmpty
                        ? t("Could not send test page.", "Testseite konnte nicht gesendet werden.")
                        : detail
                }
            }
        }
    }

    private static func splitCSV(_ raw: String) -> [String] {
        raw.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
    }

    private static func loadStatus() -> PostInstallStatus {
        var st = PostInstallStatus()
        let out = runProcess(setupHelper, ["status"]).stdout
        for line in out.split(separator: "\n") {
            guard let eq = line.firstIndex(of: "=") else { continue }
            let key = String(line[..<eq])
            let val = String(line[line.index(after: eq)...])
            switch key {
            case "need_reboot": st.needReboot = (val == "1")
            case "created_queues": st.createdQueues = splitCSV(val)
            case "unmatched_usb": st.unmatchedUSB = splitCSV(val)
            case "legacy_queues": st.legacyQueues = splitCSV(val)
            default: break
            }
        }
        return st
    }

    private static func loadDiscovered() -> [DiscoveredPrinter] {
        let out = runProcess(setupHelper, ["discover"]).stdout
        return out.split(separator: "\n").compactMap { line -> DiscoveredPrinter? in
            let f = line.split(separator: "\t", omittingEmptySubsequences: false).map(String.init)
            guard f.count >= 5, !f[2].isEmpty else { return nil }
            return DiscoveredPrinter(
                id: f[2],
                transport: f[0],
                name: f[1],
                uri: f[2],
                suggestedModelId: f[3],
                suggestedModelName: f[4]
            )
        }
    }

    private static func loadAudit() -> [LegacyQueue] {
        let out = runProcess(setupHelper, ["audit"]).stdout
        return out.split(separator: "\n").compactMap { line -> LegacyQueue? in
            let f = line.split(separator: "\t", omittingEmptySubsequences: false).map(String.init)
            guard f.count >= 8, !f[0].isEmpty else { return nil }
            return LegacyQueue(
                id: f[0],
                queue: f[0],
                description: f[1],
                vendor: f[2],
                uri: f[3],
                issue: f[4],
                filterPath: f[5],
                suggestedModelId: f[6],
                suggestedModelName: f[7]
            )
        }
    }

    private static func loadModels() -> [PrinterModelItem] {
        let out = runProcess(setupHelper, ["models"]).stdout
        return out.split(separator: "\n").compactMap { line -> PrinterModelItem? in
            guard let space = line.firstIndex(of: " ") else { return nil }
            let id = String(line[..<space])
            let name = String(line[line.index(after: space)...]).trimmingCharacters(in: .whitespaces)
            guard !id.isEmpty, !name.isEmpty else { return nil }
            return PrinterModelItem(id: id, name: name)
        }
    }
}

// MARK: - AirPrint Views

struct Row: View {
    let printer: Printer
    @ObservedObject var model: Model

    var status: (String, Color) {
        if !printer.reachable { return (t("Your Mac can't reach this printer right now", "Dein Mac erreicht diesen Drucker gerade nicht"), .orange) }
        if printer.shared { return (t("Ready on your iPhone and iPad", "Bereit auf iPhone und iPad"), .green) }
        return (t("Not shared", "Nicht freigegeben"), .secondary)
    }

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: "printer.fill").font(.title2).foregroundColor(.secondary).frame(width: 30)
            VStack(alignment: .leading, spacing: 2) {
                Text(printer.name).font(.body.weight(.medium))
                Text(status.0).font(.caption).foregroundColor(status.1)
            }
            Spacer()
            Toggle("", isOn: Binding(get: { printer.shared }, set: { model.toggle(printer.id, $0) }))
                .toggleStyle(.switch).labelsHidden().accessibilityLabel(printer.name)
        }
        .padding(.vertical, 8)
    }
}

struct AirPrintTabView: View {
    @ObservedObject var model: Model
    let onGoToSetup: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(t("Turn on a printer, then on your iPhone or iPad tap Share, then Print.",
                   "Schalte einen Drucker ein und tippe auf dem iPhone oder iPad auf Teilen und Drucken."))
                .foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)

            if model.loaded && model.printers.isEmpty {
                VStack(spacing: 10) {
                    Text(t("No printers yet. Set your printer up on this Mac first.",
                           "Noch keine Drucker. Richte deinen Drucker zuerst auf diesem Mac ein."))
                        .foregroundColor(.secondary)
                    Button(t("Open Setup Wizard", "Einrichtungsassistent öffnen"), action: onGoToSetup)
                        .buttonStyle(.borderedProminent)
                }
                .frame(maxWidth: .infinity, minHeight: 160)
                .background(Color(nsColor: .controlBackgroundColor))
                .cornerRadius(10)
            } else {
                ScrollView {
                    VStack(spacing: 0) {
                        ForEach(model.printers) { p in
                            Row(printer: p, model: model)
                            if p.id != model.printers.last?.id { Divider() }
                        }
                    }
                    .padding(.horizontal, 12)
                }
                .frame(maxHeight: .infinity)
                .background(Color(nsColor: .controlBackgroundColor))
                .cornerRadius(10)
            }

            Text(t("Your Mac has to stay on and awake. Anyone on the same Wi-Fi can print to shared printers.",
                   "Dein Mac muss eingeschaltet und wach bleiben. Alle im selben WLAN können auf freigegebenen Druckern drucken."))
                .font(.caption)
                .foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

// MARK: - Model Picker Sheet

struct ModelPickerSheet: View {
    let target: PickerTarget
    let models: [PrinterModelItem]
    let onSelect: (PrinterModelItem) -> Void
    let onCancel: () -> Void

    @State private var query = ""

    private var filtered: [PrinterModelItem] {
        let q = query.trimmingCharacters(in: .whitespacesAndNewlines)
        if q.isEmpty {
            return Array(models.prefix(80))
        }
        let tokens = q.lowercased().split(separator: " ").map(String.init)
        var matches: [PrinterModelItem] = []
        matches.reserveCapacity(80)
        for item in models {
            let haystack = "\(item.name) \(item.id)".lowercased()
            if tokens.allSatisfy({ haystack.contains($0) }) {
                matches.append(item)
                if matches.count >= 80 { break }
            }
        }
        return matches
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(t("Choose Native Driver", "Nativen Treiber wählen"))
                .font(.headline)
            Text(target.title)
                .font(.caption)
                .foregroundColor(.secondary)

            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass").foregroundColor(.secondary)
                TextField(t("Search brand or model (e.g. Brother DCP-1610W, HP P2015)",
                            "Marke oder Modell suchen (z. B. Brother DCP-1610W, HP P2015)"),
                          text: $query)
                    .textFieldStyle(.roundedBorder)
            }

            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    if filtered.isEmpty {
                        Text(t("No matching printer models found.", "Keine passenden Druckermodelle gefunden."))
                            .foregroundColor(.secondary)
                            .padding(16)
                    } else {
                        ForEach(filtered) { item in
                            Button {
                                onSelect(item)
                            } label: {
                                HStack {
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(item.name).font(.body)
                                        Text(item.id).font(.caption2).foregroundColor(.secondary)
                                    }
                                    Spacer()
                                    if item.id == target.currentModelId {
                                        Image(systemName: "checkmark.circle.fill").foregroundColor(.accentColor)
                                    }
                                }
                                .padding(.vertical, 6)
                                .padding(.horizontal, 10)
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            Divider()
                        }
                    }
                }
            }
            .frame(height: 280)
            .background(Color(nsColor: .controlBackgroundColor))
            .cornerRadius(8)

            HStack {
                Text(t("Showing up to 80 of \(models.count) supported models",
                       "Zeigt bis zu 80 von \(models.count) unterstützten Modellen"))
                    .font(.caption)
                    .foregroundColor(.secondary)
                Spacer()
                Button(t("Cancel", "Abbrechen"), action: onCancel)
                    .buttonStyle(.bordered)
            }
        }
        .padding(18)
        .frame(width: 460)
    }
}

// MARK: - Setup Tab View

struct SetupTabView: View {
    @ObservedObject var setup: SetupModel
    let onQueuesChanged: () -> Void

    @State private var selectedModels: [String: PrinterModelItem] = [:]
    @State private var pickerTarget: PickerTarget?

    @State private var showManualIP = false
    @State private var manualHost = ""
    @State private var manualProtocol: IPProtocol = .socket
    @State private var manualQueuePath = ""
    @State private var manualQueueName = ""
    @State private var manualModel: PrinterModelItem?

    private let manualPickerKey = "__manual_ip__"

    private func chosenModel(for key: String, suggestedId: String, suggestedName: String) -> PrinterModelItem? {
        if let override = selectedModels[key] { return override }
        if !suggestedId.isEmpty {
            return PrinterModelItem(id: suggestedId, name: suggestedName.isEmpty ? suggestedId : suggestedName)
        }
        return nil
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if setup.status.needReboot {
                    rebootBanner
                }

                if let msg = setup.feedbackMessage {
                    feedbackBanner(message: msg)
                }

                if !setup.status.createdQueues.isEmpty || !setup.status.unmatchedUSB.isEmpty {
                    postInstallNotice
                }

                if !setup.legacyQueues.isEmpty {
                    legacyQueuesSection
                }

                discoveredPrintersSection
                manualIPSection
            }
            .padding(.bottom, 6)
        }
        .sheet(item: $pickerTarget) { target in
            ModelPickerSheet(
                target: target,
                models: setup.allModels,
                onSelect: { item in
                    if target.id == manualPickerKey {
                        manualModel = item
                    } else {
                        selectedModels[target.id] = item
                    }
                    pickerTarget = nil
                },
                onCancel: {
                    pickerTarget = nil
                }
            )
        }
    }

    private var rebootBanner: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: "exclamationmark.triangle.fill")
                .font(.title3)
                .foregroundColor(.orange)
            VStack(alignment: .leading, spacing: 3) {
                Text(t("Restart your Mac before printing", "Starte deinen Mac vor dem Drucken neu"))
                    .font(.callout.weight(.semibold))
                Text(t("A legacy vendor kernel extension (BJUSBLoad.kext) was removed during installation. Restart once, then unplug and reconnect your USB printer.",
                       "Eine alte Hersteller-Kernel-Erweiterung (BJUSBLoad.kext) wurde bei der Installation entfernt. Starte einmal neu und verbinde deinen USB-Drucker erneut."))
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.orange.opacity(0.14))
        .cornerRadius(10)
    }

    private func feedbackBanner(message: String) -> some View {
        HStack(spacing: 10) {
            Image(systemName: setup.feedbackIsError ? "xmark.circle.fill" : "checkmark.circle.fill")
                .foregroundColor(setup.feedbackIsError ? .red : .green)
            Text(message)
                .font(.caption)
                .fixedSize(horizontal: false, vertical: true)
            Spacer()
            if !setup.feedbackIsError, let queue = setup.lastCreatedQueue {
                Button(t("Print Test Page", "Testseite drucken")) {
                    setup.printTestPage(queue: queue)
                }
                .buttonStyle(.bordered)
                .controlSize(.small)
                .disabled(setup.isBusy)
            }
        }
        .padding(10)
        .background((setup.feedbackIsError ? Color.red : Color.green).opacity(0.12))
        .cornerRadius(8)
    }

    private var postInstallNotice: some View {
        VStack(alignment: .leading, spacing: 4) {
            if !setup.status.createdQueues.isEmpty {
                Text(t("Auto-configured during install: \(setup.status.createdQueues.joined(separator: ", "))",
                       "Bei der Installation automatisch eingerichtet: \(setup.status.createdQueues.joined(separator: ", "))"))
                    .font(.caption)
            }
            if !setup.status.unmatchedUSB.isEmpty {
                Text(t("USB printers needing manual model selection: \(setup.status.unmatchedUSB.joined(separator: ", "))",
                       "USB-Drucker, die eine manuelle Modellauswahl benötigen: \(setup.status.unmatchedUSB.joined(separator: ", "))"))
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(nsColor: .controlBackgroundColor))
        .cornerRadius(8)
    }

    private var legacyQueuesSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                Image(systemName: "wrench.and.screwdriver.fill").foregroundColor(.orange)
                Text(t("Incompatible Legacy Queues Found", "Inkompatible alte Warteschlangen gefunden"))
                    .font(.headline)
            }
            Text(t("These queues use Intel-only or missing CUPS filters. Replace them with a native Apple Silicon driver or remove them.",
                   "Diese Warteschlangen nutzen reine Intel- oder fehlende CUPS-Filter. Ersetze sie durch einen nativen Apple Silicon Treiber oder entferne sie."))
                .font(.caption)
                .foregroundColor(.secondary)
                .fixedSize(horizontal: false, vertical: true)

            VStack(spacing: 0) {
                ForEach(setup.legacyQueues) { item in
                    legacyQueueRow(item)
                    if item.id != setup.legacyQueues.last?.id { Divider() }
                }
            }
            .padding(.horizontal, 12)
            .background(Color(nsColor: .controlBackgroundColor))
            .cornerRadius(10)
        }
    }

    private func legacyQueueRow(_ item: LegacyQueue) -> some View {
        let model = chosenModel(for: "legacy:\(item.queue)", suggestedId: item.suggestedModelId, suggestedName: item.suggestedModelName)
        return VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 6) {
                        Text(item.description).font(.body.weight(.medium))
                        Text(item.vendor)
                            .font(.caption2.weight(.semibold))
                            .padding(.horizontal, 6)
                            .padding(.vertical, 2)
                            .background(Color.orange.opacity(0.18))
                            .cornerRadius(4)
                    }
                    Text(item.issueLabel).font(.caption).foregroundColor(.orange)
                    if !item.uri.isEmpty {
                        Text(item.uri).font(.caption2).foregroundColor(.secondary).lineLimit(1)
                    }
                }
                Spacer()
            }

            HStack(spacing: 8) {
                Button(model?.name ?? t("Choose Driver…", "Treiber wählen…")) {
                    pickerTarget = PickerTarget(
                        id: "legacy:\(item.queue)",
                        title: item.description,
                        currentModelId: model?.id ?? ""
                    )
                }
                .buttonStyle(.bordered)
                .controlSize(.small)

                Spacer()

                Button(t("Remove", "Entfernen")) {
                    setup.removeQueue(queue: item.queue, onComplete: onQueuesChanged)
                }
                .buttonStyle(.bordered)
                .controlSize(.small)
                .disabled(setup.isBusy)

                Button(t("Replace Driver", "Treiber ersetzen")) {
                    if let m = model {
                        setup.replaceQueue(queue: item.queue, modelId: m.id, uri: item.uri, onComplete: onQueuesChanged)
                    }
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.small)
                .disabled(setup.isBusy || model == nil || item.uri.isEmpty)
            }
        }
        .padding(.vertical, 10)
    }

    private var discoveredPrintersSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(t("Discovered Printers", "Gefundene Drucker"))
                    .font(.headline)
                Spacer()
                if setup.isRefreshing {
                    ProgressView().scaleEffect(0.6).frame(width: 16, height: 16)
                }
                Button {
                    setup.refresh()
                } label: {
                    Label(t("Refresh", "Aktualisieren"), systemImage: "arrow.clockwise")
                }
                .buttonStyle(.bordered)
                .controlSize(.small)
                .disabled(setup.isRefreshing || setup.isBusy)
            }

            if setup.discovered.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    Text(setup.isRefreshing
                         ? t("Scanning for USB and Bonjour network printers…",
                             "Suche nach USB- und Bonjour-Netzwerkdruckern…")
                         : t("No USB or Bonjour printers detected right now.",
                             "Derzeit wurden keine USB- oder Bonjour-Drucker erkannt."))
                        .font(.callout)
                        .foregroundColor(.secondary)
                    if !setup.isRefreshing {
                        Text(t("Make sure your printer is powered on and connected via USB or the same Wi-Fi, or add it by IP address below.",
                               "Stelle sicher, dass dein Drucker eingeschaltet und per USB oder im selben WLAN verbunden ist, oder füge ihn unten per IP-Adresse hinzu."))
                            .font(.caption)
                            .foregroundColor(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Color(nsColor: .controlBackgroundColor))
                .cornerRadius(10)
            } else {
                VStack(spacing: 0) {
                    ForEach(setup.discovered) { device in
                        discoveredPrinterRow(device)
                        if device.id != setup.discovered.last?.id { Divider() }
                    }
                }
                .padding(.horizontal, 12)
                .background(Color(nsColor: .controlBackgroundColor))
                .cornerRadius(10)
            }
        }
    }

    private func discoveredPrinterRow(_ device: DiscoveredPrinter) -> some View {
        let model = chosenModel(for: device.uri, suggestedId: device.suggestedModelId, suggestedName: device.suggestedModelName)
        return VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 10) {
                Image(systemName: device.transportIcon)
                    .font(.title3)
                    .foregroundColor(.accentColor)
                    .frame(width: 24)
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 6) {
                        Text(device.name).font(.body.weight(.medium))
                        Text(device.transportLabel)
                            .font(.caption2.weight(.semibold))
                            .padding(.horizontal, 6)
                            .padding(.vertical, 2)
                            .background(Color.accentColor.opacity(0.14))
                            .cornerRadius(4)
                    }
                    Text(device.uri).font(.caption2).foregroundColor(.secondary).lineLimit(1)
                }
                Spacer()
            }

            HStack(spacing: 8) {
                Button(model?.name ?? t("Choose Driver…", "Treiber wählen…")) {
                    pickerTarget = PickerTarget(
                        id: device.uri,
                        title: device.name,
                        currentModelId: model?.id ?? ""
                    )
                }
                .buttonStyle(.bordered)
                .controlSize(.small)

                Spacer()

                Button(t("Add Printer", "Drucker hinzufügen")) {
                    if let m = model {
                        setup.addPrinter(modelId: m.id, queueName: device.name, uri: device.uri, onComplete: onQueuesChanged)
                    }
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.small)
                .disabled(setup.isBusy || model == nil)
            }
        }
        .padding(.vertical, 10)
    }

    private var manualIPSection: some View {
        DisclosureGroup(
            t("Add Printer by IP Address (Socket, LPD, IPP)",
              "Drucker per IP-Adresse hinzufügen (Socket, LPD, IPP)"),
            isExpanded: $showManualIP
        ) {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 8) {
                    Text(t("Address:", "Adresse:")).frame(width: 72, alignment: .trailing).font(.caption)
                    TextField("192.168.1.50", text: $manualHost)
                        .textFieldStyle(.roundedBorder)
                }

                HStack(spacing: 8) {
                    Text(t("Protocol:", "Protokoll:")).frame(width: 72, alignment: .trailing).font(.caption)
                    Picker("", selection: $manualProtocol) {
                        ForEach(IPProtocol.allCases) { proto in
                            Text(proto.label).tag(proto)
                        }
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                }

                if manualProtocol != .socket {
                    HStack(spacing: 8) {
                        Text(t("Queue:", "Warteschl.:")).frame(width: 72, alignment: .trailing).font(.caption)
                        TextField(manualProtocol == .ipp ? "ipp/print" : "BINARY_P1", text: $manualQueuePath)
                            .textFieldStyle(.roundedBorder)
                    }
                }

                HStack(spacing: 8) {
                    Text(t("Name:", "Name:")).frame(width: 72, alignment: .trailing).font(.caption)
                    TextField(t("Optional queue name", "Optionaler Druckername"), text: $manualQueueName)
                        .textFieldStyle(.roundedBorder)
                }

                HStack(spacing: 8) {
                    Text(t("Driver:", "Treiber:")).frame(width: 72, alignment: .trailing).font(.caption)
                    Button(manualModel?.name ?? t("Choose Driver…", "Treiber wählen…")) {
                        pickerTarget = PickerTarget(
                            id: manualPickerKey,
                            title: t("Manual IP Printer", "Manueller IP-Drucker"),
                            currentModelId: manualModel?.id ?? ""
                        )
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.small)
                    Spacer()
                    Button(t("Add Printer", "Drucker hinzufügen")) {
                        guard let m = manualModel else { return }
                        let uri = manualProtocol.buildURI(host: manualHost, queuePath: manualQueuePath)
                        let qName = manualQueueName.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                            ? m.name
                            : manualQueueName
                        setup.addPrinter(modelId: m.id, queueName: qName, uri: uri, onComplete: onQueuesChanged)
                    }
                    .buttonStyle(.borderedProminent)
                    .controlSize(.small)
                    .disabled(setup.isBusy || manualModel == nil || manualHost.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
            .padding(.top, 8)
        }
        .padding(12)
        .background(Color(nsColor: .controlBackgroundColor))
        .cornerRadius(10)
    }
}

// MARK: - Root Window

struct ContentView: View {
    @StateObject var airprintModel = Model()
    @StateObject var setupModel = SetupModel()
    @State private var selectedTab: AppTab = .setup

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("Mac Printer Drivers").font(.title2.weight(.semibold))
                Spacer()
                Picker("", selection: $selectedTab) {
                    Text(t("Setup", "Einrichten")).tag(AppTab.setup)
                    Text(t("AirPrint", "AirPrint")).tag(AppTab.airprint)
                }
                .pickerStyle(.segmented)
                .labelsHidden()
                .frame(width: 210)
            }

            if selectedTab == .setup {
                SetupTabView(setup: setupModel) {
                    airprintModel.refresh()
                }
            } else {
                AirPrintTabView(model: airprintModel) {
                    selectedTab = .setup
                }
            }

            Divider()
            HStack(spacing: 4) {
                Text(t("☕ Printing again? It's free and always will be.", "☕ Druckt es wieder? Es ist kostenlos und bleibt es."))
                    .foregroundColor(.secondary)
                Link(t("Buy me a coffee", "Spendier mir einen Kaffee"), destination: URL(string: "https://buymeacoffee.com/cancetin")!)
            }
            .font(.callout)
        }
        .padding(20)
        .frame(minWidth: 520, idealWidth: 560, minHeight: 540, idealHeight: 620)
        .onAppear {
            if CommandLine.arguments.contains("--airprint") {
                selectedTab = .airprint
            } else if CommandLine.arguments.contains("--setup") {
                selectedTab = .setup
            }
            setupModel.refresh()
            airprintModel.refresh()
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            airprintModel.refresh()
            setupModel.refresh()
        }
    }
}

final class Delegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

@main
struct ShareApp: App {
    @NSApplicationDelegateAdaptor(Delegate.self) var delegate
    var body: some Scene {
        WindowGroup("Mac Printer Drivers") { ContentView() }
    }
}
