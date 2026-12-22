# PS 11: School Procurement Forecast & Reorder Advisory

Builstry Services Technical Simulation, Batch 01 (14-27 December 2026)

## Team and roles
- Sanjay R (AI-FSD, solo): frontend, backend and AI feature

## Problem summary
Three schools sharing one centralized purchasing office currently manage procurement, stock tracking, and supplier quotation comparisons manually. Because shortages are usually noticed only when items run out, purchasing becomes reactive and there is no reliable way to forecast demand, check delivery reliability, or catch unusual pricing. This full-stack workbench provides role-scoped inventory ledgers, CSV usage imports, quotation OCR with price-fairness checks, calendar-aware demand forecasting compared against a baseline, reorder quantity advisories, and strict >₹25,000 Principal approvals with internal PO tracking.

## Folder structure
- `frontend/`  user interface (React, Vite, TypeScript, Tailwind CSS, Recharts, React Router, Axios)
- `backend/`   APIs, business logic, SQLAlchemy models, uploads, tests (Flask, JWT, PyMySQL)
- `backend/app/ml/` & `backend/app/services/`  AI/ML feature (forecasting, shortage/reorder advisory, supplier scoring, quotation OCR, read-only NL assistant)
- `database/`  MySQL 8 schema DDL (`mysql_schema.sql`) and read-only user setup (`mysql_readonly_user.sql`)
- `docs/`      API and database documentation (`API_DOCUMENTATION.md`, `DATABASE_DOCUMENTATION.md`)

## Setup
1. **Prerequisites:** Python 3.11+, Node.js 18+, MySQL Server 8.0, and (optional) Tesseract OCR for scanned quotations.
2. **Database setup (MySQL 8):**
   Create the `school_procurement` database and run [database/schema/mysql_readonly_user.sql](database/schema/mysql_readonly_user.sql) (replace placeholder passwords) to create the app user (`procurement_app`) and the SELECT-only user (`procurement_ro`) used by the natural-language assistant.
   *(Optional: use [database/schema/mysql_schema.sql](database/schema/mysql_schema.sql) to reverse-engineer the ER diagram in MySQL Workbench.)*
3. **Environment variables:**
   Copy `.env.example` to `.env` in this folder and configure `SECRET_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL`, `READONLY_DATABASE_URL`, and `TESSERACT_CMD` (if using Tesseract on Windows).
4. **Backend dependencies & seed data:**
   ```powershell
   cd backend
   pip install -r requirements.txt
   python seed.py --reset
   ```
   *(Loads synthetic demo data: 3 schools, 156 items, 10 suppliers, 18 months / 8,424 usage rows, 32 quotation files including 12 scans, 46 POs, forecasts, and reorder advisories. Do not run `--reset` after importing custom data.)*
5. **Frontend dependencies:**
   ```powershell
   cd frontend
   npm install
   ```

## Run
1. **Start the backend API** (`http://127.0.0.1:5000/api/health`):
   ```powershell
   cd backend
   python run.py
   ```
2. **Start the frontend UI** (`http://127.0.0.1:5173`):
   ```powershell
   cd frontend
   npm run dev
   ```
3. **Run automated backend acceptance tests:**
   ```powershell
   python -m pytest backend/tests/test_acceptance.py -v
   ```
4. **Demo login accounts (development only):**
   - Purchase Officer (all 3 schools): `officer` / `officer123`
   - Store Keeper (SCH-01): `keeper1` / `keeper123`
   - Principal (SCH-01): `principal1` / `principal123`
   - Admin (system-wide): `admin` / `admin123`

## AI usage record
See [AI_USAGE.md](AI_USAGE.md). Keep it updated as you work.

## Rules
Dummy or synthetic data only. Never commit secrets. Work on branches and open pull requests.
