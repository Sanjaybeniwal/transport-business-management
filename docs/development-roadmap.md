# Development Roadmap — Transport Business Management System (TBMS)

**Architecture Constraint:** Native local/server runtime (Python FastAPI + Next.js App Router + MongoDB). **No Docker or Docker Compose.**

---

## Phase 0: Analysis, Requirements & Business Rule Sign-off *(Current Phase)*
- [x] Deep-dive inspection of `BUTS 2026-27.xlsx` (all 8 worksheets, formulas, merges, formatting, external links, embedded QR images).
- [x] Initialize `transport-management-system/` folder skeleton (`backend/`, `frontend/`, `docs/`, `scripts/`).
- [x] Author requirement & design documents (`docs/excel-analysis.md`, `docs/business-requirements.md`, `docs/database-design.md`, `docs/calculation-rules.md`, `docs/development-roadmap.md`).
- [x] **Gate:** User reviews findings and clarifies the open business-rule questions. *(Approved Dec 20, 2026)*

---

## Phase 1: Environment Setup, Authentication & Project Foundation *(Completed)*
- **Backend (`backend/`):**
  - [x] Python virtual environment setup, FastAPI app structure (`app/core`, `app/schemas`, `app/routers`), MongoDB connection (`motor`), environment config (`.env`).
  - [x] JWT authentication (`/api/v1/auth/login`, `/api/v1/auth/refresh`, `/api/v1/auth/me`) + role-based permissions (`admin`, `operations`, `accounts`, `viewer`) + seed admin script in `scripts/seed_admin.py`.
- **Frontend (`frontend/`):**
  - [x] Next.js App Router + TypeScript + Tailwind CSS + `shadcn/ui` setup.
  - [x] Auth context (`src/context/auth-context.tsx`), API client with token refresh (`src/lib/api.ts`), `/login` page, and protected `/dashboard` shell.
- **Scripts (`scripts/`):**
  - [x] Non-Docker local dev runner script (`scripts/start_dev.sh`) and admin seed script (`scripts/seed_admin.py`).

---

## Phase 2: Master Data & Vehicle Compliance Registry *(Completed)*
- **Backend & Frontend CRUD:**
  - [x] Vehicles Master (`OWNED_COMMERCIAL`, `OWNED_SUPPORT`, `MARKET`), including Chassis/Engine No., Monthly EMI, KM rate, and compliance dates (`Insurance`, `Fitness`, `PUCC`, `N.P.`, `Permit`, `Tax`, `Service KM/Date`) in [vehicles.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/vehicles.py) and [vehicles/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/vehicles/page.tsx).
  - [x] Parties Master (`TRANSPORTER`, `OPERATOR`, `BOTH`) and Routes Master in [parties.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/parties.py), [routes.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/routes.py), and [masters/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/masters/page.tsx).
  - [x] Compliance Alert Endpoint (`/api/v1/vehicles/compliance-alerts`) & Dashboard Compliance Watchlist widget in [dashboard/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/dashboard/page.tsx).

---

## Phase 3: Brokerage Operations (`#OP` & `$SP` Replacement) *(Completed)*
- **Unified Brokerage Trip Module:**
  - [x] Create/edit trips once with automatic dual-sided tracking (`party_billing` = `$SP`, `operator_payable` = `#OP`) in [brokerage.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/brokerage.py) and [brokerage/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/brokerage/page.tsx).
  - [x] Multi-tranche Advance recording (`POST /api/v1/brokerage-trips/{id}/advances`) and independent `POD Status` / `POD Date` tracking (`PATCH /api/v1/brokerage-trips/{id}/pod`) *(Fuel Pump diesel auto-link integrates in Phase 5)*.
  - [x] Batch Settlement Workflow (`POST /api/v1/settlement-batches`) for both `PARTY_RECEIVABLE` (`$SP`) and `OPERATOR_PAYABLE` (`#OP`) in [settlements.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/settlements.py).
  - [x] Live Brokerage Margin & Outstanding Receivables/Payables dashboards in [dashboard/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/dashboard/page.tsx).

---

