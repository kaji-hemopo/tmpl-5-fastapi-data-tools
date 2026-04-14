"""OCR service — PDF/image text extraction + structured data parsing."""
import io
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Lazy-load heavy deps to keep startup fast
_pytesseract = None
_pdfplumber = None


def _get_tesseract():
    global _pytesseract
    if _pytesseract is None:
        import pytesseract
        _pytesseract = pytesseract
    return _pytesseract


def _get_pdfplumber():
    global _pdfplumber
    if _pdfplumber is None:
        import pdfplumber
        _pdfplumber = pdfplumber
    return _pdfplumber


def extract_text_from_file(file_bytes: bytes, filename: str) -> str:
    """Extract text from PDF or image file.
    
    - PDFs: pdfplumber (preserves layout, handles Japanese well)
    - Images: pytesseract with Japanese+English OCR
    """
    ext = filename.lower().split(".")[-1]

    if ext == "pdf":
        return _extract_from_pdf(file_bytes)
    elif ext in ("png", "jpg", "jpeg", "tiff", "tif", "gif", "bmp"):
        return _extract_from_image(file_bytes)
    else:
        logger.warning(f"Unsupported file type: {ext}")
        return ""


def _extract_from_pdf(file_bytes: bytes) -> str:
    """Extract text from PDF using pdfplumber."""
    pdfplumber = _get_pdfplumber()
    text_parts = []
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                page_text = page.extract_text() or ""
                if page_text.strip():
                    text_parts.append(f"[Page {page_num}]\n{page_text}")
        return "\n\n".join(text_parts)
    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        # Fallback: try to get any text before error
        return f"[PDF extraction error: {e}]"


def _extract_from_image(file_bytes: bytes) -> str:
    """Extract text from image using pytesseract (Japanese + English)."""
    pytesseract = _get_tesseract()
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(file_bytes))
        # Tesseract config: Japanese+English, preserve layout with PSM
        text = pytesseract.image_to_string(
            img,
            lang="jpn+eng",
            config="--psm 6"
        )
        return text or ""
    except Exception as e:
        logger.error(f"Image OCR failed: {e}")
        return f"[OCR error: {e}]"


def extract_structured_data(text: str) -> dict[str, Any]:
    """Parse extracted text into structured fields using rule-based extraction.
    
    Handles: invoices, receipts, order forms.
    Falls back to raw_text passthrough if no patterns match.
    """
    import re

    if not text.strip():
        return {"raw_text": "", "fields": {}, "confidence": 0.0}

    fields = {}
    confidence = 0.5  # base confidence for any extraction

    # Try to extract date (YYYY-MM-DD or JP date formats)
    date_patterns = [
        r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?)",
        r"(\d{2}/\d{2}/\d{4})",
    ]
    for pat in date_patterns:
        m = re.search(pat, text)
        if m:
            fields["date"] = m.group(1)
            confidence += 0.1
            break

    # Try to extract total amount (¥ or JP yen amounts)
    amount_patterns = [
        r"[¥￥]\s*([\d,]+)",
        r"(?:合計|总计|総計|小計|請求額)[：:\s]*[¥￥]?\s*([\d,]+)",
        r"([\d,]+)\s*円",
    ]
    for pat in amount_patterns:
        m = re.search(pat, text)
        if m:
            fields["amount"] = m.group(1).replace(",", "")
            confidence += 0.15
            break

    # Try to extract vendor/company name (first line or near key terms)
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if lines:
        fields["vendor"] = lines[0][:100]  # first non-empty line
        confidence += 0.1

    # Try invoice number
    inv_patterns = [
        r"(?:請求書|Invoice|No|番号)[：:\s#]*([A-Z0-9-]+)",
        r"([A-Z]{2,}\d{4,})",
    ]
    for pat in inv_patterns:
        m = re.search(pat, text)
        if m:
            fields["invoice_number"] = m.group(1)
            confidence += 0.1
            break

    # Cap confidence at 0.95
    confidence = min(confidence, 0.95)

    return {
        "raw_text": text,
        "fields": fields,
        "confidence": round(confidence, 2),
    }
