import AppKit
import Foundation

private let supportedStates = ["idle", "listening", "working", "question", "done", "error", "recovery"]

private struct PetManifest: Codable {
    let id: String
    let name: String
    let version: Int
    let states: [String: String]
}

private struct PetState: Codable, Equatable {
    var petID: String
    var state: String
    var message: String
    var song: String
    var visible: Bool
    var updatedAt: String

    enum CodingKeys: String, CodingKey {
        case petID = "pet_id"
        case state, message, song, visible
        case updatedAt = "updated_at"
    }

    static let initial = PetState(
        petID: "elmo",
        state: "idle",
        message: "오늘도 한 곡 뽑아볼까?",
        song: "",
        visible: true,
        updatedAt: ISO8601DateFormatter().string(from: Date())
    )
}

private final class PetStore {
    let root: URL
    private let fileManager = FileManager.default

    init() {
        if let override = ProcessInfo.processInfo.environment["NODONGYO_PET_HOME"], !override.isEmpty {
            root = URL(fileURLWithPath: override, isDirectory: true)
        } else {
            root = fileManager.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
                .appendingPathComponent("NodongyoPet", isDirectory: true)
        }
        bootstrap()
    }

    var stateURL: URL { root.appendingPathComponent("state.json") }
    var petsURL: URL { root.appendingPathComponent("pets", isDirectory: true) }

    func bootstrap() {
        try? fileManager.createDirectory(at: petsURL, withIntermediateDirectories: true)
        if let defaults = Bundle.main.resourceURL?.appendingPathComponent("default-pets", isDirectory: true),
           fileManager.fileExists(atPath: defaults.path),
           let entries = try? fileManager.contentsOfDirectory(at: defaults, includingPropertiesForKeys: nil) {
            for entry in entries {
                let target = petsURL.appendingPathComponent(entry.lastPathComponent, isDirectory: true)
                if !fileManager.fileExists(atPath: target.path) {
                    try? fileManager.copyItem(at: entry, to: target)
                }
            }
        }
        if !fileManager.fileExists(atPath: stateURL.path),
           let data = try? JSONEncoder.pretty.encode(PetState.initial) {
            try? data.write(to: stateURL, options: .atomic)
        }
    }

    func loadState() -> PetState {
        guard let data = try? Data(contentsOf: stateURL),
              var state = try? JSONDecoder().decode(PetState.self, from: data) else {
            return .initial
        }
        if !supportedStates.contains(state.state) { state.state = "idle" }
        return state
    }

    func writeState(_ state: PetState) {
        guard let data = try? JSONEncoder.pretty.encode(state) else { return }
        try? data.write(to: stateURL, options: .atomic)
    }

    func manifests() -> [PetManifest] {
        guard let folders = try? fileManager.contentsOfDirectory(at: petsURL, includingPropertiesForKeys: nil) else {
            return []
        }
        return folders.compactMap { folder in
            let manifestURL = folder.appendingPathComponent("manifest.json")
            guard let data = try? Data(contentsOf: manifestURL) else { return nil }
            return try? JSONDecoder().decode(PetManifest.self, from: data)
        }.sorted { $0.name.localizedStandardCompare($1.name) == .orderedAscending }
    }

    func manifest(for petID: String) -> PetManifest? {
        let manifestURL = petsURL.appendingPathComponent(petID, isDirectory: true)
            .appendingPathComponent("manifest.json")
        guard let data = try? Data(contentsOf: manifestURL) else { return nil }
        return try? JSONDecoder().decode(PetManifest.self, from: data)
    }

    func image(for state: PetState, manifest: PetManifest?) -> NSImage? {
        guard let manifest else { return nil }
        let file = manifest.states[state.state] ?? manifest.states["idle"] ?? manifest.states.values.first
        guard let file else { return nil }
        let folder = petsURL.appendingPathComponent(manifest.id, isDirectory: true)
        return NSImage(contentsOf: folder.appendingPathComponent(file))
    }
}

private extension JSONEncoder {
    static var pretty: JSONEncoder {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return encoder
    }
}

private final class PetCanvas: NSView {
    var store: PetStore!
    var state = PetState.initial { didSet { needsDisplay = true } }
    var manifest: PetManifest? { didSet { needsDisplay = true } }
    var petImage: NSImage? { didSet { needsDisplay = true } }
    var onChooseState: ((String) -> Void)?
    var onChoosePet: ((String) -> Void)?
    var onQuit: (() -> Void)?

