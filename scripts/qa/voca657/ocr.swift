// VOCA-657 真机取证辅助：macOS Vision OCR 读候选条文本与坐标。
// 用途：输入法候选条不进 `uiautomator dump`，逐 index 点选又会经 UserDictStore.record()
// 自我加权重排；本工具只读一张截图，零点选、零污染。
// 用法：ocr <png>  输出每行 "x y w h\ttext"（归一化 0..1）
import Foundation
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count > 1 else {
    FileHandle.standardError.write("usage: ocr <png>\n".data(using: .utf8)!)
    exit(2)
}
let url = URL(fileURLWithPath: args[1])
guard let img = NSImage(contentsOf: url),
      let tiff = img.tiffRepresentation,
      let bmp = NSBitmapImageRep(data: tiff),
      let cg = bmp.cgImage else {
    FileHandle.standardError.write("cannot read image\n".data(using: .utf8)!)
    exit(3)
}
let W = Double(cg.width), H = Double(cg.height)

let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = false
req.recognitionLanguages = ["zh-Hans", "en-US"]

let handler = VNImageRequestHandler(cgImage: cg, options: [:])
do { try handler.perform([req]) } catch {
    FileHandle.standardError.write("ocr failed: \(error)\n".data(using: .utf8)!)
    exit(4)
}

for obs in (req.results ?? []) {
    guard let top = obs.topCandidates(1).first else { continue }
    let b = obs.boundingBox                // 原点在左下
    let x = Double(b.origin.x)
    let y = 1.0 - Double(b.origin.y) - Double(b.size.height)
    let line = String(format: "%.4f %.4f %.4f %.4f\t%@",
                      x, y, Double(b.size.width), Double(b.size.height), top.string)
    print(line)
}