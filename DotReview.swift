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
func reviewApp() -> NSApplication {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    return app
}
if ["image", "encode"].contains(CommandLine.arguments.last ?? "") {
    guard let source = CGImageSourceCreateWithData(data as CFData, nil),
          CGImageSourceGetCount(source) == 1,
          let info = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
          let width = info[kCGImagePropertyPixelWidth] as? Int,
          let height = info[kCGImagePropertyPixelHeight] as? Int,
          (1...16000).contains(width), (1...16000).contains(height), width * height <= 24000000,
          let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
              kCGImageSourceCreateThumbnailFromImageAlways: true,
              kCGImageSourceCreateThumbnailWithTransform: true,
              kCGImageSourceThumbnailMaxPixelSize: max(width, height)] as CFDictionary),
          let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) else { exit(1) }
    if CommandLine.arguments.last == "encode" {
        guard png.count <= 8000000 else { exit(1) }
        print("png:" + png.base64EncodedString())
        exit(0)
    }
    let app = reviewApp()
    let panel = NSAlert()
    panel.messageText = "Share this image with the persistent Dot room?"
    panel.informativeText = "Pixels may include private information. OCR only keeps pixels on this Mac. You will review the message next."
    let preview = NSImageView(frame: NSRect(x: 0, y: 0, width: 540, height: 330))
    preview.image = NSImage(data: png)
    preview.imageScaling = .scaleProportionallyUpOrDown
    panel.accessoryView = preview
    panel.addButton(withTitle: "Reject")
    panel.addButton(withTitle: "OCR only")
    if png.count <= 8000000 { panel.addButton(withTitle: "Send pixels") }
    app.activate(ignoringOtherApps: true)
    switch panel.runModal() {
    case .alertSecondButtonReturn: print("ocr")
    case .alertThirdButtonReturn where png.count <= 8000000: print("png:" + png.base64EncodedString())
    default: break
    }
    exit(0)
}
guard CommandLine.arguments.last == "review" else { exit(1) }
let app = reviewApp()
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