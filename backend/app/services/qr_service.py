"""On-demand QR code generation and bulk ZIP packaging service.

Encodes strictly `{PUBLIC_APP_BASE_URL}/report/{facility_code}` without student PII,
credentials, or hardcoded localhost URLs.
"""

from collections.abc import Sequence
from io import BytesIO
import re
from typing import Literal
from urllib.parse import urlparse
import zipfile

import cv2
from fastapi import HTTPException, status
import numpy as np
from PIL import Image, ImageOps
import qrcode
from qrcode.image.svg import SvgPathImage

from app.core.config import Settings
from app.models.facility import Facility

_LOOPBACK_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1"})
_SAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9_-]+")
_REPORT_PATH_RE = re.compile(r"/report/([A-Za-z0-9_-]+)/?$")
_DIRECT_FACILITY_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,62}[A-Z0-9]$")


def validate_public_app_base_url(settings: Settings) -> str:
    """Validate and return smartphone-reachable base URL (rejecting localhost)."""
    raw = (settings.PUBLIC_APP_BASE_URL or "").strip().rstrip("/")
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()

    if parsed.scheme not in {"http", "https"} or not host:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PUBLIC_APP_BASE_URL must be a valid http(s) URL before generating QR codes.",
        )

    if host in _LOOPBACK_HOSTS or host.endswith(".localhost"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "PUBLIC_APP_BASE_URL cannot use localhost or 127.0.0.1 for smartphone QR codes. "
                "Set PUBLIC_APP_BASE_URL in backend/.env to your LAN IPv4 address or public domain."
            ),
        )

    return raw


def try_build_facility_report_url(facility_code: str, settings: Settings) -> str | None:
    """Return QR target URL if PUBLIC_APP_BASE_URL is valid for mobile scanning, else None."""
    try:
        return build_facility_report_url(facility_code, settings)
    except HTTPException:
        return None


def build_facility_report_url(facility_code: str, settings: Settings) -> str:
    """Construct the canonical absolute QR destination URL for a facility."""
    base_url = validate_public_app_base_url(settings)
    clean_code = facility_code.strip().upper()
    if not clean_code or "/" in clean_code or "\\" in clean_code or ".." in clean_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid facility code for QR generation.",
        )
    return f"{base_url}/report/{clean_code}"


def sanitize_download_filename(raw_value: str, fallback: str = "qr_label") -> str:
    """Strip unsafe path characters from download or ZIP entry filenames."""
    cleaned = _SAFE_FILENAME_CHARS.sub("_", raw_value.strip()).strip("_-")
    return (cleaned or fallback)[:80]


def generate_qr_png_bytes(target_url: str) -> bytes:
    """Generate a high-contrast black-on-white QR PNG with H-level error correction."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=4,
    )
    qr.add_data(target_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def generate_qr_svg_bytes(target_url: str) -> bytes:
    """Generate a crisp vector SVG QR code with white background."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
        image_factory=SvgPathImage,
    )
    qr.add_data(target_url)
    qr.make(fit=True)
    img = qr.make_image()
    buffer = BytesIO()
    img.save(buffer)
    svg_text = buffer.getvalue().decode("utf-8")
    # Ensure white background behind path so printed/viewed SVGs remain high-contrast.
    if "<svg " in svg_text and 'style="' not in svg_text.split(">", 1)[0]:
        svg_text = svg_text.replace("<svg ", '<svg style="background-color:#ffffff" ', 1)
    return svg_text.encode("utf-8")


def generate_qr_asset(
    facility: Facility,
    *,
    fmt: Literal["png", "svg"],
    settings: Settings,
) -> tuple[bytes, str, str, str]:
    """Generate on-demand QR asset returning (bytes, media_type, filename, target_url)."""
    target_url = build_facility_report_url(facility.facility_code, settings)
    safe_code = sanitize_download_filename(facility.facility_code, "facility")

    if fmt == "svg":
        return (
            generate_qr_svg_bytes(target_url),
            "image/svg+xml",
            f"campus360-qr-{safe_code}.svg",
            target_url,
        )

    return (
        generate_qr_png_bytes(target_url),
        "image/png",
        f"campus360-qr-{safe_code}.png",
        target_url,
    )


