from __future__ import annotations

import os
import re
from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import createBarcodeDrawing
from reportlab.lib.colors import black, white
from reportlab.lib.units import inch, mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from barcode_utils import scaled_barcode_segments
from models import (
    AUDIENCE_GIRLS,
    OrderData,
    StickerPage,
    TITLE_IMAGE,
    TITLE_IMAGE_TEXT,
)


PAGE_WIDTH = 7.25 * inch
PAGE_HEIGHT = 10.5 * inch
LABEL_WIDTH = 50 * mm
LABEL_HEIGHT = 70 * mm
LABELS_PER_PAGE = 9
LABEL_COLUMNS = 3
LABEL_ROWS = 3
GRID_WIDTH = LABEL_COLUMNS * LABEL_WIDTH
GRID_HEIGHT = LABEL_ROWS * LABEL_HEIGHT
GRID_X = (PAGE_WIDTH - GRID_WIDTH) / 2
GRID_Y = (PAGE_HEIGHT - GRID_HEIGHT) / 2
FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_NARROW = "Helvetica"
FONT_NARROW_BOLD = "Helvetica-Bold"
CUT_LINE = black

LABEL_X = tuple(GRID_X + column * LABEL_WIDTH for column in range(LABEL_COLUMNS))
LABEL_Y = tuple(
    GRID_Y + (LABEL_ROWS - 1 - row) * LABEL_HEIGHT
    for row in range(LABEL_ROWS)
)
STATIC_HEADER_LOGO = Path(__file__).resolve().parent / "atlas_logo.png"
STATIC_WOMEN_HEADER_LOGO = Path(__file__).resolve().parent / "atlas_women_logo.png"


def register_fonts() -> None:
    global FONT_REGULAR, FONT_BOLD, FONT_NARROW, FONT_NARROW_BOLD

    candidates = {
        "JSCIArial": Path(r"C:\Windows\Fonts\arial.ttf"),
        "JSCIArialBold": Path(r"C:\Windows\Fonts\arialbd.ttf"),
        "JSCIArialNarrow": Path(r"C:\Windows\Fonts\ARIALN.TTF"),
        "JSCIArialNarrowBold": Path(r"C:\Windows\Fonts\ARIALNB.TTF"),
    }
    for name, path in candidates.items():
        if path.exists() and name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(path)))

    if "JSCIArial" in pdfmetrics.getRegisteredFontNames():
        FONT_REGULAR = "JSCIArial"
    if "JSCIArialBold" in pdfmetrics.getRegisteredFontNames():
        FONT_BOLD = "JSCIArialBold"
    if "JSCIArialNarrow" in pdfmetrics.getRegisteredFontNames():
        FONT_NARROW = "JSCIArialNarrow"
    if "JSCIArialNarrowBold" in pdfmetrics.getRegisteredFontNames():
        FONT_NARROW_BOLD = "JSCIArialNarrowBold"


def generate_pdf(order: OrderData, output_path: Path | str) -> Path:
    register_fonts()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    canvas = Canvas(str(output), pagesize=(PAGE_WIDTH, PAGE_HEIGHT), pageCompression=1)
    canvas.setTitle(f"{order.order_number}-{order.reference_number}# Packing Sticker")
    pages = order.pages or []
    if not pages:
        draw_sticker_sheet(canvas, [], order)
        canvas.showPage()
    for chunk_start in range(0, len(pages), LABELS_PER_PAGE):
        draw_sticker_sheet(
            canvas,
            pages[chunk_start : chunk_start + LABELS_PER_PAGE],
            order,
        )
        canvas.showPage()
    canvas.save()
    return output


def draw_sticker_sheet(
    canvas: Canvas,
    pages: list[StickerPage],
    order: OrderData | None = None,
) -> None:
    canvas.setFillColor(white)
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    if order is not None:
        _draw_sheet_instructions(canvas, order)
    if pages:
        _draw_cut_marks(canvas)
    for index, page in enumerate(pages):
        column = index % LABEL_COLUMNS
        row = index // LABEL_COLUMNS
        x = LABEL_X[column]
        y = LABEL_Y[row]
        draw_packing_label(canvas, page, x, y)


