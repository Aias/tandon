import AppKit
import Foundation
import Vision

for path in CommandLine.arguments.dropFirst() {
  guard let image = NSImage(contentsOfFile: path), let page = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    fatalError("cannot read \(path)")
  }
  let width = Double(page.width), height = Double(page.height)
  let request = VNRecognizeTextRequest()
  request.recognitionLevel = .accurate
  request.usesLanguageCorrection = false
  try VNImageRequestHandler(cgImage: page).perform([request])
  var words: [[String: Any]] = []
  for observation in request.results ?? [] {
    guard let line = observation.topCandidates(1).first else { continue }
    for word in line.string.split(whereSeparator: \.isWhitespace) {
      guard let box = try line.boundingBox(for: word.startIndex..<word.endIndex)?.boundingBox else { continue }
      words.append(["text": String(word), "upsideDown": observation.topLeft.x > observation.topRight.x, "box": [Int(box.minX * width), Int((1 - box.maxY) * height), Int(box.maxX * width), Int((1 - box.minY) * height)]])
    }
  }
  print(String(data: try JSONSerialization.data(withJSONObject: words), encoding: .utf8)!)
}
