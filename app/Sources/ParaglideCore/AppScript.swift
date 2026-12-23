import Foundation

/// `tell "Spotify" to next track`: one AppleScript statement to one app.
/// Mirror of `paraglide/scripting.py`; both are tested on the same lines
/// (tests/fixtures/tell_lines.json). The brain checks first, this checks again
/// before anything runs.
public enum AppScript {
    static let media = ["Spotify", "Music", "TV"]
    static let browsers = ["Safari", "Google Chrome"]
    public static let apps = media + browsers + [
        "Notes", "Reminders", "Calendar", "Contacts", "Mail", "Messages", "Finder", "TextEdit", "Keynote", "Pages", "Numbers",
    ]
    public static let maxStatement = 1500

    static let odd = #"--|\(\*|[^\x20-\x7e]|[|#\\`]"#
    static let never = #"\b(?:do|run|script|scripts|scripting|execute|javascript|eval|use|tell|application|app|applications|apps|"#
        + #"system events|keystrokes?|key codes?|key down|key up|click|display|choose|clipboard|read(?! status)|write|open for|"#
        + #"close access|posix|alias|open location|mount|system attribute|system info|password|passwords|save|export|import|"#
        + #"record|recording|restart|shut down|log out|sleep|activate|parent|me|my|rule|rules|with timeout|considering)\b"#
    static let files = #"\b(?:file|files|folder|folders|disk|disks|path)\b"#
    static let library = #"library|launchagents|launchdaemons|(?:^|[:/])\."#

    public static func app(named name: String) -> String? {
        var n = name.lowercased()
        if n.hasSuffix(".app") { n.removeLast(4) }
        n = n.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        if n == "chrome" { return "Google Chrome" }
        if n == "apple music" { return "Music" }
        return apps.first { $0.lowercased() == n }
    }

