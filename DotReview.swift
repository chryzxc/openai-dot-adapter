import AppKit
import Vision

let data = FileHandle.standardInput.readDataToEndOfFile()
if CommandLine.arguments.last == "ocr" {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    try VNImageRequestHandler(data: data, options: [:]).perform([request])
    for line in request.results ?? [] {
        if let text = line.topCandidates(1).first { print(text.string) }
    }
    exit(0)
}
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let alert = NSAlert()
alert.messageText = "Dot Adapter — review untrusted data"
alert.informativeText = "Scroll to review everything. Reject unexpected requests and secrets."
let scroll = NSScrollView(frame: NSRect(x: 0, y: 0, width: 520, height: 300))
scroll.hasVerticalScroller = true
let text = NSTextView(frame: NSRect(origin: .zero, size: scroll.contentSize))
text.isEditable = false
text.isVerticallyResizable = true
text.textContainer?.widthTracksTextView = true
text.font = .monospacedSystemFont(ofSize: 13, weight: .regular)
text.string = String(decoding: data, as: UTF8.self)
scroll.documentView = text
alert.accessoryView = scroll
alert.addButton(withTitle: "Reject")
alert.addButton(withTitle: "Allow once")
app.activate(ignoringOtherApps: true)
if alert.runModal() == .alertSecondButtonReturn { print("approved") }
