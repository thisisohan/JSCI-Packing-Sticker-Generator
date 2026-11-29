# JSCI Packing Sticker Generator ONE

A Windows desktop app for garment packing teams that turns product and order details into printable packing stickers. Teams can edit size tabs, check each label in the live preview, and export the Boys or Girls group as a PDF.

## Sticker editor

[![Boys packing sticker editor with EUR and UK sizes, barcodes, and a live preview](boys-packing-sticker-editor.png)](boys-packing-sticker-editor.png)

*Boys editor with a fictional order. The size tabs include the standard EUR and UK pairs and two sizes added during import.*

[![Girls packing sticker editor showing FR/CH, DE/NL/RU, and UK sizes](girls-packing-sticker-editor.png)](girls-packing-sticker-editor.png)

*Girls editor with fictional item and supplier details. Each sticker can have a text title, an image, or both.*

## Automatic PDF detection and fill

The separate Order Auto-Filler reads text from THEMA PLUS order PDFs. It detects Boys or Girls sizing from the document text and size table, extracts order and item details, and calculates the order ID season suffix from the delivery date. An operator can review the extracted details and open the populated order in the sticker editor.

[![Order Auto-Filler showing details extracted from fictional Boys and Girls PDFs](pdf-order-auto-filler.png)](pdf-order-auto-filler.png)

*The Auto-Filler has loaded two fictional PDFs and shows the delivery dates, order IDs, supplier ID, and number of sizes it found.*

## Exported packing sheet

[![Exported Executive-size sheet with nine 50 by 70 mm packing stickers and dashed cut guides](packing-sticker-output.png)](packing-sticker-output.png)

*One page from a real app export using fictional data. The PDF fits nine 50 × 70 mm stickers on Executive paper in a 3 × 3 grid. Click the image to inspect the full page.*

## Demo source code

These excerpts come from the desktop app and its helper. The complete app, dependencies, and build configuration are private.

- [Order PDF parser](demo%20source%20code/auto-filler/pdf_parser.py) shows how the helper reads order metadata, derives the season code, and detects the sizing group.
- [Packing sheet renderer](demo%20source%20code/rendering/pdf_generator.py) shows how the app lays out the sticker grid and places text, sizes, and barcodes on a label.
