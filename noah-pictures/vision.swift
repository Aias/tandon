import AppKit
import Foundation
import Vision

let jobs = try! String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8).split(separator: "\n").map { $0.split(separator: "\t").map(String.init) }
var cache: (String, CGImage)? = nil
for job in jobs {
  let path = job[0]
  if cache?.0 != path {
    guard let image = NSImage(contentsOfFile: path), let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
    cache = (path, cg)
  }
  let page = cache!.1
  let width = Double(page.width)
  let y0 = Double(job[1])!, y1 = min(Double(job[2])!, Double(page.height))
  guard let band = page.cropping(to: CGRect(x: 0, y: y0, width: width, height: y1 - y0)) else { continue }
  let request = VNRecognizeTextRequest()
  request.recognitionLevel = .accurate
  request.usesLanguageCorrection = false
  try? VNImageRequestHandler(cgImage: band).perform([request])
  var words: [[String: Any]] = []
  for observation in request.results ?? [] {
    guard let top = observation.topCandidates(1).first else { continue }
    let text = top.string
    var start = text.startIndex
    while start < text.endIndex {
      while start < text.endIndex && text[start].isWhitespace { start = text.index(after: start) }
      var end = start
      while end < text.endIndex && !text[end].isWhitespace { end = text.index(after: end) }
      if start < end, let box = try? top.boundingBox(for: start..<end) {
        let b = box.boundingBox
        words.append(["text": String(text[start..<end]), "x0": Int(b.minX * width), "x1": Int(b.maxX * width),
                      "y0": Int(y0 + (1 - b.maxY) * (y1 - y0)), "y1": Int(y0 + (1 - b.minY) * (y1 - y0))])
      }
      start = end
    }
  }
  let row: [String: Any] = ["path": path, "y0": y0, "y1": y1, "words": words]
  print(String(data: try! JSONSerialization.data(withJSONObject: row), encoding: .utf8)!)
}
