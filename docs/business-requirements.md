# Business Requirements Document — Transport Business Management System (TBMS)

## 1. Business Overview

The Transport Business Management System (TBMS) replaces the Excel workbook `BUTS 2026-27.xlsx` used by **BUTS** (`BUTS Bombay`). The business operates two tightly connected lines of transport operations:

1. **Transport Brokerage / Market Fleet Operations (`#OP` & `$SP`):**
   - Booking freight loads from **Transporters / Booking Parties** (e.g., `SKCM GGN`, `Jaiveer sharma GGN`, `Banty Euro`).
   - Assigning **Market / Attached Vehicles** operated by **Fleet Operators** (e.g., `KTS Bombay`, `Euro Foji`, `Vijaypal Bombay`) — or occasionally deploying own vehicles (`BUTS Bombay`).
   - Tracking dual financials per trip: **Party Receivable (`$SP`)** and **Operator Payable (`#OP`)**, including freight markup, mamul/commission deductions, multi-tranche advances, Hammali/TDS adjustments, POD status, and final settlement gaps.
2. **Self-Owned Fleet Management (`MH04MR6328`, `MH04NJ4524`, `P&L`, `Pump`, `Self Vehicle Balance`):**
   - Managing owned commercial trucks (`MH04MR6328`, `MH04NJ4524`, and historical `MH04JK0415`, `NL01AC9588`) plus support vehicles (`HR20AE2238`, `RJ49CB1143`).
   - Tracking trip freight, deductions (`Comi+Ext`), transporter advances/balances, driver cash/route advances (`Dr Advance`), `Uria` (DEF), `Toll &Ext`, odometer start/end KM per round-trip cycle, driver settlement (`Driver +/-`), monthly vehicle EMIs, vehicle overheads (Insurance, GPS recharge), and vehicle-wise P&L across financial years.
   - Managing credit & diesel purchases with **Fuel Pumps** (`Hamsafer Indian Oil Pump`), including linking pump diesel fills to market-vehicle trip advances (`#OP`).
   - Tracking vehicle compliance documents (Insurance, Fitness, PUCC, National Permit, Permit, Road Tax) and service intervals.

---

## 2. Target Users & Roles

| Role | Responsibilities | Permissions |
|---|---|---|
| **Admin / Business Owner** | Full oversight of brokerage margins, owned-fleet P&L, pump credit, approvals, user management, Excel/PDF exports | Full CRUD + Financial reports + Settings + User management |
| **Operations / Dispatch Manager** | Create trips, assign vehicles/operators/transporters, update odometer KM, log POD receipt/submission | Trip CRUD, POD updates, Vehicle & Party masters |
| **Accounts / Finance Executive** | Record advances, diesel-linked advances, Hammali/TDS, batch settlements, pump credit payments, EMIs, driver settlements | Payment/Ledger CRUD, Settlement workflows, Financial exports |
| **Viewer / Auditor (Optional)** | Read-only review of ledgers, outstanding balances, and P&L statements | Read-only + Report download |

*(Note: Authentication via JWT; role-based access enforcement on backend endpoints.)*

---

## 3. Functional Requirements

### FR-1: Authentication & User Management
- JWT-based login, token refresh/expiry, password hashing, and role-based access control.
- Audit metadata (`created_by`, `updated_by`, `created_at`, `updated_at`) on financial and trip records.

### FR-2: Master Data Management
- **Vehicles Master:** Registration number, ownership type (`OWNED_COMMERCIAL`, `OWNED_SUPPORT`, `MARKET`), chassis no., engine no., default EMI amount, linked operator (for market vehicles), compliance expiry dates (`insurance`, `fitness`, `pucc`, `national_permit`, `permit`, `tax`), service KM & date, active status.
- **Transporters (Clients / Booking Parties):** Name, city/branch, default mamul/commission terms (optional), contact info.
- **Operators (Truck Suppliers):** Name, city/branch, default mamul, linked vehicles, contact info.
- **Routes / Locations:** Standardized origin & destination names (normalizing variants like `Punne`/`Pune`, `Goregoan`/`Goregaonv`) with optional reference freight rates.
- **Fuel Pumps:** Pump name (e.g., `Hamsafer Indian Oil Pump`), opening credit balance, UPI/payment QR image attachment, active status.

