# Business Calculation Rules — `BUTS 2026-27.xlsx`

Every formula below is documented directly from `BUTS 2026-27.xlsx`, noting exact Excel cell logic, confirmed business rules, Excel bugs corrected in the system, and items requiring user confirmation.

---

## 1. Brokerage Operations — `#OP` (Operator Payable) & `$SP` (Party Billing)

### 1.1 Per-Trip Row Formulas (Rows 3–252)

| Field | `#OP` Excel Formula | `$SP` Excel Formula | Confirmed Business Rule |
|---|---|---|---|
| **Fair** (`H`) | Entered manually | `='#OP'!H{r}` or `='#OP'!H{r} + markup` | Party freight may include a markup (observed `+1000` or `+2000` on rows 21, 37, 63, 76, 87). |
| **Mamul** (`I`) | Entered manually (typically `1300` or `1400`) | Entered manually (typically `300` or `400`) | Commission/mamul deducted from freight on each respective side. |
| **Advance** (`J`) | Value or sum expression (e.g. `=5000+17000+4700`) | Value or sum expression | Total advance paid to operator (`#OP`) or received from transporter (`$SP`). On `#OP`, some advances equal diesel fills on `Pump`. |
| **Balance** (`K`) | `=H{r}-I{r}-J{r}` | `=H{r}-I{r}-J{r}` | `Balance = Fair - Mamul - Advance`. |
| **Net Balance (incl. Hammali/TDS)** (`P`) | `=K{r}+M{r}` | `=K{r}+M{r}` | `Net Balance = Balance + Hammali/TDS`. Note: `Hammali/TDS` (`M`) is **added** to balance (reimbursable charge), not subtracted. |
| **Gap / Remaining Due** (`R`) | `=P{r}-Q{r}` | `=P{r}-Q{r}` | `Gap = Net Balance - Bal. Pay`. `0` means settled; `> 0` means still due; `< 0` means overpaid/excess received. |

### 1.2 Brokerage Margin Calculations
- **Excel Formula (`#OP!F1`):** `='$SP'!H1-'#OP'!H1`
  - **Excel Bug:** `$SP!H1` only sums `H2:H159` (`4,691,000`) while `#OP!H1` sums `H2:H185` (`5,386,000`), producing a false `-695,000`.
  - **True Data Total (Rows 3–182):**
    - `$SP` Fair Total = `₹5,393,000` vs `#OP` Fair Total = `₹5,386,000` -> **Freight Markup Margin = `+₹7,000`**.
    - `#OP` Mamul Total = `₹238,000` vs `$SP` Mamul Total = `₹56,300` -> **Net Mamul Commission Retained = `+₹181,700`**.
  - **Clarification Needed:** Confirm whether **Gross Brokerage Margin** is defined as:
    `(Party Fair - Party Mamul) - (Operator Fair - Operator Mamul)` = `(5,393,000 - 56,300) - (5,386,000 - 238,000) = ₹188,700`, and how `Hammali/TDS` affects net margin.

### 1.3 Aggregate Totals (`Row 1` on `#OP` and `$SP`)
- **System Rule:** Sum across **all active filtered trips** (never hardcode row caps like `H2:H159`):
  - `Total Fair`, `Total Mamul`, `Total Advance`, `Total Balance`, `Total Hammali/TDS`, `Total Net Balance`, `Total Bal. Pay`, `Total Gap = Total Net Balance - Total Bal. Pay`.

---

## 2. Own-Vehicle Ledgers — `MH04MR6328` & `MH04NJ4524`

### 2.1 Per-Trip Row Formulas

| Field | Excel Formula | Confirmed Business Rule |
|---|---|---|
| **Balance** (`I`) | `=F{r}-G{r}-H{r}` | `Balance = Fair - Comi+Ext - Advance`. |
| **Trip Profit/loss** (`S`) | `=F{r}-G{r}-M{r}-N{r}-O{r}` | `Trip Profit/loss = Fair - Comi+Ext - Dr Advance - Uria - Toll &Ext`. *(Does NOT deduct `EMI` or `Driver +/-`.)* |

### 2.2 Round-Trip Odometer & `KM*` Formulas

| Field | Excel Formula | Confirmed Business Rule / Flag |
|---|---|---|
| **Total KM** (`P`) | `=L{r}-K{r}` | `Total KM = End KM - Start KM`. Note: Odometer is entered across multi-trip round-trip blocks; intermediate rows have `Start KM = End KM` yielding `0 KM`. |
| **KM\*** (`Q`) | `=P{r}*18` | `KM* = Total KM * 18`. **Needs Clarification:** Confirm meaning of `18` (₹18/km driver/fuel allowance?) and whether it is configurable per vehicle. |
| **Driver +/-** (`U`) | e.g. `=Q4-53060+6615` | **Needs Clarification:** Exact meaning of subtracted amount (`53060`, `54600`, `55100`, `73887`, `50450`) and added adjustment (`6615`, `5145`, `7897+1300`, `12134`, `9388`). Also, rows 5 & 7 store fixed vehicle overheads (`49000` Insurance, `8916` GPS Recharge) in column `U`. |

### 2.3 Vehicle Summary Formulas (`Row 1` & `P&L3628` / `P&L4524`)

