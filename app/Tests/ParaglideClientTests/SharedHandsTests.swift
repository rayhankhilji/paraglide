import Foundation
import Testing
@testable import ParaglideClient
@testable import ParaglideCore

/// A Drive task that goes on while the user uses the computer: whose turn it
/// is, and where keys may go (`ClientSession.turn`).
@Suite struct SharedHandsTests {
    @MainActor func session() -> (ClientSession, UserInputTap) {
        var cfg = SessionConfig()
        cfg.mode = .drive
        cfg.driveConsent = true
        cfg.captureEnabled = false
        cfg.interruptOnUserInput = false
        let s = ClientSession(config: cfg)
        let tap = UserInputTap(clock: s.clock)
        s.tap = tap
        return (s, tap)
    }

    func line(_ text: String, seq: UInt32? = 1) -> WireCommand { WireCommand(cmdID: "c", line: text, frameSeq: seq, mode: "drive") }

    @MainActor @Test func aLineWaitsForTheUsersHands() {
        let (s, tap) = session()
        #expect(s.turn(for: line("scroll 5 5 0 100"), .scroll(x: 5, y: 5, dx: 0, dy: 100)) == .go)
        tap.handle(ObservedInput(kind: .scroll, time: s.clock.now()))
        guard case .later(let wait) = s.turn(for: line("scroll 5 5 0 100"), .scroll(x: 5, y: 5, dx: 0, dy: 100)) else {
            Issue.record("did not wait")
            return
        }
        #expect(wait > 0 && wait <= ClientSession.handsRest)
        #expect(s.turn(for: line("wait 10"), .wait(ms: 10)) == .go)  // touches nothing
    }

    @MainActor @Test func keysAreRefusedAfterTheUserClickedSomewhere() {
        let (s, tap) = session()
        let t = s.clock.now()
        s.history.record(seq: 1, ts: t - 5, changedRect: nil)
        s.history.record(seq: 2, ts: t - 1, changedRect: nil)
        tap.handle(ObservedInput(kind: .mouseDown, time: t - 2))
        #expect(s.turn(for: line("press return"), .press(keys: ["return"])) == .refused("stale_target"))
        #expect(s.turn(for: line("press return", seq: 2), .press(keys: ["return"])) == .go)  // the model saw it since
    }

    @MainActor @Test func keysAfterOpenWaitForThatAppOnly() {
        let (s, _) = session()
        let t = s.clock.now()
        var front = false
        s.executor.isInFront = { _ in front }
        s.history.record(seq: 1, ts: t - 1, changedRect: nil)
        s.executor.comingForward = ("/Applications/Notes.app", t)
        #expect(s.turn(for: line("press cmd+n"), .press(keys: ["cmd", "n"])) == .later(0.03))
        front = true
        #expect(s.turn(for: line("press cmd+n"), .press(keys: ["cmd", "n"])) == .go && s.executor.comingForward == nil)
        front = false
        s.executor.comingForward = ("/Applications/Notes.app", t - ClientSession.openWait - 1)
        #expect(s.turn(for: line("type"), .type(text: "x")) == .go)  // decided on a screen from after the open
        s.history.record(seq: 3, ts: t - 60, changedRect: nil)
        s.executor.comingForward = ("/Applications/Notes.app", t - ClientSession.openWait - 1)
        #expect(s.turn(for: line("type", seq: 3), .type(text: "x")) == .refused("open_not_front"))
        #expect(s.turn(for: line("type", seq: 3), .type(text: "x")) == .go)  // said once
    }

    @MainActor @Test func answeringIsPartOfTheTaskAndGoingToAnotherAppIsNot() {
        for moved in [false, true] {
            let (s, tap) = session()
            var front: pid_t = 10
            s.executor.frontmostPID = { front }
            let label = { (l: String) in s.handle(Envelope(type: EventType.labelUpdated, ts: 0, data: ["label": .string(l)])) }
            s.history.record(seq: 1, ts: s.clock.now(), changedRect: nil)
            label("Working")
            label("Waiting for you")
            if moved { front = 11 }
            tap.handle(ObservedInput(kind: .mouseDown, time: s.clock.now()))  // Allow
            label("Working")
            usleep(400_000)  // the hand rests
            #expect(s.turn(for: line("press return"), .press(keys: ["return"])) == (moved ? .refused("stale_target") : .go))
        }
    }

    @MainActor @Test func aStopEndsTheWait() {
        let (s, tap) = session()
        tap.handle(ObservedInput(kind: .scroll, time: s.clock.now()))
        s.queue = [line("press return")]
        s.pump()
        #expect(s.inFlight == nil && s.queue.count == 1)
        s.userInput(.killAll)
        #expect(s.queue.isEmpty && s.executor.comingForward == nil)
    }
}