    /// What follows the word `tell`. nil: not such a line.
    static func parse(_ rest: String) -> ParsedLine.Result? {
        let s = rest.trimmingCharacters(in: .whitespaces)
        guard let head = s.range(of: #"^(?:application\s+)?"[^"\\]{1,60}"\s+to\s+(?=\S)"#, options: .regularExpression),
              let open = s.firstIndex(of: "\""),
              let close = s[s.index(after: open)...].firstIndex(of: "\"")
        else { return nil }
        let name = String(s[s.index(after: open)..<close])
        guard let app = app(named: name) else { return .rejected("\(name.prefix(40)) takes no tell lines here") }
        let statement = String(s[head.upperBound...])
        if let why = problem(app: app, statement: statement) { return .rejected(why) }
        return .command(.tell(app: app, statement: statement))
    }

    /// Why this statement never runs, or nil.
    public static func problem(app: String, statement: String) -> String? {
        guard apps.contains(app) else { return "\(app.prefix(40)) takes no tell lines here" }
        if statement.unicodeScalars.count > maxStatement || statement.unicodeScalars.contains(where: { $0.value < 32 || $0.value == 127 }) {
            return "tell takes one line of at most \(maxStatement) characters"
        }
        guard let (code, strings) = split(statement) else { return "unterminated quoted string" }
        if let odd = first(odd, in: code) { return "tell takes one plain statement, without '\(odd)'" }
        if app == "Contacts", code == "save" { return nil }  // it keeps no change before that
        if let word = first(never, in: code) { return "tell never uses '\(word)': one statement, to that app only" }
        if first(#"\bopen\b"#, in: code) != nil { return "tell opens nothing: write open \"name\" or open \"https://...\"" }
        if app == "Finder" {
            if code.contains("library") || strings.contains(where: { first(library, in: $0.lowercased()) != nil }) {
                return "tell stays out of Library and hidden folders"
            }
        } else if first(files, in: code) != nil {
            return "tell handles files only in Finder"
        }
        if browsers.contains(app) {
            let rest = code.replacingOccurrences(of: #"\bset (?:active tab index|current tab)\b"#, with: "", options: .regularExpression)
            if let word = first(#"\b(?:set|make)\b"#, in: rest) {
                return "tell never uses '\(word)' in a browser: write open \"https://...\""
            }
        }
        return nil
    }

    /// The statement in lower case with every string emptied, and the strings.
    /// By scalar, as in Python: an accent joined to a quote must not hide it.
    static func split(_ statement: String) -> (code: String, strings: [String])? {
        let s = Array(statement.unicodeScalars)
        var code = String.UnicodeScalarView(), strings: [String] = []
        var i = 0
        while i < s.count {
            if s[i] != "\"" {
                code.append(s[i])
                i += 1
                continue
            }
            i += 1
            var text = String.UnicodeScalarView()
            while i < s.count, s[i] != "\"" {
                if s[i] == "\\" { i += 1 }
                if i < s.count { text.append(s[i]) }
                i += 1
            }
            if i >= s.count { return nil }
            i += 1
            strings.append(String(text))
            code.append(contentsOf: " \"\" ".unicodeScalars)
        }
        return (String(code).lowercased().split(whereSeparator: \.isWhitespace).joined(separator: " "), strings)
    }

    static func first(_ pattern: String, in text: String) -> String? {
        text.range(of: pattern, options: .regularExpression).map { String(text[$0]) }
    }
}

/// Runs one checked statement with osascript, which can be stopped at any time.
/// The app does the work; nothing here moves the pointer or takes the keyboard.
public final class AppScriptRun: @unchecked Sendable {
    public struct Result: Equatable, Sendable {
        public var answer: String?
        public var error: String?
    }

    /// Long enough to answer macOS when it asks whether this app may be controlled.
    public static let limit: TimeInterval = 20
    static let maxAnswer = 240_000  // a thousand contacts, two hundred mails

    private let process = Process()
    private let lock = NSLock()
    private var ended = false
    private var cancelled = false
    private let done = DispatchSemaphore(value: 0)

    public init(app: String, statement: String, osascript: String = "/usr/bin/osascript") {
        process.executableURL = URL(fileURLWithPath: osascript)
        // An argument of its own, never through a shell. -s s: strings come back in
        // quotes and lists in braces, so a comma in a subject is no new item.
        process.arguments = ["-s", "s", "-e", "tell application \"\(app)\" to \(statement)"]
    }

    /// Blocks until the app has answered: never call it on the main thread.
    public func run(limit: TimeInterval = AppScriptRun.limit) -> Result {
        let out = Pipe(), err = Pipe()
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = out
        process.standardError = err
        process.terminationHandler = { [done] _ in done.signal() }
        lock.lock()
        if cancelled {
            lock.unlock()
            return Result(error: "stopped")
        }
        do {
            try process.run()
        } catch {
            ended = true
            lock.unlock()
            return Result(error: "script_failed: osascript did not start")
        }
        lock.unlock()
        // Read while it runs: a long answer would fill the pipe and hang it.
        let reads = DispatchGroup()
        let said = Said()
        for (pipe, isAnswer) in [(out, true), (err, false)] {
            DispatchQueue.global(qos: .userInitiated).async(group: reads) {
                let data = pipe.fileHandleForReading.readDataToEndOfFile()
                said.set(String(decoding: data, as: UTF8.self), isAnswer: isAnswer)
            }
        }
        let inTime = done.wait(timeout: .now() + limit) == .success
        lock.lock()
        let stopped = cancelled
        lock.unlock()
        if !inTime { end() }
        if stopped { return Result(error: "stopped") }
        _ = reads.wait(timeout: .now() + 1)
        lock.lock()
        ended = true
        lock.unlock()
        if !inTime { return Result(error: "script_timeout") }
        if process.terminationStatus == 0 { return Result(answer: Self.line(said.answer)) }
        return Result(error: Self.failure(said.error))
    }

    /// Stop it now. The statement may already have reached the app.
    public func cancel() {
        lock.lock()
        cancelled = true
        lock.unlock()
        end()
        done.signal()  // whoever waits for it goes on at once
    }

    /// It holds nothing to tidy up, and a polite request can go unheard.
    private func end() {
        lock.lock()
        defer { lock.unlock() }
        if !ended, process.isRunning { kill(process.processIdentifier, SIGKILL) }
    }

    /// osascript's complaint as an error code the brain knows, then its words.
    static func failure(_ text: String) -> String {
        if text.contains("(-1743)") || text.contains("(-1744)") { return "script_denied" }
        if text.contains("(-1712)") { return "script_timeout" }
        let words = line(text).replacingOccurrences(of: #"^\d+:\d+: (?:execution|syntax) error: "#, with: "", options: .regularExpression)
        return "script_failed: \(words.prefix(200))"
    }

    static func line(_ text: String) -> String {
        // A line break inside a text stays one, written the way AppScript writes it.
        let whole = text.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")
        let kept = whole.replacingOccurrences(of: "\n", with: whole.contains("\"") ? "\\n" : " ")
        let plain = kept.unicodeScalars.map { CharacterSet.controlCharacters.contains($0) ? " " : String($0) }.joined()
        return String(plain.split(whereSeparator: \.isWhitespace).joined(separator: " ").prefix(maxAnswer))
    }

    private final class Said: @unchecked Sendable {
        private let lock = NSLock()
        private var texts = ("", "")
        func set(_ text: String, isAnswer: Bool) {
            lock.lock()
            if isAnswer { texts.0 = text } else { texts.1 = text }
            lock.unlock()
        }
        var answer: String { lock.lock(); defer { lock.unlock() }; return texts.0 }
        var error: String { lock.lock(); defer { lock.unlock() }; return texts.1 }
    }
}
