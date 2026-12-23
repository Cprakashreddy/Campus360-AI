"""Secure image evidence validation, EXIF stripping, and private file storage."""

from dataclasses import dataclass
import io
from pathlib import Path
import re
from uuid import uuid4
import warnings

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import Settings

_ALLOWED_PIL_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class PreparedEvidenceFile:
    """Validated and EXIF-stripped image buffer ready to persist to private storage."""

    stored_filename: str
    original_filename: str
    mime_type: str
    file_bytes: bytes
    file_size: int


def sanitize_original_filename(raw_name: str | None, fallback_ext: str) -> str:
    """Extract a safe display filename without directory components or control chars."""
    base = Path((raw_name or "").replace("\\", "/")).name.strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        return f"evidence{fallback_ext}"
    if len(cleaned) > 180:
        stem = Path(cleaned).stem[:150]
        suffix = Path(cleaned).suffix[:20] or fallback_ext
        return f"{stem}{suffix}"
    return cleaned


def _resolve_safe_storage_path(upload_dir: Path, stored_filename: str) -> Path:
    """Ensure target path strictly resides inside the configured private upload directory."""
    if not stored_filename or "/" in stored_filename or "\\" in stored_filename or ".." in stored_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid evidence file identifier.",
        )
    resolved_dir = upload_dir.resolve()
    candidate = (resolved_dir / stored_filename).resolve()
    if not candidate.is_relative_to(resolved_dir):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid evidence storage path.",
        )
    return candidate


def validate_and_sanitize_image(
    *,
    raw_bytes: bytes,
    original_filename: str | None,
    settings: Settings,
) -> PreparedEvidenceFile:
    """Decode image via Pillow, reject SVG/corrupt/oversized bombs, and strip EXIF metadata."""
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )

    if len(raw_bytes) > settings.MAX_EVIDENCE_IMAGE_BYTES:
        max_mb = settings.MAX_EVIDENCE_IMAGE_BYTES / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Each evidence image must be {max_mb:.0f} MB or smaller.",
        )

    max_dim = settings.MAX_EVIDENCE_IMAGE_DIMENSION
    max_pixels = settings.MAX_EVIDENCE_IMAGE_PIXELS

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw_bytes)) as probe_img:
                img_format = (probe_img.format or "").upper()
                if img_format not in _ALLOWED_PIL_FORMATS:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Unsupported image format. Only valid JPEG, PNG, and WebP photos are permitted.",
                    )
                width, height = probe_img.size
                if width <= 0 or height <= 0:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid image dimensions.",
                    )
                if width > max_dim or height > max_dim or (width * height) > max_pixels:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Image dimensions ({width}x{height}) exceed safety limits "
                            f"(max {max_dim}x{max_dim} and {max_pixels:,} pixels)."
                        ),
                    )
                probe_img.verify()

            with Image.open(io.BytesIO(raw_bytes)) as decode_img:
                decode_img.load()
                transposed = ImageOps.exif_transpose(decode_img)
                mime_type, ext = _ALLOWED_PIL_FORMATS[img_format]
                out_buffer = io.BytesIO()

                if img_format == "JPEG":
                    if transposed.mode in {"RGBA", "LA", "P"}:
                        rgba_img = transposed.convert("RGBA")
                        rgb_bg = Image.new("RGB", rgba_img.size, (255, 255, 255))
                        rgb_bg.paste(rgba_img, mask=rgba_img.split()[3])
                        clean_img = rgb_bg
                    elif transposed.mode != "RGB":
                        clean_img = transposed.convert("RGB")
                    else:
                        clean_img = transposed
                    clean_img.save(out_buffer, format="JPEG", quality=88, optimize=True)
                elif img_format == "PNG":
                    clean_img = (
                        transposed.convert("RGBA")
                        if transposed.mode == "P"
                        else transposed
                    )
                    clean_img.save(out_buffer, format="PNG", optimize=True)
                else:
                    clean_img = (
                        transposed.convert("RGBA")
                        if transposed.mode == "P"
                        else transposed
                    )
                    clean_img.save(out_buffer, format="WEBP", quality=88)

                sanitized_bytes = out_buffer.getvalue()
    except HTTPException:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image resolution exceeds decompression safety limits.",
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid or intact JPEG, PNG, or WebP image.",
        ) from exc

    if len(sanitized_bytes) > settings.MAX_EVIDENCE_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Processed image exceeds maximum allowed size.",
        )

    stored_filename = f"{uuid4().hex}{ext}"
    safe_original = sanitize_original_filename(original_filename, ext)
    return PreparedEvidenceFile(
        stored_filename=stored_filename,
        original_filename=safe_original,
        mime_type=mime_type,
        file_bytes=sanitized_bytes,
        file_size=len(sanitized_bytes),
    )


async def prepare_evidence_uploads(
    files: list[UploadFile],
    settings: Settings,
) -> list[PreparedEvidenceFile]:
    """Read, validate, and sanitize up to MAX_EVIDENCE_IMAGES_PER_COMPLAINT image files."""
    if not files:
        return []

    if len(files) > settings.MAX_EVIDENCE_IMAGES_PER_COMPLAINT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You can attach at most {settings.MAX_EVIDENCE_IMAGES_PER_COMPLAINT} images per complaint.",
        )

    prepared: list[PreparedEvidenceFile] = []
    max_read = settings.MAX_EVIDENCE_IMAGE_BYTES + 1
    for upload in files:
        raw_bytes = await upload.read(max_read)
        if len(raw_bytes) > settings.MAX_EVIDENCE_IMAGE_BYTES:
            max_mb = settings.MAX_EVIDENCE_IMAGE_BYTES / (1024 * 1024)
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Each evidence image must be {max_mb:.0f} MB or smaller.",
            )
        prepared.append(
            validate_and_sanitize_image(
                raw_bytes=raw_bytes,
                original_filename=upload.filename,
                settings=settings,
            )
        )
    return prepared


def persist_evidence_files(
    prepared_files: list[PreparedEvidenceFile],
    upload_dir: Path,
) -> list[Path]:
    """Write validated evidence files into private storage, cleaning up on write errors."""
    if not prepared_files:
        return []

    resolved_dir = upload_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    written_paths: list[Path] = []
    try:
        for item in prepared_files:
            target = _resolve_safe_storage_path(resolved_dir, item.stored_filename)
            target.write_bytes(item.file_bytes)
            written_paths.append(target)
    except Exception:
        cleanup_stored_files(written_paths)
        raise
    return written_paths


def read_stored_evidence_bytes(upload_dir: Path, stored_filename: str) -> bytes:
    """Safely read stored evidence bytes without exposing disk paths."""
    target = _resolve_safe_storage_path(upload_dir, stored_filename)
    if not target.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence attachment file not found.",
        )
    return target.read_bytes()


def cleanup_stored_files(paths: list[Path]) -> None:
    """Best-effort deletion of uploaded files after failed DB transactions."""
    for path in paths:
        try:
            if path.is_file():
                path.unlink()
        except OSError:
            pass
