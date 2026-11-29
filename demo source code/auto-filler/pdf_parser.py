"""PDF Parser for THEMA PLUS packing order sheets.

Extracts header metadata (Order Number, Delivery Date, Reference, Supplier ID,
Color, Title/Designation) and item table details (Item Code, Size, Item ID,
EAN-13 barcode, Quantity).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pypdf


@dataclass
class ParsedItem:
    item_code: str
    size: str
    item_id: str
    ean_code: str
    quantity: str = ""
    unit_price: str = ""
    total_price: str = ""


@dataclass
class ParsedOrderSheet:
    file_path: Path
    order_number: str = ""
    order_date: str = ""
    delivery_date: str = ""
    delivery_year: str = ""
    delivery_month: int = 0
    season_letter: str = ""
    season_code: str = ""
    barcode_order_id: str = ""
    reference: str = ""
    supplier_code: str = ""
    supplier_id: str = ""
    thema_plus_code: str = ""
    designation: str = ""
    color: str = "Pack"
    customs_designation: str = ""
    detected_audience: Literal["boys", "girls"] = "boys"
    items: list[ParsedItem] = field(default_factory=list)


def compute_season_letter(month: int) -> str:
    """Computes season letter suffix from delivery month (1-12).

    1-3: A
    4-6: B
    7-9: C
    10-12: D
    """
    if 1 <= month <= 3:
        return "A"
    if 4 <= month <= 6:
        return "B"
    if 7 <= month <= 9:
        return "C"
    if 10 <= month <= 12:
        return "D"
    return ""


def parse_order_pdf(pdf_path: Path | str) -> ParsedOrderSheet:
    """Parses a THEMA PLUS order PDF and extracts all fields."""
    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"PDF file not found: {path}")

    reader = pypdf.PdfReader(str(path))
    if not reader.pages:
        raise ValueError(f"PDF file is empty: {path}")

    # Extract text using layout mode for structured column preservation
    full_text = ""
    for page in reader.pages:
        text = page.extract_text(extraction_mode="layout") or ""
        full_text += text + "\n"

    parsed = ParsedOrderSheet(file_path=path)

    # 1. Order Number (e.g., 'Order number: 9000002401')
    m_order = re.search(r"Order\s+number:\s*(\d+)", full_text, re.IGNORECASE)
    if m_order:
        parsed.order_number = m_order.group(1).strip()

    # 2. Order Date (e.g., 'Order date: 09/10/2026')
    m_odate = re.search(r"Order\s+date:\s*([0-9]{1,2}/[0-9]{1,2}/[0-9]{4})", full_text, re.IGNORECASE)
    if m_odate:
        parsed.order_date = m_odate.group(1).strip()

    # 3. Delivery Date (format dd/mm/yyyy, e.g., 'Delivery date: 24/03/2027')
    m_deliv = re.search(r"Delivery\s+date:\s*([0-9]{1,2})/([0-9]{1,2})/([0-9]{4})", full_text, re.IGNORECASE)
    if m_deliv:
        day = m_deliv.group(1)
        month_str = m_deliv.group(2)
        year_str = m_deliv.group(3)
        parsed.delivery_date = f"{day}/{month_str}/{year_str}"
        parsed.delivery_year = year_str
        try:
            parsed.delivery_month = int(month_str)
            parsed.season_letter = compute_season_letter(parsed.delivery_month)
            parsed.season_code = f"{parsed.delivery_year}{parsed.season_letter}"
        except ValueError:
            pass

    # 4. Computed Order ID: Order Number + ' / ' + Year + Season Letter
    if parsed.order_number and parsed.season_code:
        parsed.barcode_order_id = f"{parsed.order_number} / {parsed.season_code}"
    elif parsed.order_number:
        parsed.barcode_order_id = parsed.order_number

    # 5. Reference (e.g., 'Reference: DEMO 51')
    m_ref = re.search(r"Reference:\s*([^\n\r]+)", full_text, re.IGNORECASE)
    if m_ref:
        raw_ref = m_ref.group(1).strip()
        parts = re.split(r"\s{2,}", raw_ref)
        parsed.reference = parts[0].strip()

    # 6. Supplier code / Thema Plus code
    m_supcode = re.search(r"Supplier\s+code:\s*([^\n\r]+)", full_text, re.IGNORECASE)
    if m_supcode:
        parsed.supplier_code = m_supcode.group(1).strip()

    m_themacode = re.search(r"Thema\s+Plus\s+code:\s*([^\n\r]+)", full_text, re.IGNORECASE)
    if m_themacode:
        parsed.thema_plus_code = m_themacode.group(1).strip()

    # 7. FOR LABELLING section (Designation / Title, Color, Supplier ID)
    m_labelling = re.search(
        r"FOR\s+LABELLING\s*(.*?)(?=FOR\s+CUSTOMS|\Z)",
        full_text,
        re.DOTALL | re.IGNORECASE,
    )
    if m_labelling:
        lbl_text = m_labelling.group(1)
        m_desig = re.search(r"Designation:\s*([^\n\r]+)", lbl_text, re.IGNORECASE)
        if m_desig:
            parsed.designation = m_desig.group(1).strip()

        m_col = re.search(r"Color:\s*([^\n\r]+)", lbl_text, re.IGNORECASE)
        if m_col:
            parsed.color = m_col.group(1).strip()

        m_supp = re.search(r"Supplier\s+ID:\s*(\d+)", lbl_text, re.IGNORECASE)
        if m_supp:
            parsed.supplier_id = m_supp.group(1).strip()

    # If Supplier ID was not found in LABELLING, check Thema Plus code
    if not parsed.supplier_id and parsed.thema_plus_code.isdigit():
        parsed.supplier_id = parsed.thema_plus_code

    # If Title was not found in LABELLING, fallback to first occurrence above Content
    if not parsed.designation:
        m_top_desig = re.search(
            r"(?:LOT\s+DE\s+[^\n\r]+|SET\s+OF\s+[^\n\r]+)",
            full_text,
            re.IGNORECASE,
        )
        if m_top_desig:
            parsed.designation = m_top_desig.group(0).strip()

    # 8. FOR CUSTOMS DOCUMENTS section
    m_customs = re.search(
        r"FOR\s+CUSTOMS\s+DOCUMENTS\s*(.*?)(?=Item\s+Code|\Z)",
        full_text,
        re.DOTALL | re.IGNORECASE,
    )
    if m_customs:
        cust_text = m_customs.group(1)
        m_cdesig = re.search(r"Designation:\s*([^\n\r]+)", cust_text, re.IGNORECASE)
        if m_cdesig:
            parsed.customs_designation = m_cdesig.group(1).strip()

    # 9. Audience detection
    customs_upper = (parsed.customs_designation + " " + full_text).upper()
    if any(word in customs_upper for word in ("WOMEN", "FEMME", "GIRL", "FILLE")):
        parsed.detected_audience = "girls"
    elif any(word in customs_upper for word in ("MEN", "HOMME", "BOY", "GARÇON", "GARCON")):
        parsed.detected_audience = "boys"

    # 10. Extract Item table rows
    parsed.items = _extract_table_items(full_text)

    # Double check audience from item sizes if customs text didn't clearly specify
    if parsed.items:
        sizes = [it.size.upper() for it in parsed.items]
        # Girls typically have sizes like 38/40, 42/44, 46/48
        if any("/" in s or s in ("38", "40", "42", "44", "46", "48", "50", "52", "54", "56") for s in sizes):
            parsed.detected_audience = "girls"
        elif any(s in ("S", "M", "L", "XL", "XXL", "XXXL", "4XL", "5XL") for s in sizes):
            parsed.detected_audience = "boys"

    return parsed


# This file is a demo excerpt. The remaining implementation is private and cannot be shared here.
