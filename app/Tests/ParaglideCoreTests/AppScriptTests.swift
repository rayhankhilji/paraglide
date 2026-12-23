import Foundation
import Testing
@testable import ParaglideCore

@Suite struct AppScriptTests {
    struct Lines: Decodable { var runs: [String]; var refused: [String] }

    /// The same lines `tests/test_tell.py` holds the brain to.
    static func lines() throws -> Lines {
        var dir = URL(fileURLWithPath: #filePath)
        for _ in 0..<4 { dir.deleteLastPathComponent() }
        return try JSONDecoder().decode(Lines.self, from: Data(contentsOf: dir.appendingPathComponent("tests/fixtures/tell_lines.json")))
    }

    @Test func runsWhatTheBrainRunsAndRefusesWhatItRefuses() throws {
        let lines = try Self.lines()
        for line in lines.runs {
            guard case .tell? = CommandParser.parse(line)?.command else { Issue.record("refused: \(line)"); continue }
        }
        for line in lines.refused {
            #expect(CommandParser.parse(line)?.command == nil, "ran: \(line)")
        }
        #expect(CommandParser.parse("Tell the user it is done") == nil)
        let tell = Command.tell(app: "Spotify", statement: "pause")
        #expect(tell.isMutating && !tell.isGuideSafe)
    }

    /// A stand-in for osascript.
    func script(_ body: String) throws -> String {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("osascript-\(UUID().uuidString)")
        try "#!/bin/sh\n\(body)\n".write(to: url, atomically: true, encoding: .utf8)
        try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: url.path)
        return url.path
    }

    @Test func givesTheAnswerAsOneLine() throws {
        let fake = try script(#"printf '%s\nthen %s' "$3" "$4""#)
        let result = AppScriptRun(app: "Spotify", statement: "play track \"a b\"", osascript: fake).run()
        // A line break in a list with texts is kept, the way AppScript writes it: it belongs to a note or a mail.
        #expect(result == .init(answer: "-e\\nthen tell application \"Spotify\" to play track \"a b\""))
        let bare = try script(#"printf 'one\ntwo'"#)
        #expect(AppScriptRun(app: "Spotify", statement: "pause", osascript: bare).run().answer == "one two")
    }

    @Test func aLongAnswerDoesNotHangIt() throws {
        let fake = try script("head -c 300000 /dev/zero | tr '\\0' x")
        #expect(AppScriptRun(app: "Notes", statement: "get notes", osascript: fake).run().answer?.count == 240_000)
    }

    @Test func saysWhatWentWrong() throws {
        let denied = try script("echo '0:5: execution error: Not authorized to send Apple events to Spotify. (-1743)' >&2; exit 1")
        #expect(AppScriptRun(app: "Spotify", statement: "pause", osascript: denied).run().error == "script_denied")
        let failed = try script("echo '31:36: execution error: Spotify got an error: no track (-1728)' >&2; exit 1")
        #expect(AppScriptRun(app: "Spotify", statement: "pause", osascript: failed).run().error
            == "script_failed: Spotify got an error: no track (-1728)")
        #expect(AppScriptRun(app: "Spotify", statement: "pause", osascript: "/nonexistent").run().error?.hasPrefix("script_failed") == true)
    }

    @Test func endsInTimeAndWhenStopped() throws {
        let mark = FileManager.default.temporaryDirectory.appendingPathComponent("told-\(UUID().uuidString)")
        let slow = try script("sleep 1.5; touch '\(mark.path)'")
        let begun = Date()
        #expect(AppScriptRun(app: "Spotify", statement: "pause", osascript: slow).run(limit: 0.3).error == "script_timeout")
        let run = AppScriptRun(app: "Spotify", statement: "pause", osascript: slow)
        DispatchQueue.global().asyncAfter(deadline: .now() + 0.3) { run.cancel() }
        #expect(run.run().error == "stopped")
        #expect(Date().timeIntervalSince(begun) < 3)
        Thread.sleep(forTimeInterval: 1.8)
        #expect(!FileManager.default.fileExists(atPath: mark.path))  // it ended, it was not only left alone
        let early = AppScriptRun(app: "Spotify", statement: "pause", osascript: slow)
        early.cancel()
        #expect(early.run().error == "stopped")
    }
}
