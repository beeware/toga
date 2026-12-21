// AlarmKit can only be used from Swift, so this class makes the parts that Toga needs
// available to Python. Briefcase copies this file into the app's Xcode project, and
// toga_iOS.services.alarms calls it.

import AlarmKit
import AppIntents
import SwiftUI

@available(iOS 26.0, *)
struct TogaAlarmMetadata: AlarmMetadata {}

/// Opens the app when the user taps the Open button on a ringing alarm.
@available(iOS 26.0, *)
struct TogaOpenAlarmIntent: LiveActivityIntent {
    static var title: LocalizedStringResource = "Open"
    static var isDiscoverable = false
    static var openAppWhenRun = true

    @Parameter(title: "Alarm") var alarmID: String
    @Parameter(title: "UUID") var uuid: String

    init() {}

    init(alarmID: String, uuid: String) {
        self.alarmID = alarmID
        self.uuid = uuid
    }

    @MainActor
    func perform() async throws -> some IntentResult {
        // Tapping Open doesn't stop the alarm by itself.
        if let uuid = UUID(uuidString: uuid) {
            try? AlarmManager.shared.stop(id: uuid)
        }
        TogaAlarmKit.opened(alarmID)
        return .result()
    }
}

/// Python calls these methods on the main thread. Completion handlers can be called on
/// any thread.
@objc(TogaAlarmKit)
public class TogaAlarmKit: NSObject {
    private static var openHandler: ((String) -> Void)?
    private static var opens: [String] = []
    private static var lastOperation = Task<Void, Never> {}

    /// Can this app ring alarms, if the user allows it?
    @objc public static func isAvailable() -> Bool {
        guard #available(iOS 26.0, *) else { return false }
        return Bundle.main.object(forInfoDictionaryKey: "NSAlarmKitUsageDescription") != nil
    }

    @objc public static func isAuthorized() -> Bool {
        guard #available(iOS 26.0, *) else { return false }
        return AlarmManager.shared.authorizationState == .authorized
    }

    @objc(requestAuthorization:)
    public static func requestAuthorization(_ completion: @escaping (Bool) -> Void) {
        guard #available(iOS 26.0, *) else { return completion(false) }
        Task {
            let state = try? await AlarmManager.shared.requestAuthorization()
            completion(state == .authorized)
        }
    }

    /// Make AlarmKit's upcoming alarms match a list of alarms, which are dictionaries
    /// with an id, uuid, title and time. An alarm that's already due is left alone, so
    /// it keeps ringing until the user stops it. The refused handler is called with the
    /// UUID of each alarm that couldn't be scheduled, and a description of the error.
    @objc(syncAlarms:refused:)
    public static func sync(
        _ alarms: [[String: Any]], refused: @escaping (String, String) -> Void
    ) {
        guard #available(iOS 26.0, *) else { return }
        enqueue {
            let manager = AlarmManager.shared
            let current = (try? manager.alarms) ?? []
            let wanted = Set(alarms.compactMap { $0["uuid"] as? String })
            for alarm in current {
                if case .fixed(let date) = alarm.schedule, date > Date(),
                    !wanted.contains(alarm.id.uuidString)
                {
                    try? manager.cancel(id: alarm.id)
                }
            }

            let scheduled = Set(current.map(\.id))
            for alarm in alarms {
                guard let alarmID = alarm["id"] as? String,
                    let uuid = alarm["uuid"] as? String,
                    let title = alarm["title"] as? String,
                    let time = alarm["time"] as? Double,
                    let id = UUID(uuidString: uuid), !scheduled.contains(id)
                else { continue }
                do {
                    _ = try await manager.schedule(
                        id: id,
                        configuration: configuration(
                            alarmID: alarmID, uuid: uuid, title: title, time: time))
                } catch {
                    refused(uuid, "\(error)")
                }
            }
        }
    }

    /// Stop every alarm that's ringing.
    @objc public static func stopRinging() {
        guard #available(iOS 26.0, *) else { return }
        enqueue {
            let manager = AlarmManager.shared
            for alarm in (try? manager.alarms) ?? [] where alarm.state == .alerting {
                try? manager.stop(id: alarm.id)
            }
        }
    }

    @available(iOS 26.0, *)
    private static func configuration(
        alarmID: String, uuid: String, title: String, time: Double
    ) -> AlarmManager.AlarmConfiguration<TogaAlarmMetadata> {
        let open = AlarmButton(
            text: "Open", textColor: .white, systemImageName: "arrow.up.forward.app")
        let alert: AlarmPresentation.Alert
        if #available(iOS 26.1, *) {
            alert = .init(
                title: "\(title)", secondaryButton: open, secondaryButtonBehavior: .custom)
        } else {
            alert = .init(
                title: "\(title)",
                stopButton: AlarmButton(
                    text: "Stop", textColor: .white, systemImageName: "stop.fill"),
                secondaryButton: open,
                secondaryButtonBehavior: .custom)
        }
        return .alarm(
            schedule: .fixed(Date(timeIntervalSince1970: time)),
            attributes: AlarmAttributes(
                presentation: AlarmPresentation(alert: alert), tintColor: .accentColor),
            secondaryIntent: TogaOpenAlarmIntent(alarmID: alarmID, uuid: uuid))
    }

    /// Set the handler to call with an alarm's ID when the user opens the app from it.
    @objc(setOpenHandler:)
    public static func setOpenHandler(_ handler: @escaping (String) -> Void) {
        openHandler = handler
        opens.forEach(handler)
        opens = []
    }

    /// Tapping Open can start the app, so keep the ID until Python has set a handler.
    static func opened(_ alarmID: String) {
        if let openHandler {
            openHandler(alarmID)
        } else {
            opens.append(alarmID)
        }
    }

    /// Run operations one at a time, so an alarm that's cancelled while it's still being
    /// scheduled stays cancelled.
    private static func enqueue(_ operation: @escaping () async -> Void) {
        lastOperation = Task { [lastOperation] in
            await lastOperation.value
            await operation()
        }
    }
}
