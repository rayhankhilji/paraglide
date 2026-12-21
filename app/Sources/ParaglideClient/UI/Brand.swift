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

/// The Paraglide mark in a 100 x 100 box: a wing of three cells, four lines
/// and the pilot. assets/ and AppIcon.icns draw the same numbers.
public enum MarkGeometry {
    static let outer = (center: CGPoint(x: 50, y: 56), radius: CGFloat(43))
    static let inner = (center: CGPoint(x: 50, y: 68), radius: CGFloat(37))
    static let edge = CGFloat.pi * 46 / 180, cut = CGFloat.pi * 15.5 / 180, gap = CGFloat.pi * 2 / 180

    /// Where a ray from the pilot, `angle` from straight up, leaves a circle.
    static func hit(_ circle: (center: CGPoint, radius: CGFloat), _ angle: CGFloat) -> CGPoint {
        let origin = CGPoint(x: 50, y: 88)
        let dx = sin(angle), dy = -cos(angle)
        let fx = origin.x - circle.center.x, fy = origin.y - circle.center.y
        let b = fx * dx + fy * dy
        let q = fx * fx + fy * fy - circle.radius * circle.radius
        let t = -b + (b * b - q).squareRoot()
        return CGPoint(x: origin.x + t * dx, y: origin.y + t * dy)
    }

    static func angle(_ p: CGPoint, _ center: CGPoint) -> Angle { .radians(Double(atan2(p.y - center.y, p.x - center.x))) }

    /// The left, middle and right cell of the wing.
    static let cells: [Path] = [(-edge, -cut - gap), (-cut + gap, cut - gap), (cut + gap, edge)].map { a, b in
        var p = Path()
        p.move(to: hit(outer, a))
        p.addArc(center: outer.center, radius: outer.radius, startAngle: angle(hit(outer, a), outer.center),
                 endAngle: angle(hit(outer, b), outer.center), clockwise: false)
        p.addLine(to: hit(inner, b))
        p.addArc(center: inner.center, radius: inner.radius, startAngle: angle(hit(inner, b), inner.center),
                 endAngle: angle(hit(inner, a), inner.center), clockwise: true)
        p.closeSubpath()
        return p
    }

    static let lines: Path = {
        var p = Path()
        for a in [-edge * 0.93, -cut, cut, edge * 0.93] {
            let top = hit(inner, a)
            p.move(to: CGPoint(x: top.x + (50 - top.x) * 0.045, y: top.y + (82 - top.y) * 0.045))
            p.addLine(to: CGPoint(x: 50 + (top.x - 50) * 0.09, y: 80))
        }
        return p
    }()

    static let pilot = Path(ellipseIn: CGRect(x: 44, y: 79, width: 12, height: 12))

    /// One colour, for the menu bar (a template image).
    public static func drawTemplate(in c: CGContext, size: CGFloat, color: NSColor) {
        c.saveGState()
        c.scaleBy(x: size / 100, y: size / 100)
        c.setFillColor(color.cgColor)
        c.setStrokeColor(color.cgColor)
        c.setLineJoin(.round)
        c.setLineCap(.round)
        for cell in cells {
            c.addPath(cell.cgPath)
            c.setLineWidth(1)  // keeps the gaps between cells open at 18 points
            c.drawPath(using: .fillStroke)
        }
        c.addPath(lines.cgPath)
        c.setLineWidth(5)  // thinner ones vanish at 18 points
        c.strokePath()
        c.addPath(pilot.cgPath)
        c.fillPath()
        c.restoreGState()
    }
}

public struct ParaglideMark: View {
    let size: CGFloat
    public init(size: CGFloat = 18) { self.size = size }

    public var body: some View {
        Canvas { c, area in
            c.scaleBy(x: area.width / 100, y: area.height / 100)
            for (cell, color) in zip(MarkGeometry.cells, [Theme.Palette.canopy, Theme.Palette.leaf, Theme.Palette.hold]) {
                c.fill(cell, with: .color(color))
                c.stroke(cell, with: .color(color), style: StrokeStyle(lineWidth: 3.4, lineJoin: .round))
            }
            c.stroke(MarkGeometry.lines, with: .color(Theme.Palette.ink),
                     style: StrokeStyle(lineWidth: size < 24 ? 4 : 2.7, lineCap: .round))
            c.fill(MarkGeometry.pilot, with: .color(Theme.Palette.ink))
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }
}
