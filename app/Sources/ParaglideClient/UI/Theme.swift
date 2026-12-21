import AppKit
import SwiftUI

/// Paraglide design tokens. Every colour, font, radius, spring and timing used
/// by the overlay and the app comes from here.
public enum Theme {
    /// Light/dark colour from two hex values (alpha optional).
    static func dynamic(_ light: UInt32, _ dark: UInt32, la: CGFloat = 1, da: CGFloat = 1) -> Color {
        Color(nsColor: NSColor(name: nil) { app in
            let isDark = app.bestMatch(from: [.darkAqua, .vibrantDark, .accessibilityHighContrastDarkAqua]) != nil
            return isDark ? NSColor(hex: dark, alpha: da) : NSColor(hex: light, alpha: la)
        })
    }

    /// The brand's five colours are Blue 1E88FD, Green 4ECC54, Sunlight FFAE19,
    /// Ink 172C33 and White. The rest are the shades its app uses around them.
    public enum Palette {
        public static let canopy = dynamic(0x1E88FD, 0x1E88FD)
        public static let canopyHi = dynamic(0x69ACFF, 0x69ACFF)
        public static let canopyDeep = dynamic(0x1473E6, 0x1473E6)
        public static let canopySoft = dynamic(0x1E88FD, 0x1E88FD, la: 0.12, da: 0.20)
        /// Blue words, and blue under white words (AA; Blue itself is 3.5:1).
        public static let accentText = dynamic(0x1261C9, 0x3D9CFF)
        public static let sky = dynamic(0x5CB8FF, 0x5CB8FF)
        public static let leaf = dynamic(0x4ECC54, 0x4ECC54)
        public static let hold = dynamic(0xFFAE19, 0xFFAE19)
        public static let holdText = dynamic(0x9A4C00, 0xFFB43F)
        public static let cutaway = dynamic(0xD6002A, 0xFF6B6B)
        /// Red under a white glyph, the same in light and dark.
        public static let alarm = dynamic(0xD6002A, 0xD6002A)
        public static let landed = dynamic(0x0B7A43, 0x4ECC54)
        public static let ink = dynamic(0x172C33, 0xFFFFFF)
        public static let ink2 = dynamic(0x596A76, 0xCDCDCD)
        public static let ink3 = dynamic(0x627481, 0xAFAFAF)
        /// The main button: ink on light, white on dark, and the words on it.
        public static let action = ink
        public static let actionText = dynamic(0xFFFFFF, 0x172C33)
        public static let hairline = dynamic(0x172C33, 0xFFFFFF, la: 0.08, da: 0.08)
        public static let hairlineStrong = dynamic(0x172C33, 0xFFFFFF, la: 0.15, da: 0.14)
        /// A window's page; `surface` is what is raised above it.
        public static let page = dynamic(0xFBFCFD, 0x212121)
        public static let surface = dynamic(0xFFFFFF, 0x2F2F2F)
        public static let surfaceSunken = dynamic(0xF2F5F7, 0x171717)
        public static let materialTint = dynamic(0xFFFFFF, 0x212121, la: 0.78, da: 0.80)
        /// Behind white icons, the same in light and dark.
        public static let slate = dynamic(0x627481, 0x627481)
        public static let forest = dynamic(0x0B7A43, 0x0B7A43)
        public static let night = Color(nsColor: NSColor(hex: 0x172C33))
    }

    public enum Gradient {
        /// Flat brand colour with a little depth at the far edge.
        public static func colors(for s: BuddyState) -> [Color] {
            switch s {
            case .waiting, .paused: return [Palette.hold, Palette.hold]
            case .error: return [Palette.alarm, Palette.alarm]
            case .done: return [Palette.leaf, Palette.leaf]
            default: return [Palette.canopy, Palette.canopyDeep]
            }
        }
        public static func body(for s: BuddyState) -> LinearGradient {
            LinearGradient(colors: colors(for: s), startPoint: .topLeading, endPoint: .bottomTrailing)
        }
        /// Clear sky, for the demo stage.
        public static let altitude = LinearGradient(
            colors: [0x9CCBFF, 0xC7E3FF, 0xE3F2FF, 0xF4FAFF].map { Color(nsColor: NSColor(hex: $0)) },
            startPoint: .top, endPoint: .bottom)
    }

    /// Google Sans Flex, light for titles: size carries the hierarchy, not weight.
    public enum Typography {
        public static let display = Font.brand(28)
        public static let title = Font.brand(17, .medium)
        public static let headline = Font.brand(13, .semibold)
        public static let body = Font.brand(13)
        public static let bubble = Font.brand(13.5, .medium)
        public static let label = Font.brand(12, .semibold)
        public static let callout = Font.brand(12)
        public static let caption = Font.brand(11, .medium)
        public static let mono = Font.system(size: 11, design: .monospaced)
        public static let monoStrong = Font.system(size: 11, weight: .semibold, design: .monospaced)
    }

