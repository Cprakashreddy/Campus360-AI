# Contributing to Campus360 AI

Thank you for helping improve **Campus360 AI – QR-Based Online Complaint System** (*Scan. Report. Resolve.*).

## Engineering Standards
- **Two-Role Domain Boundary:** Keep strictly to `Student` and `Management` portals. Do not add a Faculty or external Technician login portal unless explicitly approved by institutional governance.
- **Synthetic Data Only:** All committed datasets, fixture seeds, screenshots, and demo databases must contain 100% synthetic academic records. Never commit real student PII, `.env` secrets, SQLite `.db` files, or uploaded image evidence.
- **Schema Changes:** Every SQLAlchemy ORM modification requires a reversible Alembic migration in `backend/alembic/versions/` and verification on existing database records.
- **Free & Open-Source Runtime:** Core classification, priority prediction, duplicate detection, PDF generation, and UI analytics must remain runnable completely offline on local CPU without paid cloud APIs.

## Pull Request Checklist
Before submitting changes:
1. Backend migrations & tests pass:
   ```powershell
   Set-Location backend
   .\.venv\Scripts\python.exe -m app.db.migrate
   .\.venv\Scripts\python.exe -m pytest -q
   ```
2. Frontend TypeScript, ESLint, and Next.js build pass cleanly:
   ```powershell
   Set-Location frontend
   npx tsc --noEmit
   npm run lint
   npm run build
   ```
3. Update `docs/` and run dependency checks if dependencies changed.