| Metric | Excel Formula | Confirmed Business Rule / Bug Fix |
|---|---|---|
| **EMI Count** (`Q1`) | `MH04MR6328`: `=R1/48264` (`3`)<br>`MH04NJ4524`: `=R1/48264` *(BUG)*<br>`P&L4524`: `=M2/M4` (`1`) | `EMI Count = Total EMI Paid / Vehicle Monthly EMI` (using `50549` for `MH04NJ4524`, not `48264`). |
| **Net Vehicle P&L** (`T1`) | `=S1-R1-U1` | `Net P&L = Sum(Trip Profit/loss) - Sum(EMI) - Sum(Driver +/- & Overheads)`. |
| **P&L Summary Formula** (`P&L!N2`, `N3`) | `=F2-G2-J2-K2-L2-M2-O2` | `Net P&L = Fair - Comi+Ext - Dr Advance - Uria - Toll &Ext - EMI - Driver +/-` *(mathematically identical to `T1 = S1 - R1 - U1`)*. |
| **Till Today P&L** (`P&L3628!Row 1`) | `=F2+F3` ... `=N2+N3` | Cumulative P&L = Prior FY Baseline (`2025-26`) + Current FY (`2026-27`). *(Broken `#REF!` in Excel due to deleted rows 1–52 in `MH04MR6328`.)* |

---

## 3. Fuel Pump Ledger — `Pump` (`Hamsafer Indian Oil Pump`)

| Field | Excel Formula | Confirmed Business Rule / Bug Fix |
|---|---|---|
| **Running Balance** (`F3`) | `=#REF!+D3-E3` *(BROKEN)* | `Balance_0 = Opening_Balance + Credit_Payment - Diesel_Amount`. Requires user-supplied `Opening_Balance` (default `0` if none). |
| **Subsequent Running Balance** (`F{r}`) | `=F{r-1}+D{r}-E{r}` | `Balance_t = Balance_{t-1} + Cred_Pay_t - Diesel_t`. Positive balance = credit remaining with pump; negative = amount owed to pump. |
| **Summary Totals** (`Row 1`) | `C1 = SUBTOTAL(9,C3:C99)`<br>`D1 = SUBTOTAL(9,D3:D101)`<br>`E1 = SUBTOTAL(9,E3:E101)`<br>`F1 = D1-E1+#REF!` | `Closing Balance = Opening_Balance + Total_Credit_Paid - Total_Diesel_Purchased`. (Observed without opening balance: `140,000 - 129,446 = +₹10,554` credit.) |

---

## 4. Historical Self Vehicle Balances — `Self Vehicle Balance`

| Field | Excel Formula | Confirmed Business Rule / Bug Fix |
|---|---|---|
| **Balance** (`J`) | `=G{r}-H{r}-I{r}` | `Balance = Fair - Comi+Ext - Advance`. |
| **Difference (Outstanding)** (`N`) | `=J{r}-L{r}` | `Difference = Balance - Balance Rcd`. |
| **Summary Totals** (`J1`, `L1`, `N1`) | `=SUBTOTAL(9,J4:J50)` *(BUG)* | System sums **all** rows (starting from row 3, not row 4) and distinguishes **All Records** (`Balance=113,500`, `Rcd=44,500`, `Outstanding=69,000`) from **Open/Unsettled Only** (`67,500` excluding row 19 `Cammistion` / settled rows). |

---

## 5. Confirmed Rules (User Sign-off)

All open calculation rules have been confirmed by the business owner (`BUTS 2026-27.xlsx` serves as reference data):

- **Brokerage (`#OP` & `$SP`):**
  - Full settlement tracking (`Bal. Pay`, `Hammali/TDS`, `Bal. Pay date`, `Gap`, `Remarks`) supported on **both** `#OP` and `$SP`.
  - Per-trip `Balance = Fair - Mamul - Advance`, `Net Balance = Balance + Hammali/TDS`, `Gap = Net Balance - Bal. Pay`.
  - **Net Brokerage Margin** = `(Party Fair - Party Mamul) - (Operator Fair - Operator Mamul)`.
- **Own-Vehicle Driver Settlement & KM\*:**
  - `KM* = Total KM * km_rate` (`₹18/km` default, configurable per vehicle/cycle).
  - `Driver +/- = KM* - Diesel/Pump Cost + Driver Bhatta/Adjustments`.
  - Round-trip `Trip` identifier (e.g., `15=95`, `1=50`) kept as an editable cycle label on grouped trips.
- **Vehicle Overheads & Net P&L:**
  - Vehicle Overheads (`Insurance`, `GPS Recharge`, `Service`, `Repair`, `Permit/Tax`) are stored separately from `Driver +/-`, and **both** `EMI` and `Vehicle Overheads` + `Driver +/-` are deducted in Vehicle Net P&L:
    `Net Vehicle P&L = Sum(Trip Profit/loss) - Sum(EMI) - Sum(Driver +/-) - Sum(Vehicle Overheads)`.
- **Pump & Historical Balances:**
  - `Pump Running Balance = Opening Balance + Credit Pay - Diesel Amount` (configurable opening balance).
  - `Self Vehicle Balance`: `Balance = Fair - Comi+Ext - Advance`, `Diffrence = Balance - Balance Rcd`.
