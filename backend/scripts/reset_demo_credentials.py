"""Safely reset development-only demo passwords and student PINs from backend/.env.

Usage (Windows PowerShell from backend/):
    .\\.venv\\Scripts\\python.exe -m scripts.reset_demo_credentials --confirm

Security safeguards:
- Refuses execution if APP_ENV == "production", AUTH_MODE != "demo", or DEMO_AUTH_ENABLED is False.
- Requires explicit --confirm flag.
- Updates strictly records flagged is_demo_record=True.
- Resets brute-force lockout counters and bumps token_version so old JWTs revoke immediately.
- Never prints plaintext passwords, PINs, or password hashes.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.security import hash_secret
from app.db.seed import _validate_seed_environment
from app.db.session import create_db_engine
from app.models.user import ManagementUser, StudentRecord
from sqlalchemy.orm import sessionmaker


def reset_demo_credentials(settings: Settings) -> dict[str, int]:
    """Reset demo management password and demo student PINs to match active env settings."""
    if settings.APP_ENV == "production" or settings.AUTH_MODE != "demo" or not settings.DEMO_AUTH_ENABLED:
        raise RuntimeError(
            "Refusing to reset demo credentials: allowed only when APP_ENV!=production, "
            "AUTH_MODE=demo, and DEMO_AUTH_ENABLED=true."
        )

    _, _, mgmt_password, student_pin = _validate_seed_environment(settings)
    mgmt_hash = hash_secret(mgmt_password)
    student_hash = hash_secret(student_pin)

    engine = create_db_engine(settings.DATABASE_URL)
    SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    try:
        with SessionFactory() as db:
            mgmt_rows = list(
                db.scalars(select(ManagementUser).where(ManagementUser.is_demo_record.is_(True))).all()
            )
            for mgr in mgmt_rows:
                mgr.password_hash = mgmt_hash
                mgr.failed_login_attempts = 0
                mgr.locked_until = None
                mgr.token_version += 1
                db.add(mgr)

            student_rows = list(
                db.scalars(select(StudentRecord).where(StudentRecord.is_demo_record.is_(True))).all()
            )
            for stu in student_rows:
                stu.verification_hash = student_hash
                stu.failed_login_attempts = 0
                stu.locked_until = None
                stu.token_version += 1
                db.add(stu)

            db.commit()
            return {
                "demo_management_updated": len(mgmt_rows),
                "demo_students_updated": len(student_rows),
            }
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Reset Campus360 AI demo credentials cleanly from .env.")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Explicit safeguard confirmation required to rotate demo hashes.",
    )
    args = parser.parse_args()

    if not args.confirm:
        print("Aborted: pass --confirm to reset development demo credentials from backend/.env.")
        return 2

    settings = get_settings()
    res = reset_demo_credentials(settings)
    print(
        f"Demo credentials reset cleanly from environment: "
        f"management_updated={res['demo_management_updated']}, "
        f"students_updated={res['demo_students_updated']}. Prior demo sessions invalidated."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
