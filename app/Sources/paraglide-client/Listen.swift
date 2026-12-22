import Foundation
import ParaglideClient
import Speech

/// `paraglide-client listen`: speech to text on this Mac only, for an app that
/// owns the microphone. Reads 24 kHz mono PCM16 from stdin until it closes and
/// prints one JSON object a line: {"partial": ...} as words arrive, then one
/// {"final": ...} or {"error": ...}.
enum Listen {
    static var task: SFSpeechRecognitionTask?
    /// Sentences the recognizer has finished with: after a pause it starts over.
    static var settled = ""
    static var heard = ""
    static var ended = false

    static func run(_ args: Args) {
        let wanted = args.options["language"].map { Locale(identifier: $0) } ?? Locale.current
        let found = [wanted, Locale(identifier: "en-US")].compactMap { SFSpeechRecognizer(locale: $0) }
            .first { $0.supportsOnDeviceRecognition }
        guard let recognizer = found else { finish("error", "unsupported") }
        SFSpeechRecognizer.requestAuthorization { status in
            DispatchQueue.main.async {
                guard status == .authorized else { finish("error", "denied") }
                start(recognizer, words: (args.options["words"] ?? "").split(separator: ",").map(String.init))
            }
        }
        RunLoop.main.run()
    }

    static func start(_ recognizer: SFSpeechRecognizer, words: [String]) {
        let request = AppleOnDeviceSpeech.request()
        request.shouldReportPartialResults = true
        request.addsPunctuation = true
        request.contextualStrings = words
        task = recognizer.recognitionTask(with: request) { result, error in
            DispatchQueue.main.async { take(result, error) }
        }
        DispatchQueue.global(qos: .userInitiated).async {
            let input = FileHandle.standardInput
            var odd = Data()
            while true {
                let more = input.availableData
                if more.isEmpty { break }
                let data = odd + more
                let even = data.count - data.count % 2
                odd = Data(data.suffix(data.count - even))
                if let buffer = AppleOnDeviceSpeech.buffer(Data(data.prefix(even))) { request.append(buffer) }
            }
            request.endAudio()
            DispatchQueue.main.async {
                ended = true
                // The last result normally follows within a few hundred ms.
                DispatchQueue.main.asyncAfter(deadline: .now() + 2) { finish("final", all) }
            }
        }
    }

    static var all: String { [settled, heard].filter { !$0.isEmpty }.joined(separator: " ") }

    static func take(_ result: SFSpeechRecognitionResult?, _ error: Error?) {
        if let result {
            let text = result.bestTranscription.formattedString
            if text.count * 2 < heard.count, !heard.hasPrefix(text) {
                settled = all
                heard = ""
            }
            if !text.isEmpty { heard = text }
            if result.isFinal { finish("final", all) }
            say("partial", all)
        } else if let error {
            // Silence is reported as an error too: what was heard still counts.
            if ended || !all.isEmpty { finish("final", all) }
            finish("error", (error as NSError).localizedDescription)
        }
    }

    static func say(_ key: String, _ text: String) {
        guard let line = try? JSONEncoder().encode([key: text]) else { return }
        FileHandle.standardOutput.write(line + Data([10]))
    }

    static func finish(_ key: String, _ text: String) -> Never {
        say(key, text)
        exit(0)
    }
}
