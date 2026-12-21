# Transport Business Management System (TBMS)

A full-stack **Transport Business Management System** built for **BUTS** (`BUTS Bombay`), replacing manual Excel workbooks (`BUTS 2026-27.xlsx`) with a unified web platform for freight brokerage, owned-fleet operations, fuel pump ledgers, driver settlements, and financial reporting.

---

## Key Features

- **Freight Brokerage (`#OP` & `$SP`)**: Unified trip records tracking both Party Receivables (`$SP`) and Operator Payables (`#OP`), freight rates, mamul/commissions, multi-tranche advances, Hammali/TDS adjustments, POD status, brokerage margins, and batch settlements.
- **Own-Fleet Operations**: Vehicle trip registers, route expenses (`Dr Advance`, `Uria` / DEF, `Toll & Ext`), round-trip odometer cycles (`Start KM` / `End KM`), driver settlements (`Driver +/-`), driver reports, vehicle overheads, monthly EMIs, and legacy `Self Vehicle Balance` tracking.
- **Fuel Pump & Diesel Management**: Track fuel pump credit payments, diesel fills with running credit balances, payment QR uploads, and optional linking of diesel slips to market-vehicle `#OP` trip advances.
- **Vehicle-Wise P&L & Reports**: Dynamic Financial Year (e.g., `2025-26`, `2026-27`) and "Till Today" P&L aggregation, EMI installment tracking, pending POD & outstanding ledgers, and vehicle compliance expiry alerts (Insurance, Fitness, PUCC, National Permit, Permit, Road Tax).
- **Excel & PDF Workflows**:
  - Import legacy BUTS `.xlsx` workbooks (`scripts/import_buts_excel.py`)
  - Export filtered ledgers and P&L reports to `.xlsx` via `OpenPyXL`
  - Generate formatted PDF slips and statements via `ReportLab`
- **Additional Modules**: Master data management (vehicles, transporters, operators, routes, drivers, fuel pumps), credit card tracking, user profile, website content management, and role-based JWT authentication.

---

## Tech Stack

- **Backend**: Python, FastAPI, Motor / PyMongo (MongoDB), Pydantic v2, `python-jose`, `bcrypt`, OpenPyXL, ReportLab
- **Frontend**: Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui, Lucide React
- **Database**: MongoDB (`localhost:27017` by default)
- **Testing**: Pytest + HTTPX (backend)

---

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── core/        # Config, MongoDB connection/indexes, JWT auth, bot protection
│   │   ├── routers/     # FastAPI v1 API endpoints (/api/v1/*)
│   │   ├── schemas/     # Pydantic request/response schemas
│   │   ├── services/    # Excel import/export and PDF generation services
│   │   └── main.py      # FastAPI application entrypoint
│   ├── tests/           # Pytest test suite
│   ├── .env.example     # Backend environment template
│   └── requirements.txt # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── app/         # Next.js App Router pages (dashboard, brokerage, own-fleet, pnl, pump, etc.)
│   │   ├── components/  # Reusable UI and domain components
│   │   ├── context/     # Auth context
│   │   └── lib/         # API client and utilities
│   ├── .env.example     # Frontend environment template
│   └── package.json     # Node dependencies and scripts
├── scripts/
│   ├── start_dev.sh         # Starts MongoDB check, admin seeding, FastAPI, and Next.js
│   ├── seed_admin.py        # Creates MongoDB indexes and initial admin user
│   └── import_buts_excel.py # CLI importer for BUTS .xlsx workbooks
└── docs/
    ├── business-requirements.md
    ├── calculation-rules.md
    ├── database-design.md
    ├── development-roadmap.md
    └── excel-analysis.md
```

---

## Getting Started

### Prerequisites

- **Python** (3.11+ recommended; tested with Python 3.13)
- **Node.js** & **npm**
- **MongoDB** running locally on `localhost:27017` (or a configured `MONGODB_URL`)

### 1. Backend Setup

```bash
cd backend
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Review `backend/.env` and update `JWT_SECRET_KEY`, `DEFAULT_ADMIN_PASSWORD`, or `MONGODB_URL` as needed.

### 2. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env.local
```

By default, `frontend/.env.local` points `NEXT_PUBLIC_API_BASE_URL` to `http://localhost:8000/api/v1`.

### 3. Seed Admin User & Run Development Servers

From the repository root, run the helper script (requires `mongosh` and local MongoDB running on `localhost:27017`):

```bash
./scripts/start_dev.sh
```

Or start each service manually:

```bash
# Seed initial admin user (from backend/)
cd backend
./venv/bin/python ../scripts/seed_admin.py

# Start FastAPI backend (http://localhost:8000)
./venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# In another terminal, start Next.js frontend (http://localhost:3000)
cd frontend
npm run dev
```

Once running:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000/api/v1
- **API Docs (Swagger UI)**: http://localhost:8000/docs

### 4. Optional: Import Legacy Excel Workbook

After seeding the admin user, import a BUTS `.xlsx` workbook into MongoDB:

```bash
cd backend
./venv/bin/python ../scripts/import_buts_excel.py /path/to/BUTS_2026-27.xlsx 2026-27
```

---

## Running Tests & Checks

```bash
# Backend tests
cd backend
./venv/bin/pytest

# Frontend lint & build
cd frontend
npm run lint
npm run build
```

---

## Documentation

Detailed specifications and design notes live in [`docs/`](./docs/):

- [Business Requirements](./docs/business-requirements.md)
- [Calculation Rules](./docs/calculation-rules.md)
- [Database Design](./docs/database-design.md)
- [Development Roadmap](./docs/development-roadmap.md)
- [Excel Workbook Analysis](./docs/excel-analysis.md)