def build_bulk_qr_zip(
    facilities: Sequence[Facility],
    *,
    fmt: Literal["png", "svg"],
    settings: Settings,
) -> bytes:
    """Generate an in-memory ZIP archive of QR images for selected facilities."""
    validate_public_app_base_url(settings)
    zip_buffer = BytesIO()
    used_names: set[str] = set()

    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for facility in facilities:
            content, _media_type, _base_filename, _url = generate_qr_asset(
                facility,
                fmt=fmt,
                settings=settings,
            )
            safe_code = sanitize_download_filename(facility.facility_code, "facility")
            safe_block = sanitize_download_filename(facility.block_name, "block")
            safe_room = sanitize_download_filename(facility.room_number, "room")
            entry_stem = f"{safe_code}_{safe_block}_{safe_room}"
            candidate = f"{entry_stem}.{fmt}"
            counter = 2
            while candidate in used_names:
                candidate = f"{entry_stem}_{counter}.{fmt}"
                counter += 1
            used_names.add(candidate)
            archive.writestr(candidate, content)

    return zip_buffer.getvalue()


def extract_facility_code_from_qr_payload(raw_value: str) -> str | None:
    """Safely extract only a Campus360 facility code from a decoded QR payload."""
    cleaned = raw_value.strip()
    if not cleaned:
        return None

    parsed = urlparse(cleaned)
    if parsed.scheme in {"http", "https"} and parsed.path:
        match = _REPORT_PATH_RE.search(parsed.path)
        if match:
            candidate = match.group(1).strip().upper()
            return candidate if _DIRECT_FACILITY_CODE_RE.match(candidate) else None
        return None

    upper = cleaned.upper()
    if _DIRECT_FACILITY_CODE_RE.match(upper):
        return upper
    return None


def _try_decode_qr_strings(detector: cv2.QRCodeDetector, image: np.ndarray) -> list[str]:
    results: list[str] = []
    ok, decoded_list, _pts, _ = detector.detectAndDecodeMulti(image)
    if ok and decoded_list:
        results.extend(item for item in decoded_list if item)
    if not results:
        single_val, _pts, _ = detector.detectAndDecode(image)
        if single_val:
            results.append(single_val)
    return results


def decode_qr_facility_code_from_image(image_bytes: bytes) -> str:
    """Decode a QR image in memory and extract a valid Campus360 facility code."""
    with Image.open(BytesIO(image_bytes)) as raw_img:
        rgb_img = ImageOps.exif_transpose(raw_img).convert("RGB")
        full_rgb = np.asarray(rgb_img)

    bgr = cv2.cvtColor(full_rgb, cv2.COLOR_RGB2BGR)
    height, width = bgr.shape[:2]

    candidates: list[np.ndarray] = []
    max_side = max(width, height)
    if max_side > 1400:
        scale = 1400.0 / float(max_side)
        resized = cv2.resize(
            bgr,
            (max(1, int(width * scale)), max(1, int(height * scale))),
            interpolation=cv2.INTER_AREA,
        )
        candidates.append(resized)
    candidates.append(bgr)

    base_for_enh = candidates[0]
    gray = cv2.cvtColor(base_for_enh, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    candidates.append(gray)
    candidates.append(clahe)

    if min(height, width) >= 200:
        y0, y1 = int(height * 0.15), int(height * 0.85)
        x0, x1 = int(width * 0.15), int(width * 0.85)
        candidates.append(bgr[y0:y1, x0:x1])

    detector = cv2.QRCodeDetector()
    saw_any_qr_payload = False
    for frame in candidates:
        decoded_values = _try_decode_qr_strings(detector, frame)
        for val in decoded_values:
            saw_any_qr_payload = True
            code = extract_facility_code_from_qr_payload(val)
            if code:
                return code

    if saw_any_qr_payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The scanned QR code is not a valid Campus360 AI facility label.",
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Could not detect a clear QR code in that photo. Move closer, ensure good lighting, or type the printed FAC- code.",
    )
