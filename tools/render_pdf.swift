import AppKit
import PDFKit
let document = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1]))!
for n in 0..<document.pageCount {
 let page = document.page(at: n)!
 let image = page.thumbnail(of: NSSize(width: 1684, height: 1190), for: .mediaBox)
 let bitmap = NSBitmapImageRep(data: image.tiffRepresentation!)!
 try bitmap.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[2] + "/page-\(n+1).png"))
}
print("Rendered \(document.pageCount) pages")
