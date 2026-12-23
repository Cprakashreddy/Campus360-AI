"""Separate secure CLI utility for provisioning demo PINs to student records.

Import templates intentionally exclude passwords and PINs. Administrators run this
separate process in non-production demo mode to assign a student's Argon2id PIN hash.

Usage:
    python -m app.db.provision_pin --roll-number 22CS1045
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_secret, normalize_roll_number
from app.db.session import SessionLocal
from app.models.user import StudentRecord


def provision_student_demo_pin(roll_number: str, pin: str) -> None:
    """Hash and persist a demo PIN for an existing student record."""
    settings = get_settings()
    if settings.APP_ENV == "production" or settings.AUTH_MODE != "demo" or not settings.DEMO_AUTH_ENABLED:
        raise RuntimeError("Demo PIN provisioning is disabled outside demo mode.")

    if len(pin.strip()) < 4 or len(pin.strip()) > 32 or any(ch.isspace() for ch in pin):
        raise ValueError("PIN must be 4-32 non-whitespace characters.")

    normalized_roll = normalize_roll_number(roll_number)
    with SessionLocal() as db:
        student = db.scalar(
            select(StudentRecord).where(StudentRecord.roll_number == normalized_roll)
        )
        if student is None:
            raise LookupError(f"Student record {normalized_roll} was not found.")

        student.verification_hash = hash_secret(pin)
        student.is_demo_record = True
        student.failed_login_attempts = 0
        student.locked_until = None
        db.add(student)
        db.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision a demo verification PIN for a student.")
    parser.add_argument("--roll-number", required=True, help="Student roll number (e.g. 22CS1045)")
    parser.add_argument("--pin", required=False, help="Optional PIN; prompted securely if omitted")
    args = parser.parse_args()

    pin_value = args.pin or getpass.getpass("Enter demo verification PIN (4-32 chars): ")
    try:
        provision_student_demo_pin(args.roll_number, pin_value)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Demo PIN provisioned securely (Argon2id hashed) for {normalize_roll_number(args.roll_number)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