## Phase 4: Own-Fleet Trip Ledger, Driver Settlement & Vehicle P&L *(Completed)*
- **Own-Vehicle Trip Module (`MH04MR6328`, `MH04NJ4524`, etc.):**
  - [x] Trip register with `Fair`, `Comi+Ext`, `Advance`, `Balance`, multi-tranche `Dr Advance`, `Uria`, `Toll &Ext`, and `Trip Profit/loss` in [own_fleet.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/own_fleet.py) and [own-fleet/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/own-fleet/page.tsx).
  - [x] Round-Trip Cycle Manager: group trips, log `Start KM` / `End KM`, calculate `Total KM` & `KM*`, compute `Driver +/- = KM* - Diesel + Bhatta/Adj`, and log driver payout notes.
  - [x] Vehicle Expenses & EMI Module: dedicated tracking for monthly EMIs, Insurance, GPS, Repairs, Service, and Permit/Tax separated from `Driver +/-`.
- **Vehicle-Wise P&L (`P&L3628`, `P&L4524`):**
  - [x] FY selector (`2025-26`, `2026-27`, `TILL_TODAY`) combining `vehicle_fy_baselines` with live trip, expense, driver settlement, and EMI counts in [pnl/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/pnl/page.tsx).
- **Historical `Self Vehicle Balance` Module:**
  - Moves into Phase 5 alongside Fuel Pump & Diesel Ledger.

---

## Phase 5: Fuel Pump & Diesel Ledger (`Pump` Replacement) & Self Vehicle Balance *(Completed)*
- [x] Fuel Pump master (`Hamsafer Indian Oil Pump`) with configurable opening balance & QR code image upload/viewer in [fuel_pumps.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/fuel_pumps.py) and [pump/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/pump/page.tsx).
- [x] Chronological ledger of `CREDIT_PAYMENT` (`Cred Pay`) and `DIESEL_FILL` entries with automatic running balance calculation.
- [x] Cross-link workflow: attach a pump diesel fill directly as a `DIESEL_PUMP` advance tranche on a brokerage (`#OP`) trip.
- [x] Historical `Self Vehicle Balance` recovery module with open/settled filters & payment logging in [self_balances.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/self_balances.py) and [self-balance/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/self-balance/page.tsx).

---

## Phase 6: Data Migration (`OpenPyXL`), Excel Export & PDF Reports (`ReportLab`) *(Completed)*
- [x] **Migration Script & Admin Upload UI:** Parse `BUTS 2026-27.xlsx` via OpenPyXL, split `#OP`/`$SP` into `brokerage_trips`, import `MH04MR6328`, `MH04NJ4524`, `P&L` baselines, `Pump`, and `Self Vehicle Balance`, and emit a reconciliation report in [excel_service.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/services/excel_service.py), [import_buts_excel.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/scripts/import_buts_excel.py), and [reports/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/reports/page.tsx).
- [x] **Excel Exports (`OpenPyXL`):** Export clean formatted workbooks for Brokerage (`#OP`/`$SP`), Own-Vehicle Ledger, Pump Statement, Self Vehicle Balance, and Vehicle P&L in [excel_service.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/services/excel_service.py) and [reports.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/routers/reports.py).
- [x] **PDF Generation (`ReportLab`):** Trip Loading/Payment Slip, Transporter/Operator Outstanding Statement, Driver Round-Trip Settlement Slip, Vehicle P&L PDF, and Pump Ledger PDF in [pdf_service.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/app/services/pdf_service.py) with UI actions in [reports/page.tsx](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/frontend/src/app/reports/page.tsx) and module pages.

---

## Phase 7: Verification, Reconciliation & Production Cutover *(Verified — Ready for Owner Sign-Off)*
- [x] Automated backend unit & integration tests (`pytest`) verifying every calculation rule against `BUTS 2026-27.xlsx` true totals in [test_reconciliation.py](file:///Users/sanjaybeniwal/Downloads/beniwallogistices/transport-management-system/backend/tests/test_reconciliation.py).
- [x] Frontend build, ESLint, and live browser end-to-end verification across all authenticated routes (`/dashboard`, `/brokerage`, `/own-fleet`, `/pnl`, `/pump`, `/self-balance`, `/vehicles`, `/masters`, `/reports`).
- [ ] Side-by-side reconciliation sign-off with the business owner before switching daily operations off Excel.
