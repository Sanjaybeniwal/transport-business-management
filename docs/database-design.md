# Database Design — MongoDB Schema & Entity Relationships

## 1. Design Principles

- **Database:** MongoDB (async access via Motor / PyMongo in FastAPI).
- **Financial Precision:** Store monetary amounts as numeric `float` / `Decimal128` (or `number` rounded to 2 decimal places; all observed Excel values in `BUTS 2026-27.xlsx` are integers except occasional 2-decimal formatting in `P&L4524`).
- **Unified Trip Core, Dual Ledgers:** In Excel, `#OP` and `$SP` duplicate trip metadata via fragile cross-sheet formulas. In MongoDB, a single `brokerage_trips` document stores shared trip attributes alongside two embedded sub-documents (`party_billing` for `$SP` and `operator_payable` for `#OP`), guaranteeing zero synchronization drift.
- **Tranche Arrays Instead of Formula Strings:** Excel cells like `=5000+17000+4700` (`#OP!J22`) and `=5000+12450+10000` (`MH04MR6328!M5`) represent multiple payment tranches. MongoDB stores these as structured arrays (`advance_tranches`, `dr_advance_tranches`) with individual amounts, dates, payment modes, and optional `pump_tx_id` links, while maintaining cached sums (`advance_total`, `dr_advance_total`).
- **Explicit Separation of Driver Settlement vs Vehicle Overheads:** Excel mixed driver settlements and vehicle fixed costs (Insurance `49000`, GPS `8916`) inside `MH04MR6328` column `U` (`Driver +/-`). MongoDB separates them into `round_trip_cycles` (driver settlement) and `vehicle_expenses` (overheads & EMIs).

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ AUDIT_LOGS : "performs"
    PARTIES ||--o{ BROKERAGE_TRIPS : "transporter / operator"
    VEHICLES ||--o{ BROKERAGE_TRIPS : "assigned vehicle"
    VEHICLES ||--o{ OWN_VEHICLE_TRIPS : "executes"
    VEHICLES ||--o{ ROUND_TRIP_CYCLES : "odometer & driver settlement"
    VEHICLES ||--o{ VEHICLE_EXPENSES : "EMI & overheads"
    VEHICLES ||--o{ SELF_VEHICLE_BALANCES : "legacy receivables"
    VEHICLES ||--o{ FUEL_TRANSACTIONS : "diesel fills"
    PARTIES ||--o{ OWN_VEHICLE_TRIPS : "transporter"
    PARTIES ||--o{ SELF_VEHICLE_BALANCES : "transporter"
    ROUND_TRIP_CYCLES ||--o{ OWN_VEHICLE_TRIPS : "groups 1..N trips"
    FUEL_PUMPS ||--o{ FUEL_TRANSACTIONS : "ledger entries"
    FUEL_TRANSACTIONS ||--o{ BROKERAGE_TRIPS : "optional diesel advance link"
    SETTLEMENT_BATCHES ||--o{ BROKERAGE_TRIPS : "settles balance"
    VEHICLES ||--o{ VEHICLE_FY_BASELINES : "opening FY P&L (e.g. 2025-26)"
```

---

## 3. MongoDB Collections

### 3.1 `users`
Authentication & RBAC users.
- `_id`: ObjectId
- `username`: string (unique)
- `email`: string (unique, optional)
- `full_name`: string
- `password_hash`: string (bcrypt/argon2)
- `role`: enum (`"admin"`, `"operations"`, `"accounts"`, `"viewer"`)
- `is_active`: boolean
- `created_at`, `updated_at`: datetime

### 3.2 `vehicles`
Master registry replacing `Pump!H3:R7` plus all market vehicles seen in `#OP`.
- `_id`: ObjectId
- `vehicle_no`: string (unique, uppercase, trimmed, e.g. `"MH04MR6328"`, `"MH04NJ4524"`)
- `ownership_type`: enum (`"OWNED_COMMERCIAL"`, `"OWNED_SUPPORT"`, `"MARKET"`)
- `chassis_no`: string | null (e.g. `"U7751"`)
- `engine_no`: string | null (e.g. `"36957"`)
- `default_operator_id`: ObjectId | null (ref `parties`, e.g. `KTS Bombay`)
- `monthly_emi`: number | null (e.g. `48264` for `MH04MR6328`, `50549` for `MH04NJ4524`)
- `km_rate`: number | null (default `18` observed in `MH04MR6328` & `MH04NJ4524`)
- `compliance`: embedded object:
  - `insurance_expiry`: date | null
  - `fitness_expiry`: date | null
  - `pucc_expiry`: date | null
  - `national_permit_expiry`: date | null
  - `permit_expiry`: date | null
  - `tax_expiry`: date | null
- `service`: embedded object:
  - `last_service_km`: number | null (`81600`)
  - `last_service_date`: date | null (`2026-08-01`)
- `is_active`: boolean
- `created_at`, `updated_at`: datetime

### 3.3 `parties`
Unified master for **Transporters** (clients/booking parties), **Operators** (fleet suppliers), and **Drivers** (optional).
- `_id`: ObjectId
- `name`: string (unique per type or globally unique normalized name, e.g. `"SKCM GGN"`, `"KTS Bombay"`)
- `party_type`: enum (`"TRANSPORTER"`, `"OPERATOR"`, `"BOTH"`)
- `city`: string | null
- `phone`: string | null
- `default_mamul`: number | null
- `notes`: string | null
- `is_active`: boolean
- `created_at`, `updated_at`: datetime

### 3.4 `routes`
Standardized route master (cleaning Excel typos like `Punne` -> `Pune`, `Goregoan`/`Goregaonv` -> `Goregaon` while keeping search aliases).
- `_id`: ObjectId
- `origin`: string
- `destination`: string
- `origin_aliases`: string[]
- `destination_aliases`: string[]
- `reference_party_fair`: number | null
- `reference_operator_fair`: number | null
- `default_hammali`: number | null

### 3.5 `brokerage_trips` (Replaces `#OP` & `$SP`)
- `_id`: ObjectId
- `s_no`: integer (sequential trip number, e.g. `1..180`)
- `financial_year`: string (e.g. `"2026-27"`)
- `trip_date`: date (`#OP!B`)
- `vehicle_id`: ObjectId (ref `vehicles`)
- `vehicle_no`: string (denormalized for fast display/search)
- `from_location`: string (`#OP!D`)
- `to_location`: string (`#OP!E`)
- `transporter_id`: ObjectId (ref `parties`)
- `transporter_name`: string (`#OP!F`)
- `operator_id`: ObjectId (ref `parties`)
- `operator_name`: string (`#OP!G`)
- `party_billing` (embedded — `$SP` side):
  - `fair`: number (`$SP!H`)
  - `mamul`: number (`$SP!I`)
  - `advance_tranches`: array of `{ amount, pay_date, mode, reference, notes }`
  - `advance_total`: number (`$SP!J`)
  - `adv_pay_date`: date | null (`$SP!L`, latest/primary advance date)
  - `balance`: number (`fair - mamul - advance_total`, `$SP!K`)
  - `hammali_tds`: number (`$SP!M`)
  - `net_receivable`: number (`balance + hammali_tds`, `$SP!P`)
  - `pod_status`: enum (`"Pending"`, `"Submitted"`, `$SP!N`)
  - `pod_date`: date | null (`$SP!O`)
  - `bal_pay`: number (`$SP!Q`)
  - `bal_pay_date`: date | null (`$SP!S`)
  - `settlement_batch_id`: ObjectId | null (ref `settlement_batches`)
  - `gap`: number (`net_receivable - bal_pay`, `$SP!R`)
  - `remarks`: string | null (`$SP!T`)
  - `difference_note`: string | null (`$SP!U`, e.g. `"78667 Bal"`, `"79100 RcD"`)
- `operator_payable` (embedded — `#OP` side):
  - `fair`: number (`#OP!H`)
  - `mamul`: number (`#OP!I`)
  - `advance_tranches`: array of `{ amount, pay_date, mode, pump_tx_id, reference, notes }`
  - `advance_total`: number (`#OP!J`)
  - `adv_pay_date`: date | null (`#OP!L`)
  - `balance`: number (`fair - mamul - advance_total`, `#OP!K`)
  - `hammali_tds`: number (`#OP!M`)
  - `net_payable`: number (`balance + hammali_tds`, `#OP!P`)
  - `pod_status`: enum (`"Pending"`, `"Submitted"`, `#OP!N`)
  - `pod_date`: date | null (`#OP!O`)
  - `bal_pay`: number (`#OP!Q`)
  - `bal_pay_date`: date | null (`#OP!S`)
  - `settlement_batch_id`: ObjectId | null
  - `gap`: number (`net_payable - bal_pay`, `#OP!R`)
  - `remarks`: string | null (`#OP!T`)
  - `difference_note`: string | null (`#OP!U`)
- `margin`: embedded computed summary:
  - `freight_diff`: number (`party_billing.fair - operator_payable.fair`)
  - `mamul_diff`: number (`operator_payable.mamul - party_billing.mamul`)
  - `gross_margin`: number
- `created_by`, `updated_by`: ObjectId
- `created_at`, `updated_at`: datetime

### 3.6 `own_vehicle_trips` (Replaces trip rows of `MH04MR6328` & `MH04NJ4524`)
- `_id`: ObjectId
- `vehicle_id`: ObjectId (ref `vehicles`)
- `vehicle_no`: string (`"MH04MR6328"`, `"MH04NJ4524"`)
- `financial_year`: string (`"2026-27"`)
- `s_no`: integer (`53..67` for `MH04MR6328`, `1..2` for `MH04NJ4524`)
- `trip_date`: date (`B`)
- `from_location`: string (`C`)
- `to_location`: string (`D`)
- `transporter_id`: ObjectId (ref `parties`)
- `transporter_name`: string (`E`)
- `fair`: number (`F`)
- `comi_ext`: number (`G`)
- `advance`: number (`H`)
- `balance`: number (`fair - comi_ext - advance`, `I`)
- `adv_pay_date`: date | null (`J`)
- `dr_advance_tranches`: array of `{ amount, date, notes }`
- `dr_advance_total`: number (`M`)
- `uria`: number (`N`)
- `toll_ext`: number (`O`)
- `trip_profit_loss`: number (`fair - comi_ext - dr_advance_total - uria - toll_ext`, `S`)
- `round_trip_cycle_id`: ObjectId | null (ref `round_trip_cycles`)
- `created_by`, `updated_by`: ObjectId
- `created_at`, `updated_at`: datetime

### 3.7 `round_trip_cycles` (Replaces merged `T` blocks + `K, L, P, Q, U, V` in `MH04MR6328`/`MH04NJ4524`)
- `_id`: ObjectId
- `vehicle_id`: ObjectId (ref `vehicles`)
- `vehicle_no`: string
- `financial_year`: string
- `cycle_label`: string (`"15=95"`, `"16=95"`, `"1=50"`)
- `trip_ids`: ObjectId[] (ordered trips in this cycle)
- `start_km`: number (`K`)
- `end_km`: number (`L`)
- `total_km`: number (`end_km - start_km`, `P`)
- `km_rate`: number (`18`)
- `km_amount`: number (`total_km * km_rate`, `Q`)
- `diesel_deduction`: number (e.g. `53060`, `54600` — pending clarification of exact meaning)
- `adjustment_amount`: number (e.g. `6615`, `5145`)
- `driver_settlement_amount`: number (`U`)
- `settlement_note`: string | null (`V`, e.g. `"19000 pay at 28/10/26"`)
- `paid_amount`: number | null
- `paid_date`: date | null
- `created_at`, `updated_at`: datetime

### 3.8 `vehicle_expenses` (Replaces `R` EMI & overhead rows in `U` like Insurance/GPS)
- `_id`: ObjectId
- `vehicle_id`: ObjectId (ref `vehicles`)
- `vehicle_no`: string
- `financial_year`: string
- `expense_date`: date
- `category`: enum (`"EMI"`, `"INSURANCE"`, `"GPS"`, `"SERVICE"`, `"REPAIR"`, `"PERMIT_TAX"`, `"OTHER"`)
- `description`: string (e.g. `"Monthly EMI"`, `"Insorance"`, `"GPS Recharge 2year"`)
- `amount`: number
- `linked_trip_id`: ObjectId | null (optional, for Excel parity if tied to a trip row)
- `created_at`, `updated_at`: datetime

### 3.9 `vehicle_fy_baselines` (Replaces hardcoded `2025-26` Row 2 in `P&L3628`)
- `_id`: ObjectId
- `vehicle_id`: ObjectId (ref `vehicles`)
- `vehicle_no`: string
- `financial_year`: string (`"2025-26"`)
- `fair_total`: number (`1157500`)
- `comi_ext_total`: number (`24250`)
- `advance_total`: number (`1089250`)
- `balance_total`: number (`44000`)
- `dr_advance_total`: number (`744650`)
- `uria_total`: number (`17770`)
- `toll_ext_total`: number (`40950`)
- `emi_total`: number (`241320`)
- `emi_count`: integer (`5`, inferred from `P&L3628!P2 = M1/M9+5`)
- `driver_plus_minus_total`: number (`50749`)
- `net_profit_loss`: number (`37811`)

### 3.10 `fuel_pumps` & `fuel_transactions` (Replaces `Pump` sheet)
**`fuel_pumps`:**
- `_id`: ObjectId
- `name`: string (`"Hamsafer Indian Oil Pump"`)
- `opening_balance`: number (default `0`, configurable to resolve Excel `#REF!`)
- `qr_image_paths`: string[]
- `is_active`: boolean

**`fuel_transactions`:**
- `_id`: ObjectId
- `pump_id`: ObjectId (ref `fuel_pumps`)
- `tx_date`: date (`Pump!A`)
- `tx_type`: enum (`"CREDIT_PAYMENT"`, `"DIESEL_FILL"`)
- `description`: string (`"Cred Pay"` or Vehicle No. `Pump!B`)
- `vehicle_id`: ObjectId | null (ref `vehicles`)
- `vehicle_no`: string | null
- `quantity_liters`: number (`Pump!C`)
- `credit_amount`: number (`Pump!D`)
- `diesel_amount`: number (`Pump!E`)
- `running_balance`: number (computed chronologically: `prev_balance + credit_amount - diesel_amount`)
- `linked_brokerage_trip_id`: ObjectId | null (links diesel fill to `#OP` Advance tranche)
- `linked_own_trip_id`: ObjectId | null
- `created_at`: datetime

### 3.11 `self_vehicle_balances` (Replaces `Self Vehicle Balance` sheet)
- `_id`: ObjectId
- `s_no`: integer
- `trip_date`: date (`B`)
- `vehicle_no`: string (`C`, e.g. `NL01AC9588`, `MH04JK0415`, `MH04MR6328`)
- `from_location`: string (`D`)
- `to_location`: string (`E`)
- `transporter_name`: string (`F`)
- `fair`: number (`G`)
- `comi_ext`: number (`H`)
- `advance`: number (`I`)
- `balance`: number (`fair - comi_ext - advance`, `J`)
- `adv_pay_date`: date | null (`K`)
- `balance_rcd`: number (`L`)
- `receipt_date`: date | null (`M`)
- `difference`: number (`balance - balance_rcd`, `N`)
- `remarks`: string | null (`O`, e.g. `"Nil"`, `"Cammistion"`)
- `is_settled`: boolean (replaces Excel hidden-row behavior with filterable `is_settled` flag)

### 3.12 `settlement_batches`
Tracks lump-sum payments across multiple trips (e.g., `$SP` batch dates `6/29/2026`, `8/1/2026`, `10/1/2026` with notes `"78667 Bal"`, `"79100 RcD"`).
- `_id`: ObjectId
- `side`: enum (`"PARTY_RECEIVABLE"`, `"OPERATOR_PAYABLE"`, `"SELF_VEHICLE_RECEIVABLE"`)
- `party_id`: ObjectId
- `settlement_date`: date
- `total_expected`: number
- `total_paid_received`: number
- `gap`: number
- `trip_allocations`: array of `{ trip_id, allocated_amount }`
- `notes`: string | null

---

## 4. Recommended Indexes

- `vehicles`: unique index on `vehicle_no`; indexes on `ownership_type`, `compliance.*_expiry`
- `parties`: unique index on `name`
- `brokerage_trips`: unique compound index on `(financial_year, s_no)`; indexes on `trip_date`, `vehicle_no`, `transporter_id`, `operator_id`, `party_billing.pod_status`, `operator_payable.pod_status`
- `own_vehicle_trips`: compound index on `(vehicle_no, financial_year, s_no)`; index on `trip_date`, `round_trip_cycle_id`
- `fuel_transactions`: compound index on `(pump_id, tx_date, _id)`; index on `vehicle_no`, `linked_brokerage_trip_id`
- `vehicle_expenses`: compound index on `(vehicle_no, financial_year, expense_date)`
- `self_vehicle_balances`: index on `vehicle_no`, `transporter_name`, `is_settled`
