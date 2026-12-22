import CoreGraphics
import Foundation

/// Paraglide's own windows as the drive-mode click check sees them. AppKit
/// state lives on the main thread, but commands run on the input queue, and
/// `ClientSession.halt` waits on that queue from main, so the check cannot
/// ask main. The overlay publishes here instead and the check reads a copy.
public enum OwnWindows {
    /// The app that started this client and draws Paraglide's cursor and bar
    /// itself (EcoGPT for desktop). Its windows above the ordinary level are
    /// treated like our own: never captured, never a reason to hold frames.
    /// Set once, before the session starts.
    public static var host: pid_t?

    static func isHostOverlay(pid: pid_t?, layer: Int?) -> Bool {
        guard let host, let pid, let layer else { return false }
        return pid == host && layer > 0
    }

    private static let lock = NSLock()
    private static var clickThrough: Set<Int> = []
    private static var takingClicks: [String: [CGRect]] = [:]

    /// Record whether window `number` ignores mouse events right now.
    public static func set(_ number: Int, ignoresMouseEvents: Bool) {
        guard number > 0 else { return }
        lock.lock()
        defer { lock.unlock() }
        if ignoresMouseEvents { clickThrough.insert(number) } else { clickThrough.remove(number) }
    }

    /// Parts of click-through windows that still take clicks (Quartz global
    /// points), e.g. the overlay's pill, which turns mouse events on as soon
    /// as the pointer reaches it. Each `source` (the pill, the drawings)
    /// keeps its own list.
    public static func setTakingClicks(_ rects: [CGRect], source: String = "pill") {
        lock.lock()
        defer { lock.unlock() }
        takingClicks[source] = rects
    }

    public static func snapshot() -> (clickThrough: Set<Int>, takingClicks: [CGRect]) {
        lock.lock()
        defer { lock.unlock() }
        return (clickThrough, takingClicks.keys.sorted().flatMap { takingClicks[$0] ?? [] })
    }

    /// The drawing layer's windows and whether frames may show them
    /// (Settings > Drawings: "Let the model see its drawings"). Read by the
    /// capture filter.
    private static var drawWindows: [UInt32] = []
    private static var drawVisible = true

    public static func setDrawWindows(_ ids: [UInt32], visible: Bool) {
        lock.lock()
        defer { lock.unlock() }
        drawWindows = ids
        drawVisible = visible
    }

    public static func drawLayer() -> (ids: [UInt32], visible: Bool) {
        lock.lock()
        defer { lock.unlock() }
        return (drawWindows, drawVisible)
    }
}
