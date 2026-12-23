"""Shared secure CSV and Excel (.xlsx) import parsing and validation helpers."""

import csv
from io import BytesIO, StringIO
from typing import Literal

from fastapi import HTTPException, status
from openpyxl import load_workbook


def normalize_import_header(raw: object) -> str:
    """Normalize spreadsheet column header text consistently."""
    if raw is None:
        return ""
    return (
        str(raw)
        .replace("\ufeff", "")
        .strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )


def has_spreadsheet_formula_prefix(value: object) -> bool:
    """Detect spreadsheet formula injection prefixes (=, +, @, tab, CR)."""
    if value is None:
        return False
    text = str(value).lstrip()
    return text.startswith(("=", "+", "@", "\t", "\r"))


def sanitize_export_cell(value: object) -> object:
    """Neutralize CSV/Excel formula injection on exported text cells while preserving safe numbers."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    stripped = text.lstrip()
    if has_spreadsheet_formula_prefix(text) or stripped.startswith("-"):
        return f"'{text}"
    return text


def parse_active_status_cell(raw: object) -> bool:
    """Parse boolean/string active status cells cleanly, defaulting blank to True."""
    if raw is None or str(raw).strip() == "":
        return True
    normalized = str(raw).strip().lower()
    if normalized in {"active", "true", "1", "yes"}:
        return True
    if normalized in {"inactive", "false", "0", "no"}:
        return False
    raise ValueError("Status must be 'active' or 'inactive'.")


def detect_tabular_file_type(filename: str) -> Literal["csv", "xlsx"]:
    """Allow strictly .csv and .xlsx upload extensions."""
    lower_name = (filename or "").strip().lower()
    if lower_name.endswith(".csv"):
        return "csv"
    if lower_name.endswith(".xlsx"):
        return "xlsx"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported file type. Only .csv and .xlsx files are accepted.",
    )


def read_validated_tabular_rows(
    *,
    filename: str,
    raw_bytes: bytes,
    max_file_bytes: int,
    max_rows: int,
) -> tuple[Literal["csv", "xlsx"], list[str], list[tuple[int, list[object]]]]:
    """Enforce size, extension, magic-bytes, and row limits before parsing CSV/XLSX rows."""
    file_type = detect_tabular_file_type(filename)

    if len(raw_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > max_file_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_file_bytes // (1024 * 1024)} MB.",
        )

    if file_type == "csv":
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file must be UTF-8 encoded.",
            ) from exc

        reader = csv.reader(StringIO(text))
        all_rows = list(reader)
        if not all_rows:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file is empty.",
            )
        headers = [normalize_import_header(cell) for cell in all_rows[0]]
        data_rows: list[tuple[int, list[object]]] = []
        for idx, row in enumerate(all_rows[1:], start=2):
            if not any(str(cell).strip() for cell in row):
                continue
            data_rows.append((idx, list(row)))
            if len(data_rows) > max_rows:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Import exceeds maximum allowed {max_rows} rows.",
                )
        return file_type, headers, data_rows

    if not raw_bytes.startswith(b"PK\x03\x04"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded .xlsx file is invalid or corrupted.",
        )

    try:
        wb = load_workbook(BytesIO(raw_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to parse Excel (.xlsx) workbook.",
        ) from exc

    try:
        ws = wb.active
        if ws is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Excel sheet is empty.",
            )
        iterator = ws.iter_rows(values_only=True)
        header_row = next(iterator, None)
        if not header_row:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Excel sheet is empty.",
            )
        headers = [normalize_import_header(cell) for cell in header_row]
        data_rows = []
        for idx, row in enumerate(iterator, start=2):
            if not any(cell is not None and str(cell).strip() for cell in row):
                continue
            data_rows.append((idx, list(row)))
            if len(data_rows) > max_rows:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Import exceeds maximum allowed {max_rows} rows.",
                )
        return file_type, headers, data_rows
    finally:
        wb.close()
