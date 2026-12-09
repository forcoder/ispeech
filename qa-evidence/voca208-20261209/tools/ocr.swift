import Foundation
import Vision
import AppKit

guard CommandLine.arguments.count > 1 else { fputs("usage: ocr <png>\n", stderr); exit(2) }
let url = URL(fileURLWithPath: CommandLine.arguments[1])
guard let img = NSImage(contentsOf: url), let tiff = img.tiffRepresentation,
      let bmp = NSBitmapImageRep(data: tiff), let cg = bmp.cgImage else {
    fputs("cannot load image\n", stderr); exit(1)
}
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.recognitionLanguages = ["zh-Hans", "en-US"]
req.usesLanguageCorrection = false
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
do { try handler.perform([req]) } catch { fputs("ocr failed: \(error)\n", stderr); exit(1) }
let W = CGFloat(cg.width), H = CGFloat(cg.height)
for obs in (req.results ?? []) {
    guard let top = obs.topCandidates(1).first else { continue }
    let b = obs.boundingBox
    let x = Int(b.minX * W), y = Int((1 - b.maxY) * H)
    let w = Int(b.width * W), h = Int(b.height * H)
    print("[\(x),\(y) \(w)x\(h)] \(top.string)")
}
