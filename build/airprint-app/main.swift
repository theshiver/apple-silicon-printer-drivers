// "Mac Printer Drivers AirPrint": one window that turns AirPrint sharing on and off per printer.
// All the work is in airprint-share; this only shows its state and calls it.
import AppKit
import SwiftUI

#if DEBUG
let helper = ProcessInfo.processInfo.environment["AIRPRINT_SHARE"] ?? "/Library/Printers/Gutenprint/bin/airprint-share"
let uninstaller = ProcessInfo.processInfo.environment["UNINSTALL_BIN"] ?? "/Library/Printers/Gutenprint/bin/uninstall"
#else
let helper = "/Library/Printers/Gutenprint/bin/airprint-share"
let uninstaller = "/Library/Printers/Gutenprint/bin/uninstall"
#endif
let backupRootPath = "/Library/Printers/printer-driver-backup"
let german = Locale.preferredLanguages.first?.hasPrefix("de") ?? false
func t(_ en: String, _ de: String) -> String { german ? de : en }

extension Notification.Name {
    static let requestUninstall = Notification.Name("com.macprinterdrivers.airprint.requestUninstall")
}

func validatedUsername(_ raw: String) -> String? {
    guard !raw.isEmpty, raw.count <= 64, !raw.hasPrefix("-") else { return nil }
    let allowed = CharacterSet(charactersIn: "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
    guard raw.unicodeScalars.allSatisfy({ allowed.contains($0) }) else { return nil }
    return raw
}

func backupDirectoryExists() -> Bool {
    var isDir: ObjCBool = false
    return FileManager.default.fileExists(atPath: backupRootPath, isDirectory: &isDir) && isDir.boolValue
}

func backupHasKext() -> Bool {
    guard let entries = try? FileManager.default.contentsOfDirectory(atPath: backupRootPath) else { return false }
    return entries.contains { entry in
        let kextPath = ((backupRootPath as NSString).appendingPathComponent(entry) as NSString).appendingPathComponent("BJUSBLoad.kext")
        var isDir: ObjCBool = false
        return FileManager.default.fileExists(atPath: kextPath, isDirectory: &isDir) && isDir.boolValue
    }
}

enum UninstallResult {
    case started
    case canceled
    case failed(String)
}

func launchUninstaller(restoreBackup: Bool) -> UninstallResult {
    guard !uninstaller.contains("'"), FileManager.default.isExecutableFile(atPath: uninstaller) else {
        return .failed(t("Uninstaller not found at /Library/Printers/Gutenprint/bin/uninstall.",
                         "Deinstallationsprogramm unter /Library/Printers/Gutenprint/bin/uninstall nicht gefunden."))
    }
    guard let user = validatedUsername(NSUserName()) else {
        return .failed(t("Could not determine a valid username for AirPrint cleanup.",
                         "Gültiger Benutzername für die AirPrint-Bereinigung konnte nicht ermittelt werden."))
    }
    var args = [uninstaller, "--user", user]
    if restoreBackup {
        args.append("--restore-backup")
    }
    let pid = ProcessInfo.processInfo.processIdentifier
    let quotedArgs = args.map { "'\($0)'" }.joined(separator: " ")
    let shellCommand = "/usr/bin/nohup /bin/sh -c 'pid=$1; shift; i=0; while [ \"$i\" -lt 60 ] && kill -0 \"$pid\" 2>/dev/null; do sleep 0.5; i=$((i + 1)); done; exec \"$@\"' _ \(pid) \(quotedArgs) </dev/null >/dev/null 2>&1 &"

    let p = Process()
    let err = Pipe()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
    p.arguments = [
        "-e", "on run argv",
        "-e", "do shell script (item 1 of argv) with administrator privileges",
        "-e", "end run",
        "--", shellCommand
    ]
    p.standardOutput = FileHandle.nullDevice
    p.standardError = err
    do {
        try p.run()
    } catch {
        return .failed(t("Could not open the administrator authorization prompt.",
                         "Die Administrator-Authentifizierung konnte nicht geöffnet werden."))
    }
    let errData = err.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    if p.terminationStatus == 0 {
        return .started
    }
    let errText = String(decoding: errData, as: UTF8.self)
    if errText.contains("-128") || errText.localizedCaseInsensitiveContains("user canceled") {
        return .canceled
    }
    return .failed(t("Administrator authorization failed. Nothing was removed.",
                     "Administrator-Authentifizierung fehlgeschlagen. Es wurde nichts entfernt."))
}

func showUninstallCompletionAlert(rebootRecommended: Bool) {
    let alert = NSAlert()
    alert.alertStyle = .informational
    alert.messageText = t("Uninstalling Mac Printer Drivers",
                          "Mac Printer Drivers wird deinstalliert")
    var info = t("Drivers, queues, background services, and Mac Printer Drivers AirPrint are being removed. The app will now quit.",
                 "Treiber, Druckerwarteschlangen, Hintergrunddienste und Mac Printer Drivers AirPrint werden entfernt. Die App wird jetzt beendet.")
    if rebootRecommended {
        info += "\n\n" + t("Backed-up Canon kernel extension files are being restored. Restart your Mac once uninstall finishes.",
                           "Gesicherte Canon-Kernel-Erweiterungen werden wiederhergestellt. Starte deinen Mac nach Abschluss der Deinstallation neu.")
    }
    alert.informativeText = info
    alert.addButton(withTitle: t("Quit", "Beenden"))
    alert.runModal()
    NSApp.terminate(nil)
}

struct Printer: Identifiable {
    let id: String, name: String
    var shared: Bool
    let reachable: Bool
}

@discardableResult
func run(_ args: [String]) -> String {
    let p = Process(), out = Pipe()
    p.executableURL = URL(fileURLWithPath: helper)
    p.arguments = args
    p.standardOutput = out
    p.standardError = FileHandle.nullDevice
    guard (try? p.run()) != nil else { return "" }
    let data = out.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    return String(decoding: data, as: UTF8.self)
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

// SwiftUI on macOS 12 has no way to size a window to its content
func fitWindow() {
    DispatchQueue.main.async {
        guard let w = NSApp.windows.first, let v = w.contentView else { return }
        w.styleMask.remove(.resizable)
        w.setContentSize(v.fittingSize)
    }
}

struct UninstallSheet: View {
    @Binding var restoreBackup: Bool
    let hasBackup: Bool
    let onCancel: () -> Void
    let onConfirm: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(t("Uninstall Mac Printer Drivers", "Mac Printer Drivers deinstallieren"))
                .font(.headline)
            Text(t("This will remove:", "Folgendes wird entfernt:"))
                .foregroundColor(.secondary)
            VStack(alignment: .leading, spacing: 6) {
                Text(t("• All bundled printer drivers and PPDs", "• Alle mitgelieferten Druckertreiber und PPDs"))
                Text(t("• Printer queues using these drivers", "• Druckerwarteschlangen mit diesen Treibern"))
                Text(t("• AirPrint background agents and the HP firmware loader", "• AirPrint-Hintergrunddienste und den HP-Firmware-Loader"))
                Text(t("• The gutenprint-add command and this AirPrint app", "• Den Befehl gutenprint-add und diese AirPrint-App"))
            }
            .font(.callout)
            Divider()
            VStack(alignment: .leading, spacing: 4) {
                Toggle(t("Restore backed-up vendor driver files",
                         "Gesicherte Hersteller-Treiberdateien wiederherstellen"),
                       isOn: $restoreBackup)
                Text(hasBackup
                     ? t("Vendor files were found in /Library/Printers/printer-driver-backup.",
                         "Herstellerdateien wurden in /Library/Printers/printer-driver-backup gefunden.")
                     : t("If previous vendor files exist in /Library/Printers/printer-driver-backup, restore them without overwriting newer files.",
                         "Falls ältere Herstellerdateien in /Library/Printers/printer-driver-backup vorhanden sind, werden sie wiederhergestellt, ohne neuere Dateien zu überschreiben."))
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack {
                Spacer()
                Button(t("Cancel", "Abbrechen"), action: onCancel)
                    .keyboardShortcut(.cancelAction)
                Button(t("Uninstall", "Deinstallieren"), role: .destructive, action: onConfirm)
                    .keyboardShortcut(.defaultAction)
            }
            .padding(.top, 4)
        }
        .padding(20)
        .frame(width: 420)
    }
}

struct ContentView: View {
    @StateObject var model = Model()
    @State private var showUninstallSheet = false
    @State private var restoreBackup = false
    @State private var isUninstalling = false
    @State private var uninstallStatus: String?

    private func startUninstall() {
        let shouldRestore = restoreBackup
        let rebootRecommended = shouldRestore && backupHasKext()
        showUninstallSheet = false
        isUninstalling = true
        uninstallStatus = t("Waiting for administrator authorization…",
                            "Warte auf Administrator-Authentifizierung…")
        DispatchQueue.global(qos: .userInitiated).async {
            let result = launchUninstaller(restoreBackup: shouldRestore)
            DispatchQueue.main.async {
                self.isUninstalling = false
                switch result {
                case .started:
                    showUninstallCompletionAlert(rebootRecommended: rebootRecommended)
                case .canceled:
                    self.uninstallStatus = t("Uninstall canceled. Nothing was removed.",
                                             "Deinstallation abgebrochen. Es wurde nichts entfernt.")
                case .failed(let message):
                    self.uninstallStatus = message
                }
            }
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Mac Printer Drivers AirPrint").font(.title2.weight(.semibold))
            Text(t("Turn on a printer, then on your iPhone or iPad tap Share, then Print.",
                   "Schalte einen Drucker ein und tippe auf dem iPhone oder iPad auf Teilen und Drucken."))
                .foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
            if model.loaded && model.printers.isEmpty {
                Text(t("No printers yet. Set your printer up on this Mac first.",
                       "Noch keine Drucker. Richte deinen Drucker zuerst auf diesem Mac ein."))
                    .frame(maxWidth: .infinity, minHeight: 100)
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
                .frame(height: min(CGFloat(max(model.printers.count, 2)) * 49, 343))
                .background(Color(nsColor: .controlBackgroundColor))
                .cornerRadius(10)
            }
            Text(t("Your Mac has to stay on and awake. Anyone on the same Wi-Fi can print to shared printers.",
                   "Dein Mac muss eingeschaltet und wach bleiben. Alle im selben WLAN können auf freigegebenen Druckern drucken."))
                .font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
            if let status = uninstallStatus {
                Text(status)
                    .font(.caption)
                    .foregroundColor(.orange)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Divider()
            HStack(spacing: 4) {
                Text(t("☕ Printing again? It's free and always will be.", "☕ Druckt es wieder? Es ist kostenlos und bleibt es."))
                    .foregroundColor(.secondary)
                Link(t("Buy me a coffee", "Spendier mir einen Kaffee"), destination: URL(string: "https://buymeacoffee.com/cancetin")!)
            }
            .font(.callout)
            HStack {
                Spacer()
                Button(t("Uninstall Mac Printer Drivers…", "Mac Printer Drivers deinstallieren…")) {
                    uninstallStatus = nil
                    showUninstallSheet = true
                }
                .buttonStyle(.link)
                .font(.caption)
                .foregroundColor(.secondary)
                .disabled(isUninstalling)
            }
        }
        .padding(20)
        .frame(width: 440)
        .onAppear(perform: model.refresh)
        .onChange(of: model.printers.count) { _ in fitWindow() }
        .onChange(of: uninstallStatus) { _ in fitWindow() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in model.refresh() }
        .onReceive(NotificationCenter.default.publisher(for: .requestUninstall)) { _ in
            if !isUninstalling {
                uninstallStatus = nil
                showUninstallSheet = true
            }
        }
        .sheet(isPresented: $showUninstallSheet) {
            UninstallSheet(
                restoreBackup: $restoreBackup,
                hasBackup: backupDirectoryExists(),
                onCancel: { showUninstallSheet = false },
                onConfirm: startUninstall
            )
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
        WindowGroup("Mac Printer Drivers AirPrint") { ContentView() }
            .commands {
                CommandGroup(before: .appTermination) {
                    Button(t("Uninstall Mac Printer Drivers…", "Mac Printer Drivers deinstallieren…")) {
                        NotificationCenter.default.post(name: .requestUninstall, object: nil)
                    }
                    Divider()
                }
            }
    }
}