    private var animationPhase = false
    private var bubbleVisible = true
    private var animationTimer: Timer?

    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }

    override init(frame frameRect: NSRect) {
        super.init(frame: frameRect)
        wantsLayer = true
        layer?.backgroundColor = NSColor.clear.cgColor
        startAnimationTimer()
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    private func startAnimationTimer() {
        animationTimer = Timer.scheduledTimer(withTimeInterval: 0.42, repeats: true) { [weak self] _ in
            guard let self else { return }
            if NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
                self.animationPhase = false
            } else {
                self.animationPhase.toggle()
            }
            self.needsDisplay = true
        }
    }

    override func draw(_ dirtyRect: NSRect) {
        super.draw(dirtyRect)
        guard let context = NSGraphicsContext.current?.cgContext else { return }

        let bubbleHeight: CGFloat = bubbleVisible ? 92 : 0
        if bubbleVisible { drawBubble(in: NSRect(x: 10, y: 8, width: bounds.width - 20, height: 78)) }

        let imageArea = NSRect(x: 12, y: bubbleHeight, width: bounds.width - 24, height: bounds.height - bubbleHeight - 8)
        guard let image = petImage, image.size.width > 0, image.size.height > 0 else {
            drawPlaceholder(in: imageArea)
            return
        }

        var rect = aspectFit(image.size, inside: imageArea.insetBy(dx: 8, dy: 4))
        var alpha: CGFloat = 1
        if !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
            switch state.state {
            case "working", "listening": rect.origin.y += animationPhase ? -3 : 1
            case "question": rect.origin.x += animationPhase ? 4 : -2
            case "done":
                let amount: CGFloat = animationPhase ? 1.025 : 1
                rect = rect.scaled(around: NSPoint(x: rect.midX, y: rect.maxY), by: amount)
            case "error": rect.origin.x += animationPhase ? 3 : -3
            case "recovery": alpha = animationPhase ? 0.82 : 1
            default: break
            }
        }

        context.saveGState()
        image.draw(in: rect, from: .zero, operation: .sourceOver, fraction: alpha, respectFlipped: true, hints: [.interpolation: NSImageInterpolation.high])
        context.restoreGState()
    }

    private func drawBubble(in rect: NSRect) {
        let bubble = NSBezierPath(roundedRect: rect, xRadius: 20, yRadius: 20)
        NSColor(calibratedWhite: 0.08, alpha: 0.90).setFill()
        bubble.fill()
        NSColor.white.withAlphaComponent(0.12).setStroke()
        bubble.lineWidth = 1
        bubble.stroke()

        let tail = NSBezierPath()
        tail.move(to: NSPoint(x: rect.midX - 11, y: rect.maxY - 1))
        tail.line(to: NSPoint(x: rect.midX + 10, y: rect.maxY - 1))
        tail.line(to: NSPoint(x: rect.midX - 2, y: rect.maxY + 13))
        tail.close()
        NSColor(calibratedWhite: 0.08, alpha: 0.90).setFill()
        tail.fill()

        let dotColor: NSColor
        switch state.state {
        case "done": dotColor = NSColor.systemGreen
        case "error": dotColor = NSColor.systemRed
        case "question": dotColor = NSColor.systemYellow
        case "working", "listening": dotColor = NSColor.systemOrange
        default: dotColor = NSColor.systemTeal
        }
        dotColor.setFill()
        NSBezierPath(ovalIn: NSRect(x: rect.minX + 16, y: rect.minY + 16, width: 9, height: 9)).fill()

        let stateText = stateLabel(state.state).uppercased()
        stateText.draw(at: NSPoint(x: rect.minX + 33, y: rect.minY + 11), withAttributes: [
            .font: NSFont.systemFont(ofSize: 11, weight: .semibold),
            .foregroundColor: NSColor.white.withAlphaComponent(0.72),
            .kern: 0.7
        ])

        let message = state.message.isEmpty ? defaultMessage(state.state) : state.message
        drawTrimmed(message, in: NSRect(x: rect.minX + 16, y: rect.minY + 34, width: rect.width - 32, height: 21), font: .systemFont(ofSize: 15, weight: .semibold), color: .white)

        if !state.song.isEmpty {
            drawTrimmed("NOW PLAYING  ·  \(state.song)", in: NSRect(x: rect.minX + 16, y: rect.minY + 57, width: rect.width - 32, height: 16), font: .monospacedSystemFont(ofSize: 10.5, weight: .medium), color: NSColor.white.withAlphaComponent(0.62))
        }
    }

    private func drawTrimmed(_ text: String, in rect: NSRect, font: NSFont, color: NSColor) {
        let paragraph = NSMutableParagraphStyle()
        paragraph.lineBreakMode = .byTruncatingTail
        (text as NSString).draw(in: rect, withAttributes: [
            .font: font,
            .foregroundColor: color,
            .paragraphStyle: paragraph
        ])
    }

    private func drawPlaceholder(in rect: NSRect) {
        let circle = NSBezierPath(ovalIn: NSRect(x: rect.midX - 74, y: rect.midY - 74, width: 148, height: 148))
        NSColor.systemOrange.withAlphaComponent(0.92).setFill()
        circle.fill()
        let text = "PET"
        let attrs: [NSAttributedString.Key: Any] = [
            .font: NSFont.rounded(ofSize: 30, weight: .bold),
            .foregroundColor: NSColor.white
        ]
        let size = (text as NSString).size(withAttributes: attrs)
        (text as NSString).draw(at: NSPoint(x: rect.midX - size.width / 2, y: rect.midY - size.height / 2), withAttributes: attrs)
    }

    override func mouseDown(with event: NSEvent) {
        if event.clickCount == 2 {
            bubbleVisible.toggle()
            needsDisplay = true
        } else {
            window?.performDrag(with: event)
        }
    }

    override func rightMouseDown(with event: NSEvent) {
        let menu = NSMenu(title: "노동요정")
        let current = NSMenuItem(title: manifest?.name ?? state.petID, action: nil, keyEquivalent: "")
        current.isEnabled = false
        menu.addItem(current)
        menu.addItem(.separator())

        let stateMenu = NSMenu(title: "상태")
        for value in supportedStates {
            let item = NSMenuItem(title: stateLabel(value), action: #selector(chooseState(_:)), keyEquivalent: "")
            item.representedObject = value
            item.target = self
            item.state = value == state.state ? .on : .off
            stateMenu.addItem(item)
        }
        let stateRoot = NSMenuItem(title: "상태 바꾸기", action: nil, keyEquivalent: "")
        stateRoot.submenu = stateMenu
        menu.addItem(stateRoot)

        let pets = store.manifests()
        if !pets.isEmpty {
            let petMenu = NSMenu(title: "펫")
            for pet in pets {
                let item = NSMenuItem(title: pet.name, action: #selector(choosePet(_:)), keyEquivalent: "")
                item.representedObject = pet.id
                item.target = self
                item.state = pet.id == state.petID ? .on : .off
                petMenu.addItem(item)
            }
            let petRoot = NSMenuItem(title: "펫 바꾸기", action: nil, keyEquivalent: "")
            petRoot.submenu = petMenu
            menu.addItem(petRoot)
        }

        menu.addItem(.separator())
        let bubble = NSMenuItem(title: bubbleVisible ? "말풍선 숨기기" : "말풍선 보이기", action: #selector(toggleBubble), keyEquivalent: "")
        bubble.target = self
        menu.addItem(bubble)
        let quit = NSMenuItem(title: "노동요정 종료", action: #selector(quitApp), keyEquivalent: "q")
        quit.target = self
        menu.addItem(quit)
        NSMenu.popUpContextMenu(menu, with: event, for: self)
    }

    @objc private func chooseState(_ sender: NSMenuItem) {
        if let value = sender.representedObject as? String { onChooseState?(value) }
    }

    @objc private func choosePet(_ sender: NSMenuItem) {
        if let value = sender.representedObject as? String { onChoosePet?(value) }
    }

    @objc private func toggleBubble() {
        bubbleVisible.toggle()
        needsDisplay = true
    }

    @objc private func quitApp() { onQuit?() }

    private func stateLabel(_ value: String) -> String {
        switch value {
        case "idle": return "쉬는 중"
        case "listening": return "듣는 중"
        case "working": return "작업 중"
        case "question": return "질문 도착"
        case "done": return "완료"
        case "error": return "오류"
        case "recovery": return "복구 중"
        default: return value
        }
    }

    private func defaultMessage(_ value: String) -> String {
        switch value {
        case "working": return "열심히 처리하고 있어"
        case "question": return "잠깐, 네 선택이 필요해"
        case "done": return "다 됐어! 확인해봐"
        case "error": return "으악, 뭔가 꼬였어"
        case "recovery": return "다시 살려보는 중"
        case "listening": return "이 곡 어때?"
        default: return "옆에서 조용히 대기 중"
        }
    }

    private func aspectFit(_ source: NSSize, inside target: NSRect) -> NSRect {
        let scale = min(target.width / source.width, target.height / source.height)
        let size = NSSize(width: source.width * scale, height: source.height * scale)
        return NSRect(x: target.midX - size.width / 2, y: target.maxY - size.height, width: size.width, height: size.height)
    }
}

private extension NSRect {
    func scaled(around anchor: NSPoint, by amount: CGFloat) -> NSRect {
        NSRect(
            x: anchor.x + (origin.x - anchor.x) * amount,
            y: anchor.y + (origin.y - anchor.y) * amount,
            width: width * amount,
            height: height * amount
        )
    }
}

private extension NSFont {
    static func rounded(ofSize size: CGFloat, weight: NSFont.Weight) -> NSFont {
        let base = NSFont.systemFont(ofSize: size, weight: weight)
        guard let descriptor = base.fontDescriptor.withDesign(.rounded) else { return base }
        return NSFont(descriptor: descriptor, size: size) ?? base
    }
}

private final class PetWindowController: NSWindowController {
    private let store = PetStore()
    private let canvas: PetCanvas
    private var lastStateModification: Date?
    private var pollTimer: Timer?

    init() {
        canvas = PetCanvas(frame: NSRect(x: 0, y: 0, width: 330, height: 430))
        let window = NSPanel(
            contentRect: canvas.bounds,
            styleMask: [.borderless, .nonactivatingPanel],
            backing: .buffered,
            defer: false
        )
        window.isOpaque = false
        window.backgroundColor = .clear
        window.hasShadow = false
        window.level = .floating
        window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        window.isMovableByWindowBackground = true
        window.hidesOnDeactivate = false
        window.contentView = canvas
        super.init(window: window)

        canvas.store = store
        canvas.onChooseState = { [weak self] value in self?.setState(value) }
        canvas.onChoosePet = { [weak self] value in self?.setPet(value) }
        canvas.onQuit = { NSApp.terminate(nil) }
        placeWindowIfNeeded()
        refresh(force: true)
        pollTimer = Timer.scheduledTimer(withTimeInterval: 0.28, repeats: true) { [weak self] _ in
            self?.refresh(force: false)
        }
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    func show() { window?.orderFrontRegardless() }

    private func refresh(force: Bool) {
        let attributes = try? FileManager.default.attributesOfItem(atPath: store.stateURL.path)
        let modified = attributes?[.modificationDate] as? Date
        guard force || modified != lastStateModification else { return }
        lastStateModification = modified
        let state = store.loadState()
        let manifest = store.manifest(for: state.petID) ?? store.manifests().first
        canvas.state = state
        canvas.manifest = manifest
        canvas.petImage = store.image(for: state, manifest: manifest)
        if state.visible { window?.orderFrontRegardless() } else { window?.orderOut(nil) }
    }

    private func setState(_ value: String) {
        var state = store.loadState()
        state.state = value
        state.message = ""
        state.updatedAt = ISO8601DateFormatter().string(from: Date())
        store.writeState(state)
        refresh(force: true)
    }

    private func setPet(_ value: String) {
        var state = store.loadState()
        state.petID = value
        state.updatedAt = ISO8601DateFormatter().string(from: Date())
        store.writeState(state)
        refresh(force: true)
    }

    private func placeWindowIfNeeded() {
        guard let window, let screen = NSScreen.main else { return }
        let key = "NodongyoPetWindowOrigin"
        if let saved = UserDefaults.standard.string(forKey: key) {
            let parts = saved.split(separator: ",").compactMap { Double($0) }
            if parts.count == 2 { window.setFrameOrigin(NSPoint(x: parts[0], y: parts[1])); return }
        }
        let visible = screen.visibleFrame
        window.setFrameOrigin(NSPoint(x: visible.maxX - window.frame.width - 28, y: visible.minY + 18))
        NotificationCenter.default.addObserver(forName: NSWindow.didMoveNotification, object: window, queue: .main) { note in
            guard let moved = note.object as? NSWindow else { return }
            UserDefaults.standard.set("\(moved.frame.origin.x),\(moved.frame.origin.y)", forKey: key)
        }
    }
}

private final class AppDelegate: NSObject, NSApplicationDelegate {
    private var petWindow: PetWindowController?

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.accessory)
        petWindow = PetWindowController()
        petWindow?.show()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }
}

let app = NSApplication.shared
private let delegate = AppDelegate()
app.delegate = delegate
app.run()
