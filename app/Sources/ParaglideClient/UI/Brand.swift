import AppKit
import CoreText
import SwiftUI

/// Google Sans Flex (SIL OFL 1.1), shipped in the app as app/Resources/Fonts.
/// A build without the files draws in the system font.
public enum BrandFont {
    public static let isLoaded: Bool = {
        let folders = [Bundle.main.resourceURL?.appendingPathComponent("Fonts"),
                       // `swift run` and the screenshot scripts, from app/
                       URL(fileURLWithPath: FileManager.default.currentDirectoryPath).appendingPathComponent("Resources/Fonts")]
        for folder in folders.compactMap({ $0 }) {
            let files = ((try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)) ?? [])
                .filter { $0.pathExtension == "ttf" }
            guard !files.isEmpty else { continue }
            for file in files { CTFontManagerRegisterFontsForURL(file as CFURL, .process, nil) }
            return NSFont(name: name(.regular), size: 13) != nil
        }
        return false
    }()

    static func name(_ weight: Font.Weight) -> String {
        switch weight {
        case .medium: return "GoogleSansFlex-Medium"
        case .semibold: return "GoogleSansFlex-SemiBold"
        case .bold, .heavy, .black: return "GoogleSansFlex-Bold"
        default: return "GoogleSansFlex-Regular"
        }
    }

    /// The same face for text measured by AppKit.
    static func ns(_ size: CGFloat, _ weight: Font.Weight, system: NSFont.Weight) -> NSFont {
        (isLoaded ? NSFont(name: name(weight), size: size) : nil) ?? NSFont.systemFont(ofSize: size, weight: system)
    }
}

extension Font {
    public static func brand(_ size: CGFloat, _ weight: Font.Weight = .regular) -> Font {
        BrandFont.isLoaded ? .custom(BrandFont.name(weight), size: size) : .system(size: size, weight: weight)
    }

    /// The macOS text style sizes.
    public static func brand(_ style: Font.TextStyle, _ weight: Font.Weight? = nil) -> Font {
        let size: CGFloat
        switch style {
        case .largeTitle: size = 26
        case .title: size = 22
        case .title2: size = 17
        case .title3: size = 15
        case .callout: size = 12
        case .subheadline: size = 11
        case .footnote, .caption, .caption2: size = 10.5
        default: size = 13
        }
        return brand(size, weight ?? (style == .headline ? .semibold : .regular))
    }
}

/// The EcoGPT globe from the media kit, shipped in the app as
/// app/Resources/Globe.png. Never recoloured, tilted or drawn under 16 points.
public enum BrandGlobe {
    public static let image: NSImage = {
        let files = [Bundle.main.resourceURL?.appendingPathComponent("Globe.png"),
                     // `swift run` and the screenshot scripts, from app/
                     URL(fileURLWithPath: FileManager.default.currentDirectoryPath).appendingPathComponent("Resources/Globe.png")]
        return files.compactMap { $0 }.compactMap { NSImage(contentsOf: $0) }.first ?? NSImage()
    }()
}

public struct ParaglideMark: View {
    let size: CGFloat
    public init(size: CGFloat = 18) { self.size = size }

    public var body: some View {
        Image(nsImage: BrandGlobe.image)
            .resizable()
            .interpolation(.high)
            .frame(width: size, height: size)
            .accessibilityHidden(true)
    }
}
