"""Visual input pipeline: OCR extraction from explicitly uploaded images.

Privacy-first: images are only processed when the user explicitly uploads /
selects them (never captured silently). RapidOCR runs fully locally via
ONNX — no cloud OCR calls.

If the OCR engine is unavailable the module reports `is_available() == False`
and callers return a clear, recoverable error rather than a fake result.
"""
from __future__ import annotations

import io
import os
import re
from typing import Optional

import numpy as np

_engine = None
_engine_checked = False


def is_available() -> bool:
    return _get_engine() is not None


def _get_engine():
    global _engine, _engine_checked
    if _engine_checked:
        return _engine
    _engine_checked = True
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore
        _engine = RapidOCR()
    except Exception as e:
        print(f"[OCR] Engine unavailable: {e}")
        _engine = None
    return _engine


def _decode_image(image_bytes: bytes) -> Optional[np.ndarray]:
    """Decode image bytes into a BGR numpy array (as RapidOCR/Maintains expected)."""
    if not image_bytes:
        return None
    arr = np.frombuffer(image_bytes, np.uint8)
    import cv2
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return img if img is not None else None


# Heuristic language detection for code screenshots (fast, no model needed).
_CODE_HINTS = re.compile(
    r"(?i)\b(function|def|class|import|return|const|let|var|if\s*\(|print|"
    r"\bstd::|=>|->|\{\s*\}|null|nullptr|self\.|\bint\b|\bvoid\b)\b|"
    r"[{};()]+\s*[{};()]"
)


def looks_like_code(text: str) -> bool:
    if not text:
        return False
    code_lines = sum(1 for line in text.splitlines() if _CODE_HINTS.search(line))
    return code_lines >= 2 or code_lines / max(len(text.splitlines()), 1) > 0.4


def _contrast_enhanced(img: np.ndarray) -> np.ndarray:
    """Histogram-equalize a capture so OCR can read faint/washed-out text.

    Dark-theme apps, HDR/tonemapped screens and low-contrast UIs can produce
    text the detector misses at raw contrast (measured: a grey-on-grey
    screenshot yields 0 boxes raw but both lines after equalization). Returns
    the boosted image in BGR, ready for the engine.
    """
    import cv2
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    equalized = cv2.equalizeHist(gray)
    return cv2.cvtColor(equalized, cv2.COLOR_GRAY2BGR)


def _parse_result(result) -> dict:
    """Normalize a RapidOCR result into text + metadata ({} when empty)."""
    if not result:
        return {}
    lines = []
    confidence_sum = 0.0
    for item in result:
        # item: [box, text, score]
        if len(item) < 3:
            continue
        text = str(item[1]).strip()
        if not text:
            continue
        lines.append(text)
        try:
            confidence_sum += float(item[2])
        except (TypeError, ValueError):
            pass
    if not lines:
        return {}
    raw = "\n".join(lines)
    return {
        "text": raw,
        "line_count": len(lines),
        "avg_confidence": round(confidence_sum / len(lines), 3),
        "likely_code": looks_like_code(raw),
    }


def _merged(text):
    # Long runs of lowercase prose, excluding identifiers and URLs.
    return len(re.findall(r"(?<![\w./])[A-Z]?[a-z]{19,}(?![\w./])", text))


def _quality(parsed):
    text = parsed["text"]
    return (parsed["avg_confidence"] - 0.15 * min(3, _merged(text))
            + 0.01 * min(15, len(text.split())))


def extract_text(image_bytes: bytes) -> dict:
    """Retry empty, low-confidence or fused text once, retaining the better read."""
    engine = _get_engine()
    if engine is None:
        raise RuntimeError(
            "OCR engine is not available. Install: pip install rapidocr-onnxruntime"
        )

    img = _decode_image(image_bytes)
    if img is None:
        raise RuntimeError("Could not decode image. Use PNG/JPEG/WebP/BMP.")

    # RapidOCR consumes a numpy image; run on CPU and normalize output shapes.
    result, _elapse = engine(img)
    parsed = _parse_result(result)
    if not parsed or parsed["avg_confidence"] < 0.80 or _merged(parsed["text"]):
        try:
            import cv2
            enhanced = _contrast_enhanced(img)
            if max(img.shape[:2]) <= 1600:
                enhanced = cv2.resize(enhanced, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            result, _ = engine(enhanced)
            alt = _parse_result(result)
        except Exception:
            alt = {}
        if alt and (not parsed or (
                len(re.sub(r"\s", "", alt["text"])) >= 0.85 * len(re.sub(r"\s", "", parsed["text"]))
                and _quality(alt) > _quality(parsed))):
            parsed = alt

    if not parsed:
        raise RuntimeError("No text detected in the image (OCR returned empty).")
    return parsed


def extract_question(text: str) -> str:
    """Keep the scenario, all clauses, examples and constraints together."""
    lines = [line.rstrip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    # Remove only unambiguous edge controls. Never strip tokens inside code.
    controls = re.compile(r"(?:submit answer|next question|previous question|run code|"
                          r"question \d+ (?:of|/) \d+|time left[: ]+[\d:]+)", re.I)
    first, end = 0, len(lines)
    while first < end and controls.fullmatch(lines[first].strip()):
        first += 1
    while end > first and controls.fullmatch(lines[end-1].strip()):
        end -= 1
    body = "\n".join(lines[first:end])
    if looks_like_code(body) or re.search(
            r"(?im)^\s*(?:[A-D][.)]\s|(?:input|output|constraints|example\s*\d*)\s*:|```)", body):
        return body
    return re.sub(r"\s+", " ", body).strip()