def _draw_sheet_instructions(canvas: Canvas, order: OrderData) -> None:
    left = GRID_X
    top = PAGE_HEIGHT - 28
    canvas.setFillColor(black)
    canvas.setFont(FONT_BOLD, 9)
    canvas.drawString(
        left,
        top,
        f"Order no: {order.order_number}    Reference no: {order.reference_number}",
    )
    canvas.setFont(FONT_REGULAR, 8)
    canvas.drawString(left, top - 13, "Sticker size: 50mm / 70mm")
    canvas.drawString(left, top - 25, "Page size: Executive Paper.")


def draw_packing_label(canvas: Canvas, page: StickerPage, x: float, y: float) -> None:
    canvas.saveState()
    canvas.translate(x, y)
    is_girls = page.audience == AUDIENCE_GIRLS
    _draw_header(canvas, page)
    _draw_centered_text(
        canvas,
        page.pack_type.strip() or "Pack",
        154,
        FONT_NARROW_BOLD,
        7.0,
        5.0,
        80,
    )

    _draw_code39_barcode(canvas, page.item_id, 38, 132, 66, 18)
    _draw_centered_text(canvas, page.item_id, 123, FONT_REGULAR, 9.5, 6.0, 120)
    _draw_centered_text(
        canvas,
        "Item Code: ",
        111,
        FONT_REGULAR,
        9.5,
        5.0,
        136,
        bold_text=page.item_code,
        bold_font_name=FONT_BOLD,
    )

    if is_girls:
        _draw_girls_size_box(canvas, page.eur_size, page.uk_size, page.third_size)
    else:
        _draw_boys_size_box(canvas, page.eur_size, page.uk_size)

    _draw_ean13_barcode(canvas, page.ean_code, 36, 32, 70, 20)
    _draw_centered_text(
        canvas,
        f"Supplier ID : {page.supplier_id}",
        16.5,
        FONT_NARROW_BOLD,
        8.0,
        5.0,
        126,
    )
    _draw_centered_text(
        canvas,
        f"Order ID: {page.barcode_order_id}",
        6.6,
        FONT_NARROW_BOLD,
        8.4,
        5.0,
        132,
    )
    canvas.restoreState()


def get_pdf_filename(
    order_number: str,
    reference_number: str,
    audience: str | None = None,
) -> str:
    group_name = f" {audience.title()}" if audience else ""
    return (
        f"{_safe_filename_part(order_number)} - "
        f"{_safe_filename_part(reference_number)} #"
        f"{group_name} Packing Sticker.pdf"
    )


def get_documents_output_path(
    order_number: str,
    reference_number: str,
    audience: str | None = None,
) -> Path:
    documents = _windows_documents_folder()
    output_dir = documents / "JSCI Packing Sticker Generator ONE"
    return output_dir / get_pdf_filename(order_number, reference_number, audience)


def _windows_documents_folder() -> Path:
    if os.name == "nt":
        try:
            import ctypes

            buffer = ctypes.create_unicode_buffer(260)
            ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer)
            if buffer.value:
                return Path(buffer.value)
        except (AttributeError, OSError):
            pass
    return Path.home() / "Documents"


def _safe_filename_part(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value.strip())
    return cleaned.rstrip(". ") or "Untitled"


def _draw_cut_marks(canvas: Canvas) -> None:
    canvas.saveState()
    canvas.setStrokeColor(CUT_LINE)
    try:
        canvas.setStrokeAlpha(0.1)
    except AttributeError:
        pass
    canvas.setLineWidth(0.5)
    canvas.setDash(3, 3)
    left = GRID_X
    right = GRID_X + GRID_WIDTH
    bottom = GRID_Y
    top = GRID_Y + GRID_HEIGHT
    for column in range(LABEL_COLUMNS + 1):
        x = GRID_X + column * LABEL_WIDTH
        canvas.line(x, bottom, x, top)
    for row in range(LABEL_ROWS + 1):
        y = GRID_Y + row * LABEL_HEIGHT
        canvas.line(left, y, right, y)
    canvas.setDash()
    canvas.restoreState()


def _draw_measurement_guides(canvas: Canvas) -> None:
    # Kept for reference only; production sheets use dashed cut marks.
    return