    public enum Radius {
        public static let bubble: CGFloat = 18, popover: CGFloat = 16, window: CGFloat = 16, card: CGFloat = 14
        public static let field: CGFloat = 20, button: CGFloat = 14, segment: CGFloat = 12, keycap: CGFloat = 8
    }

    public enum Space {
        public static let s4: CGFloat = 4, s6: CGFloat = 6, s8: CGFloat = 8, s12: CGFloat = 12
        public static let s16: CGFloat = 16, s20: CGFloat = 20, s24: CGFloat = 24, s32: CGFloat = 32
        public static let popoverPadding: CGFloat = 14
    }

    public enum Motion {
        public static var reduce: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceMotion }
        static func spring(_ r: Double, _ d: Double) -> Animation {
            reduce ? .easeOut(duration: 0.2) : .spring(response: r, dampingFraction: d)
        }
        public static var snappy: Animation { spring(0.28, 0.82) }
        public static var buddy: Animation { spring(0.42, 0.72) }
        public static var soft: Animation { spring(0.55, 0.90) }
        public static var pop: Animation { spring(0.32, 0.60) }
    }

    public enum Duration {
        public static let micro = 0.12, fast = 0.18, base = 0.24, slow = 0.40
    }

    public enum Buddy {
        public static let size: CGFloat = 28
        public static let tip = CGPoint(x: 3, y: 3)
        public static let tipToCenter = CGSize(width: 13, height: 13)
        public static let restOffset = CGSize(width: 24, height: 20)
        public static let breathPeriod: Double = 3.6
        public static func flightDuration(_ d: CGFloat) -> Double { min(max(Double(d) / 900, 0.55), 1.2) / speed.factor }

        /// How fast the companion glides to a target (Settings > Drawings).
        public enum Speed: String, CaseIterable, Sendable {
            case slow, normal, fast
            public var factor: Double { self == .slow ? 0.65 : self == .fast ? 1.6 : 1 }
        }
        nonisolated(unsafe) public static var speed: Speed = .normal
        public static func arcLift(_ d: CGFloat) -> CGFloat { min(d * 0.22, 110) }
        public static let trailSamples = 12
        public static let trailStep: Double = 0.022
        public static let maxTilt: Double = 40
        public static let pillGap: CGFloat = 22
    }

    public enum Accessibility {
        public static var increaseContrast: Bool { NSWorkspace.shared.accessibilityDisplayShouldIncreaseContrast }
        public static var reduceTransparency: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceTransparency }
    }
}

/// What the glider shows. One mapping from protocol labels, in one place.
public enum BuddyState: String, CaseIterable, Sendable {
    case idle, listening, thinking, working, waiting, paused, error, done

    public init(label: String) {
        switch label {
        case "Listening": self = .listening
        case "Thinking": self = .thinking
        case "Working": self = .working
        case "Paused": self = .paused
        case "Waiting for you": self = .waiting
        default: self = .idle
        }
    }

    public var word: String {
        switch self {
        case .idle: return ""
        case .listening: return "Listening"
        case .thinking: return "Thinking"
        case .working: return "Working"
        case .waiting: return "Waiting for you"
        case .paused: return "Paused"
        case .error: return "Error"
        case .done: return "Done"
        }
    }

    public var dot: Color {
        switch self {
        case .waiting, .paused: return Theme.Palette.hold
        case .error: return Theme.Palette.cutaway
        case .done: return Theme.Palette.leaf
        default: return Theme.Palette.canopy
        }
    }
}

extension NSColor {
    convenience init(hex: UInt32, alpha: CGFloat = 1) {
        self.init(srgbRed: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255,
                  blue: CGFloat(hex & 0xFF) / 255, alpha: alpha)
    }
}

/// Material that honours Reduce Transparency and Increase Contrast.
public struct FloatingSurface<S: Shape>: ViewModifier {
    let shape: S
    let material: Material
    public func body(content: Content) -> some View {
        let solid = Theme.Accessibility.reduceTransparency || Theme.Accessibility.increaseContrast
            || ProcessInfo.processInfo.environment["PARAGLIDE_SOLID"] == "1"
        content
            .background {
                if solid {
                    shape.fill(Theme.Palette.surface)
                } else {
                    shape.fill(material).overlay(shape.fill(Theme.Palette.materialTint))
                }
            }
            .overlay(shape.stroke(Theme.Accessibility.increaseContrast ? Theme.Palette.ink.opacity(0.35) : Theme.Palette.hairline,
                                  lineWidth: Theme.Accessibility.increaseContrast ? 1 : 0.5))
            .shadow(color: .black.opacity(0.14), radius: 14, y: 8)
            .shadow(color: .black.opacity(0.10), radius: 1, y: 1)
    }
}

extension View {
    public func floatingSurface<S: Shape>(_ shape: S, material: Material = .ultraThinMaterial) -> some View {
        modifier(FloatingSurface(shape: shape, material: material))
    }
}
