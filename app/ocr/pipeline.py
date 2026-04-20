import cv2
import numpy as np
import pytesseract
from pytesseract import Output
import re
from typing import Tuple, Dict, Any, Optional
from datetime import datetime


def preprocess(image_bytes: bytes) -> np.ndarray:
    """
    Stage 1 — Image preprocessing for maximum OCR accuracy.
    Steps: decode → greyscale → dark-mode fix → deskew → denoise → adaptive threshold → 2x upscale
    """
    nparr = np.frombuffer(image_bytes, np.uint8)
    img   = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise ValueError("Could not decode image. Make sure it is a valid JPEG or PNG.")

    # Convert to greyscale
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Dark mode screenshots (light text on dark bg) — invert so text is dark
    if grey.mean() < 128:
        grey = cv2.bitwise_not(grey)

    # Deskew
    grey = _deskew(grey)

    # Denoise
    grey = cv2.fastNlMeansDenoising(grey, h=10, templateWindowSize=7, searchWindowSize=21)

    # Adaptive threshold handles uneven lighting in phone screenshots
    grey = cv2.adaptiveThreshold(
        grey, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=11,
        C=2,
    )

    # 2× upscale — improves OCR on small text (UPI amounts on older phones)
    h, w = grey.shape
    grey = cv2.resize(grey, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)

    return grey


def _deskew(img: np.ndarray) -> np.ndarray:
    """Detect and correct image skew using image moments."""
    thresh  = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    moments = cv2.moments(thresh)
    if abs(moments["mu02"]) < 1e-2:
        return img
    skew  = 0.5 * np.arctan2(2 * moments["mu11"], moments["mu20"] - moments["mu02"])
    angle = np.degrees(skew)
    # Only correct small angles — large angles are likely intentional rotation
    if abs(angle) > 15:
        return img
    h, w = img.shape
    M    = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def extract_text(processed_image: np.ndarray) -> Tuple[str, float]:
    """
    Stage 2 — Run Tesseract OCR and compute mean word confidence.
    Returns (raw_text, confidence_0_to_1)
    """
    config   = "--oem 3 --psm 6"
    raw_text = pytesseract.image_to_string(processed_image, config=config, lang="eng")

    df              = pytesseract.image_to_data(processed_image, config=config, output_type=Output.DATAFRAME)
    confident_words = df[df["conf"] > 0]["conf"]
    mean_conf       = float(confident_words.mean()) / 100.0 if not confident_words.empty else 0.0

    return raw_text.strip(), mean_conf


def parse_fields(raw_text: str) -> Dict[str, Any]:
    """
    Stage 3 — Regex extraction of amount, UPI ID, merchant name, and date.
    """
    # Amount: ₹1,234.56 or Rs. 1234 or INR 500
    amount_match = re.search(
        r"(?:₹|Rs\.?\s*|INR\s*)([\d,]+(?:\.\d{1,2})?)",
        raw_text,
        re.IGNORECASE,
    )
    amount = None
    if amount_match:
        try:
            amount = float(amount_match.group(1).replace(",", ""))
        except ValueError:
            pass

    # UPI ID: word@word pattern
    upi_match = re.search(r"[\w.\-]+@[\w.\-]+", raw_text)
    upi_id    = upi_match.group(0) if upi_match else None

    # Date: DD/MM/YYYY, DD-MM-YYYY, or "12 Jan 2024"
    date_val = None
    date_patterns = [
        (r"\b(\d{2})[\/\-](\d{2})[\/\-](\d{4})\b", "numeric"),
        (r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})\b", "named"),
    ]
    for pattern, fmt in date_patterns:
        m = re.search(pattern, raw_text, re.IGNORECASE)
        if m:
            try:
                if fmt == "named":
                    date_val = datetime.strptime(m.group(0), "%d %b %Y").date()
                else:
                    date_val = datetime.strptime(
                        f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %m %Y"
                    ).date()
                break
            except ValueError:
                continue

    merchant = _extract_merchant(raw_text, amount_match)

    return {
        "amount":   amount,
        "upi_id":   upi_id,
        "merchant": merchant,
        "date":     date_val,
        "raw_text": raw_text,
    }


def _extract_merchant(text: str, amount_match) -> Optional[str]:
    """Heuristic: return the line immediately before the amount line."""
    if amount_match is None:
        return None
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    amount_line_idx = None
    for i, line in enumerate(lines):
        if re.search(r"(?:₹|Rs\.?\s*|INR)", line, re.IGNORECASE):
            amount_line_idx = i
            break
    if amount_line_idx and amount_line_idx > 0:
        candidate = lines[amount_line_idx - 1]
        if len(candidate) > 3 and not re.fullmatch(r"[\d\s]+", candidate):
            return candidate
    return None


def run_pipeline(image_bytes: bytes) -> Dict[str, Any]:
    """
    Full pipeline entry point: preprocess → extract_text → parse_fields.
    Returns all parsed fields + confidence score.
    """
    processed            = preprocess(image_bytes)
    raw_text, confidence = extract_text(processed)
    fields               = parse_fields(raw_text)
    fields["confidence_score"] = confidence
    return fields