### FR-3: Brokerage Trip Management (`#OP` & `$SP` Replacement)
- Single unified trip creation capturing shared trip metadata (`S.No` / Trip ID, Date, Vehicle No., From, To, Transporter, Operator) so `#OP` and `$SP` never drift out of sync (fixing Excel's row 82 `Manesar` vs `Bawal` mismatch).
- **Party Billing Side (`$SP`):** Freight (`Fair`), `Mamul`, multi-tranche `Advance` payments with dates, `Hammali/TDS`, `POD Status` (`Pending` / `Submitted`), `POD Date`, `Bal. Pay` & `Bal. Pay date`, `Gap`, `Remarks`, batch settlement reference notes.
- **Operator Payable Side (`#OP`):** Operator `Fair` (defaults to party freight or separate rate), `Mamul`, multi-tranche `Advance` payments (cash/bank OR linked to Fuel Pump diesel slip) with dates, `Hammali/TDS`, `POD Status` (`Pending` / `Submitted`), `POD Date`, `Bal. Pay` & `Bal. Pay date`, `Gap`, `Remarks`.
- **Margin Visibility:** Automatic per-trip and aggregate brokerage margin (`Party Fair - Operator Fair`, `Operator Mamul - Party Mamul`, and net brokerage margin).
- **Batch Settlement Workflow:** Ability to select multiple pending trips for a transporter (e.g., `SKCM GGN`) or operator (`KTS Bombay`), see exact total payable/receivable balance, record a lump-sum payment (`Bal. Pay` + `Bal. Pay date`), and track any `Gap` / `Difference`.

### FR-4: Own-Fleet Trip, Expense & Driver Settlement (`MH04MR6328` / `MH04NJ4524` Replacement)
- Vehicle-specific trip register supporting:
  - Trip details (`S.No`, Date, From, To, Transporter, Fair, Comi+Ext, Advance, Balance, Adv Pay date).
  - Route expenses (`Dr Advance` supporting multiple tranches, `Uria`, `Toll &Ext`).
  - Odometer & Round-Trip Cycle grouping: Link 1 or more consecutive trips into a Round-Trip Settlement Cycle (`Start KM`, `End KM`, `Total KM`, `KM*`, driver fuel/adjustment inputs, `Driver +/-`, settlement payment note & date).
  - Dedicated **Vehicle Overhead Expenses** & **EMI** tracking (separating Insurance, GPS Recharge, Repairs, Service, and Monthly EMIs out of the `Driver +/-` column while still including them in Vehicle Net P&L).
  - Historical `Self Vehicle Balance` module to track and recover pre-existing/legacy receivable balances (`Balance Rcd`, `Receipt Date`, `Diffrence`, `Remarks`) without hiding settled rows.

### FR-5: Fuel Pump & Diesel Management (`Pump` Replacement)
- Record lump-sum credit payments (`Cred Pay`) to a pump.
- Record diesel fills (`Date`, `Vehicle No.`, `Quantity (L)`, `Amount (₹)`), automatically updating the pump's running credit balance (fixing Excel's `#REF!` opening balance issue).
- **Optional Link to Market Trip Advance:** When diesel is issued to a market vehicle, allow linking that fuel entry as an `Advance` tranche on the corresponding `#OP` trip.
- Store and view pump payment QR codes.

### FR-6: Vehicle-Wise Profit & Loss (`P&L3628` / `P&L4524` Replacement)
- Dynamic Financial Year (`2025-26`, `2026-27`, etc.) and "Till Today" P&L aggregation per owned vehicle.
- Support opening / carried-forward FY summary totals (e.g., `MH04MR6328` FY `2025-26` baseline) combined with live FY trip, expense, driver settlement, overhead, and EMI totals.
- Track EMI installment count (`Total EMI Paid / Monthly EMI Amount` using the vehicle's actual EMI amount).

### FR-7: POD & Outstanding Tracking
- Filterable views for:
  - Trips with `POD Status = Pending` (Party side vs Operator side).
  - Outstanding Party Receivables (`$SP` Gap > 0 or Balance > 0).
  - Outstanding Operator Payables (`#OP` Balance / Gap > 0).
  - Outstanding Self-Vehicle Balances (`Self Vehicle Balance` + own-vehicle `Balance`).
  - Expiring Vehicle Compliance Documents (Insurance, Fitness, PUCC, N.P., Permit, Tax) with configurable warning thresholds (e.g., 30 days).

### FR-8: Excel Import/Export (`OpenPyXL`) & PDF Generation (`ReportLab`)
- **Excel Import:** One-time / periodic migration importer for `BUTS 2026-27.xlsx` (with validation report flagging `#REF!`, `12/30/1899` blank dates, and anomalies).
- **Excel Export:** Export filtered `#OP`, `$SP`, Own-Vehicle Ledger, `Pump` Ledger, and `P&L` reports as clean `.xlsx` workbooks using OpenPyXL.
- **PDF Generation (ReportLab):**
  - Trip / Loading Slip & Payment Advice
  - Transporter / Operator Outstanding Statement
  - Driver Round-Trip Settlement Slip
  - Vehicle-wise Monthly / FY P&L Report
  - Pump Diesel & Credit Statement

---

## 4. Non-Functional Requirements

- **Tech Stack Compliance:**
  - Backend: Python FastAPI
  - Frontend: Next.js (App Router), React, TypeScript, Tailwind CSS, shadcn/ui
  - Database: MongoDB
  - Authentication: JWT
  - Excel: OpenPyXL
  - PDF: ReportLab
- **Deployment Constraint:** **No Docker or Docker Compose** — local/native Python venv + Node.js + local/managed MongoDB setup with startup scripts in `scripts/`.
- **Precision & Auditability:** Financial amounts stored cleanly (numeric/Decimal128 or integer paise/rupees with exact rounding rules), multi-tranche payment logs preserved instead of overwritten string expressions (`=5000+17000+4700`).
- **Data Integrity:** Server-side recalculation of derived fields (`Balance`, `Gap`, `Total KM`, `Trip Profit/loss`, `P&L`), preventing formula deletion or range-truncation errors.

---

## 5. Clarifications Required Before Implementation

See Section 6 of the presentation / summary for the exact list of open business-rule questions (driver settlement formula components, `KM*` `18` rate, round-trip `T` notation, `#OP` settlement tracking, negative balance handling, and `Pump` opening balance).