def _draw_arrow_head(canvas: Canvas, x: float, y: float, direction: str) -> None:
    size = 6
    points = {
        "left": [(x, y), (x + size, y + size / 2), (x + size, y - size / 2)],
        "right": [(x, y), (x - size, y + size / 2), (x - size, y - size / 2)],
        "up": [(x, y), (x - size / 2, y - size), (x + size / 2, y - size)],
        "down": [(x, y), (x - size / 2, y + size), (x + size / 2, y + size)],
    }[direction]
    path = canvas.beginPath()
    path.moveTo(*points[0])
    path.lineTo(*points[1])
    path.lineTo(*points[2])
    path.close()
    canvas.drawPath(path, stroke=0, fill=1)


def _draw_header(canvas: Canvas, page: StickerPage) -> None:
    y = 174
    max_width = 126
    if page.title_mode in (TITLE_IMAGE, TITLE_IMAGE_TEXT):
        image_path = _header_image_path(page)
        if image_path is None:
            return
        image_max_width = 100 if page.title_mode == TITLE_IMAGE_TEXT else max_width
        image_width, image_height = _image_size_for_width(
            str(image_path),
            image_max_width,
        )
        image_y = 177 if page.title_mode == TITLE_IMAGE_TEXT else y + 2
        _draw_image_fit(
            canvas,
            str(image_path),
            (LABEL_WIDTH - image_width) / 2,
            image_y,
            image_width,
            image_height,
        )
        if page.title_mode == TITLE_IMAGE_TEXT:
            _draw_centered_text(
                canvas,
                page.title,
                164,
                FONT_NARROW_BOLD,
                8.0,
                5.0,
                max_width,
                center_x=LABEL_WIDTH / 2,
            )
        return

    _draw_centered_text(
        canvas,
        page.title,
        y,
        FONT_NARROW_BOLD,
        9.2,
        5.0,
        max_width,
        center_x=LABEL_WIDTH / 2,
    )


def _header_image_path(page: StickerPage) -> Path | None:
    title_image = Path(page.title_image_path) if page.title_image_path else None
    if title_image is not None and title_image.exists():
        return title_image
    if page.audience == AUDIENCE_GIRLS and STATIC_WOMEN_HEADER_LOGO.exists():
        return STATIC_WOMEN_HEADER_LOGO
    if STATIC_HEADER_LOGO.exists():
        return STATIC_HEADER_LOGO
    return None


def _fit_logo_text_header(
    image_path: str,
    page: StickerPage,
    maximum_width: float,
    gap: float,
) -> tuple[float, float, float]:
    font_size = 8.5
    minimum_size = 5.0
    while font_size > minimum_size:
        logo_width, _logo_height = _image_size_for_height(image_path, font_size)
        available_title_width = maximum_width - logo_width - gap
        if available_title_width > 18:
            title_width = _title_width(page, font_size)
            if title_width <= available_title_width:
                return font_size, logo_width, title_width
        font_size -= 0.25
    logo_width, _logo_height = _image_size_for_height(image_path, minimum_size)
    title_width = max(18, maximum_width - logo_width - gap)
    return minimum_size, logo_width, title_width


def _fit_title_font_size(
    page: StickerPage,
    maximum_size: float,
    minimum_size: float,
    maximum_width: float,
) -> float:
    if page.title_mode == "image" and page.title_image_path:
        return maximum_size
    return _fit_font_size(page.title, FONT_NARROW_BOLD, maximum_size, minimum_size, maximum_width)


def _title_width(page: StickerPage, height: float) -> float:
    if page.title_mode == "image" and page.title_image_path:
        image_path = Path(page.title_image_path)
        if image_path.exists():
            width, _height = _image_size_for_height(str(image_path), height)
            return width
    return pdfmetrics.stringWidth(page.title or "", FONT_NARROW_BOLD, height)


def _image_size_for_height(
    image_path: str,
    line_height: float,
    maximum_width: float | None = None,
) -> tuple[float, float]:
    reader = ImageReader(image_path)
    image_width, image_height = reader.getSize()
    if image_width <= 0 or image_height <= 0:
        return 0, 0
    width = image_width * (line_height / image_height)
    height = line_height
    if maximum_width is not None and width > maximum_width:
        scale = maximum_width / width
        width *= scale
        height *= scale
    return width, height


def _image_size_for_width(image_path: str, line_width: float) -> tuple[float, float]:
    reader = ImageReader(image_path)
    image_width, image_height = reader.getSize()
    if image_width <= 0 or image_height <= 0:
        return 0, 0
    height = image_height * (line_width / image_width)
    return line_width, height


# This file is a demo excerpt. The remaining implementation is private and cannot be shared here.
