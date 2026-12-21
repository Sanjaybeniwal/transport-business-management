# Excel Workbook Analysis — `BUTS 2026-27.xlsx`

## 1. Workbook Overview

- **Source File:** `BUTS 2026-27.xlsx`
- **Total Worksheets:** 8
  1. `#OP` — Operator / Market Vehicle Trip Payable Ledger (180 active trips, rows 3–182; pre-formatted formulas through row 252)
  2. `MH04MR6328` — Self-Owned Vehicle #1 Trip, Expense, Odometer & Driver Settlement Sheet (15 active rows, S.No 53–67, rows 4–18; pre-formatted through row 51)
  3. `Pump` — Fuel Pump Credit/Diesel Ledger (`Hamsafer Indian Oil Pump`) + Owned Fleet Compliance & Service Registry + Payment QR Images
  4. `MH04NJ4524` — Self-Owned Vehicle #2 Trip, Expense, Odometer & Driver Settlement Sheet (2 active rows, S.No 1–2, rows 4–5; pre-formatted through row 23)
  5. `$SP` — Client / Transporter Billing & Receivable Ledger (mirrors `#OP` rows 3–182; pre-formatted through row 252)
  6. `P&L3628` — Profit & Loss Summary for `MH04MR6328` (FY 2025-26 hardcoded + FY 2026-27 linked to `MH04MR6328`)
  7. `P&L4524` — Profit & Loss Summary for `MH04NJ4524` (FY 2026-27 linked to `MH04NJ4524`)
  8. `Self Vehicle Balance` — Legacy/Historical Receivable Balances for Self Vehicles (`NL01AC9588`, `MH04JK0415`, `MH04MR6328`; 27 rows, rows 3–29)
- **External Link Found:** `xl/externalLinks/externalLink1.xml.rels` references an external Windows path:
  - `file:///C:/Users/computer%20care/Downloads/BUTS%202026-27%20Copy.xlsx`
  - Referenced sheet names in external workbook: `#OP`, `MH04MR6328`, `Pump`, `$SP`, `MH04JK0415`, `NL01AC9588`, `KTS`, `Balance`.

---

## 2. Worksheet-by-Worksheet Detailed Analysis

### 2.1 Sheet `#OP` (Operator / Truck Supplier Payable Ledger)
Tracks trips executed by market/attached (or occasional own) vehicles from the **operator payable** perspective.

- **Structure & Freeze/Filter:** Frozen rows `1–2`; AutoFilter on `A2:U167` (note: active data extends to row 182, beyond filter range).
- **Columns (`A`–`U`, Row 2 Headers):**
  - `A`: `S.No` (1 to 180 active; 181–250 pre-numbered blank rows)
  - `B`: `Date` (`M/D/YYYY`, Apr 4, 2026 – Dec 17, 2026)
  - `C`: `Vehicle No.` (29 unique vehicle registrations, e.g., `MH04MR3027`, `MH04LE6544`, `HR57A0956`)
  - `D`: `From ` (origin hub/plant, e.g., `Sohna`, `Lumax`, `Faridabad`, `Manesar`, `Bawal`, `Noida`)
  - `E`: `To` (destination, e.g., `Kandiwali`, `Bhiwandi`, `Punne`, `Nasik`, `Goregoan`, `Ambernath`)
  - `F`: `Transporter` (client/booking party: `SKCM GGN` [174], `Jaiveer sharma GGN` [2], `Banty Euro` [2], `Rajkumar Choudhary haryana tempo` [1], `Parveen Bhiwandi` [1])
  - `G`: `Opreter` (fleet operator/supplier: `KTS Bombay` [169], `Euro Foji` [7], `BUTS Bombay` [3], `Vijaypal Bombay` [1])
  - `H`: `Fair` (operator freight rate in ₹; total across rows 3–182 = ₹5,386,000)
  - `I`: `Mamul` (commission/mamul deducted from operator, typically ₹1,300 or ₹1,400; ₹0 on row 129; total = ₹238,000)
  - `J`: `Advance` (advance paid to operator, sometimes entered as multi-tranche addition e.g. `=5000+17000+4700`, `=10000+10000-8000+10000+3000`; total = ₹3,723,848)
  - `K`: `Balance` (`=H{r}-I{r}-J{r}`; total = ₹1,424,152)
  - `L`: `Adv Pay date` (`M/D/YYYY`)
  - `M`: `Hammali/TDS` (completely blank on `#OP` for all rows)
  - `N`: `POD Status` (Data Validation dropdown `"Submitted,Pending"`: 68 `Submitted`, 112 `Pending`)
  - `O`: `POD Date` (blank on all rows)
  - `P`: `Balance` (`=K{r}+M{r}`)
  - `Q`: `Bal. Pay` (completely blank on `#OP` for all rows)
  - `R`: `Gap` (`=P{r}-Q{r}`)
  - `S`: `Bal. Pay date` (broken external formula `='[1]#OP'!S{r}` caching `12/30/1899`)
  - `T`: `Remarks` (`Nil` on 35 rows, blank on 145 rows)
  - `U`: `Difference` (blank on all rows)
- **Summary Row 1:**
  - `F1`: `='$SP'!H1-'#OP'!H1` (cached `-695000` — **broken** due to truncated range in `$SP!H1`, see Section 5)
  - `H1`: `=SUBTOTAL(9,H2:H185)` = `5,386,000`
  - `I1`: `=SUBTOTAL(9,I2:I185)` = `238,000`
  - `J1`: `=SUBTOTAL(9,J2:J185)` = `3,723,848`
  - `K1`: `=SUBTOTAL(9,K2:K185)` = `1,424,152`
- **Formatting / Color Coding:**
  - Row 2 headers: Blue fill (`#00B0F0`); Row 1 totals: Peach (`#F8CBAD`).
  - Green fill (`#A9D18E`) marks fully settled/zero-balance rows (e.g., `K=0` and `Remarks="Nil"`). White fill marks rows with remaining balance.

---

### 2.2 Sheet `$SP` (Client / Transporter Billing & Receivable Ledger)
Mirrors trips from `#OP` (`A3:G252` and `H3:H252` link to `'#OP'!A3:H252`) to track **receivables from the client/transporter**.

- **Structure & Freeze/Filter:** Frozen rows `1–2`; AutoFilter on `A2:U252`.
- **Columns (`A`–`U`):** Same 21 column headers as `#OP`.
- **Key Differences vs `#OP`:**
  - **Freight Markup (`H`):** Most rows link directly via `='#OP'!H{r}`, but 5 rows apply a markup:
    - Row 21: `='#OP'!H21+2000` (₹38,000 vs ₹36,000)
    - Row 37: `='#OP'!H37+2000` (₹30,000 vs ₹28,000)
    - Row 63: `='#OP'!H63+1000` (₹30,000 vs ₹29,000)
    - Row 76: `='#OP'!H76+1000` (₹30,000 vs ₹29,000)
    - Row 87: `='#OP'!H87+1000` (₹35,000 vs ₹34,000)
  - **Row 82 Hardcoded Override:** `D82` (`Bawal` on `$SP` vs `Manesar` on `#OP`), `E82:H82` hardcoded instead of formulas linking to `#OP`.
  - **Mamul (`I`):** Client-side deduction is lower than operator-side mamul: typically `₹300` or `₹400` (₹200 on row 87, ₹0 on Pune/specific rows); true sum = `₹56,300` (vs `₹238,000` on `#OP`).
  - **Advance (`J`):** Advance received from transporter (`4/6/2026`–`12/16/2026`); true sum = `₹4,860,900`.
  - **Hammali/TDS (`M`):** Actively used on `$SP`! Reimbursable/extra charges (`₹900`, `₹1,500`, `₹1,767`, `₹884`, `₹1,970`, etc.) added to Balance: `P{r} = K{r} + M{r}`. True sum = `₹168,190`.
  - **POD Status (`N`):** Data Validation `"Submitted,Pending"` — 117 `Submitted`, 63 `Pending` (differs from `#OP`'s 68 `Submitted` / 112 `Pending` because POD status is tracked independently per party/sheet).
  - **Bal. Pay (`Q`), Gap (`R`), Bal. Pay date (`S`):** Actively tracked on `$SP`! Rows 3–137 are mostly settled (`Bal. Pay` recorded in batch dates `6/29/2026`, `8/1/2026`, `8/25/2026`, `10/1/2026`, `10/27/2026`, `11/27/2026`).
  - **Remarks (`T`) & Difference (`U`):** `T` = `Nil` (131 rows); `U73` = `"78667 Bal"`, `U74` = `"79100 RcD"` (batch payment reconciliation notes).
- **Summary Row 1 (TRUNCATED RANGE BUG):**
  - `H1`: `=SUBTOTAL(9,H2:H159)` = `4,691,000` (true sum `H3:H182` = `5,393,000`)
  - `I1`: `=SUBTOTAL(9,I2:I159)` = `48,800` (true sum = `56,300`)
  - `J1`: `=SUBTOTAL(9,J2:J159)` = `4,249,400` (true sum = `4,860,900`)
  - `K1`: `=SUBTOTAL(9,K2:K159)` = `392,800` (true sum = `475,800`)
  - `P1`: `=SUBTOTAL(9,P2:P159)` = `541,053` (true sum = `643,990`)
  - `Q1`: `=SUBTOTAL(9,Q2:Q159)` = `451,700` (true sum = `451,700`)
  - `R1`, `S1`: `=P1-Q1` = `89,353` (true gap `P - Q` across rows 3–182 = `192,290`)

---

### 2.3 Sheet `MH04MR6328` (Self-Owned Vehicle #1 Ledger)
Tracks individual trips, revenue, driver advances, urea/DEF, tolls, odometer KM, EMI, vehicle expenses, and driver settlement for owned truck `MH04MR6328`.

- **Structure & Merges:**
  - Frozen rows `1–3`; AutoFilter `A3:W51`.
  - Merged banner `A2:Q2` = `"MH04MR6328"`, `T2` = `"Trip"`.
  - Merged cells in `T` (Round-trip / Settlement Cycle IDs): `T4:T5` (`"15=95"`), `T6:T8` (`"16=95"`), `T9:T10` (`"17=100"`), `T11:T13` (`"18=115"`), `T14:T16` (`"19=102"`).
- **Columns (`A`–`V`):**
  - `A`: `S.No` (starts at `53` on row 4 through `67` on row 18; rows 19–51 pre-numbered `68–100`) — *Note: rows for S.No 1–52 were previously deleted, breaking `P&L3628`!*
  - `B`: `Date` (`10/13/2026` – `12/17/2026`)
  - `C`: `From`, `D`: `To`, `E`: `Transporter`
  - `F`: `Fair` (e.g. `=35000+3000`, `=65000+2000`, `=37000+11000`; total = `₹580,500`)
  - `G`: `Comi+Ext` (commission + extra deductions, e.g. `=1665+353`; total = `₹13,568`)
  - `H`: `Advance` (advance received from transporter; total across rows 4–18 = `₹489,650`, but `H1` is **broken `#REF!`**)
  - `I`: `Balance` (`=F{r}-G{r}-H{r}`; total = `₹77,282`)
  - `J`: `Adv Pay date`
  - `K`: `Start KM`, `L`: `End KM` (odometer tracked per round-trip block, e.g. `97865 -> 101567`, `101567 -> 105100`, `105100 -> 109160`, `109161 -> 113382`, `113382 -> 116790`)
  - `M`: `Dr Advance` (driver cash/diesel/route advances given in multiple tranches, e.g. `=5000+12450+10000`; total = `₹248,637`)
  - `N`: `Uria` (DEF/AdBlue fluid cost: `1570`, `1000`, `0`; total = `₹8,280`)
  - `O`: `Toll &Ext` (FASTag toll & route expenses; note row 15 has `50000` [potential typo for `5000`?]; total = `₹98,000`)
  - `P`: `Total KM` (`=L{r}-K{r}`)
  - `Q`: `KM*` (`=P{r}*18` — ₹18/km rate/allowance)
  - `R`: `EMI` (`48264` entered on rows 4, 9, 16 = 3 monthly EMIs; total = `₹144,792`)
  - `S`: `Trip Profit/loss` (`=F{r}-G{r}-M{r}-N{r}-O{r}`; total = `₹212,015`)
  - `T`: Round-trip / settlement identifier (`15=95`, `16=95`, `17=100`, `18=115`, `19=102`)
  - `U`: `Driver +/-` (mixed usage! Holds driver settlement formulas `=Q{r}-<fuel_or_adv>+<opening_or_adj>` on rows 4, 6, 8, 11, 13 AND vehicle fixed expenses `49000` [Insorance] on row 5 and `8916` [GPS Recharge 2year] on row 7; total = `₹153,930`)
  - `V`: Unlabeled notes column (`"19000 pay at 28/10/26"`, `"Insorance"`, `"14000 pay at 04/11/26"`, `"GPS Recharge 2year"`, `"20000 pay at 12/11/26"`, `"20925 pay at 23/11/26"`).
- **Row 1 Summary:**
  - `Q1`: `=R1/48264` = `3` (EMI count)
  - `T1`: `=S1-R1-U1` = `212,015 - 144,792 - 153,930 = -86,707` (Net Profit/Loss for visible period)
- **Conditional Formatting:** 3-color scale on `S4:S50` (Trip Profit/loss) and `S3:U3`.

---

### 2.4 Sheet `MH04NJ4524` (Self-Owned Vehicle #2 Ledger)
Identical column schema (`A`–`U`) to `MH04MR6328`, tracking newly added owned truck `MH04NJ4524` starting Dec 15, 2026.

- **Active Data:** 2 trips (`S.No 1–2`, rows 4–5), pre-formatted through row 23 (`S.No 20`).
- **Notable Copy-Paste Bugs:**
  - `A2` merged banner still reads `"MH04MR6328"` instead of `"MH04NJ4524"`.
  - `Q1` formula is `=R1/48264` (`= 50549/48264 = 1.04734...`), copied from `MH04MR6328` instead of dividing by `MH04NJ4524`'s EMI (`50549`).
  - `H1` uses `=SUBTOTAL(9,H4:H10)` while `F1:I1`, `M1:O1`, `R1:U1` use `4:100`.
- **Row 1 Summary:**
  - `F1`: `54,500`, `G1`: `0`, `H1`: `40,000`, `I1`: `14,500`, `M1`: `26,690`, `N1`: `0`, `O1`: `6,500`, `R1`: `50,549`, `S1`: `21,310`, `U1`: `0`, `T1`: `-29,239` (`=S1-R1-U1`).

---

### 2.5 Sheet `Pump` (Fuel Pump Ledger & Owned Fleet Registry)
Contains **two distinct tables** side by side plus **embedded payment QR images**.

1. **Left Table (`A1:F17`) — `Hamsafer Indian Oil Pump` Credit & Diesel Ledger:**
   - `A`: `Date`, `B`: `Description` (`"Cred Pay"` for lump-sum advance payments to the pump, or Vehicle Registration No. for diesel fills), `C`: `Qyt` (liters), `D`: `Amount` (credit payment deposited in ₹), `E`: `Diesal` (diesel purchase value in ₹), `F`: `Balance` (running credit balance).
   - **Row 1 Totals:** `C1 = 1,376 L`, `D1 = ₹140,000`, `E1 = ₹129,446`, `F1 = D1-E1+#REF!` (broken!).
   - **Broken Running Balance:** `F3 = #REF!+D3-E3` cascades `#REF!` to `F4:F17` and `F1`.
   - **Cross-Workflow Link to `#OP`:** 5 of the 6 diesel fills on `Pump` match exact `#OP` trip `Advance` amounts for third-party vehicles (`MH04LY6544` ₹19,046; `MH04LQ4893` ₹27,000; `MH04LE6545` ₹26,824; `MH04MH7157` ₹21,000; `MH04MH8197` ₹17,831). One entry (`12/9/2026 MH04MH8197 187L ₹17,745`) has no matching `#OP` row on that date.
2. **Right Table (`H3:R7`) — Fleet Master & Document Compliance Registry:**
   - Columns: `Vehicle No.`, `Chassis No.`, `Engine no.`, `Insurance`, `Fitness`, `PUCC`, `N.P.`, `Permit`, `Tax`, `Service KM`, `Service Date`.
   - Records 4 vehicles: `MH04MR6328`, `MH04NJ4524`, `HR20AE2238`, `RJ49CB1143`.
   - Date formatting/typo noted: `MH04MR6328` `Permit` = `11/13/1930` (likely meant `11/13/2030`).
   - Color coding: Green (`#92D050`) = valid/active; Yellow (`#FFFF00`) on `K6` (`HR20AE2238` Insurance `1/24/2027`) = expiring soon.
3. **Embedded Images (`I20:L31`):** 2 UPI / payment QR code images (`image1.png`, `image2.png`) used for pump payments.

---

### 2.6 Sheet `P&L3628` (Vehicle Profit & Loss — `MH04MR6328`)
Consolidates FY 2025-26 and FY 2026-27 financial performance for `MH04MR6328`.

- **Header Block (Rows 1–4):**
  - Row 1 (`Till today`): `=F2+F3` ... `=N2+N3` (all `#REF!` because Row 3 has `#REF!`). `P1` = `"Total EMI Pay"`.
  - Row 2 (`2025-26`, hardcoded): `Fair=1,157,500`, `Comi+Ext=24,250`, `Advance=1,089,250`, `Balance=44,000`, `Dr Advance=744,650`, `Uria=17,770`, `Toll &Ext=40,950`, `EMI=241,320`, `Trip Profit/loss=37,811` (`=F2-G2-J2-K2-L2-M2-O2`), `Driver +/-=50,749`, `P2 = M1/M9+5` (`#REF!`).
  - Row 3 (`2026-27`): `SUBTOTAL(9, ...)` over `4:99` (`F3`), `4:86` (`G3:M3`), `4:150` (`O3`), `N3 = F3-G3-J3-K3-L3-M3-O3`. All `#REF!` due to deleted rows in `MH04MR6328`.
  - Row 4: Column headers linked to `MH04MR6328!A3..U3`.
- **Detail Rows (Rows 5–104):**
  - Rows 5–56 (`S.No 1–52`): All `#REF!` (except stray hardcoded `G35 = 1600`, `O53 = 0`).
  - Rows 57–71 (`S.No 53–67`): Linked to `MH04MR6328!B4..U18`.
  - Rows 72–104 (`S.No 68–100`): Linked to blank rows `MH04MR6328!B19..U51` (displaying `12/30/1899` and `0` because blank cells are formatted as `M/D/YYYY`).

---

### 2.7 Sheet `P&L4524` (Vehicle Profit & Loss — `MH04NJ4524`)
Consolidates FY 2026-27 performance for `MH04NJ4524`.

- **Row 1 (`Till today`):** Mirrors Row 2 (`=F2`..`=N2`). `P1 = "EMI Pay"`, `Q1 = M2/M4 = 1`.
- **Row 2 (`2026-27`):** `SUBTOTAL(9, ...)` over `F3:F98`, `G3:G85`..`M3:M85`, `O3:O149`; `N2 = F2-G2-J2-K2-L2-M2-O2 = -29,239`.
- **Row 3:** Headers linked to `MH04MR6328!A3..U3` (cross-sheet dependency on the first vehicle's header row).
- **Rows 4–22:** Linked to `MH04NJ4524!B4..U22` (2 active trips, 17 blank rows showing `12/30/1899` and `0.00`).

---

### 2.8 Sheet `Self Vehicle Balance`
Tracks historical/legacy receivable balances from transporters for owned vehicles (`NL01AC9588`, `MH04JK0415`, `MH04MR6328`) from Jun 2025 to Apr 2026.

- **Columns (`A`–`O`, Row 2 Headers):**
  - `A`: `S.No` (1–25, then restarts at 6, 7 on rows 28–29)
  - `B`: `Date`, `C`: `Vehicle No.`, `D`: `From`, `E`: `To`, `F`: `Transporter`
  - `G`: `Fair`, `H`: `Comi+Ext`, `I`: `Advance`, `J`: `Balance (=G-H-I)`, `K`: `Adv Pay date`
  - `L`: `Balance Rcd`, `M`: `Date` (receipt date), `N`: `Diffrence (=J-L)`, `O`: `Remarks` (`Nil` on 6 rows, `Cammistion` on row 19)
- **Hidden Rows & Summary Bug:**
  - Rows `9, 14, 15, 16, 17, 19, 21` (green-filled settled rows) are **hidden** in Excel.
  - Because `Row 1` uses `SUBTOTAL(9, J4:J50)` (`65,500`), `SUBTOTAL(9, L4:L50)` (`0`), `SUBTOTAL(9, N4:N50)` (`65,500`):
    1. It **excludes Row 3** (`J4:J50` skips `J3 = 2000` for `NL01AC9588`!).
    2. It **ignores hidden rows** (`L1` shows `0` instead of actual `₹44,500` received).
    3. True totals across rows 3–29: `Fair = ₹1,035,000`, `Comi+Ext = ₹21,000`, `Advance = ₹900,500`, `Balance = ₹113,500`, `Balance Rcd = ₹44,500`, `Diffrence = ₹69,000` (`₹67,500` excluding row 19's `₹1,500` `Cammistion`).

---

## 3. Identified Business Entities

1. **Company / Tenant (`BUTS`):** Fleet owner & transport broker (`BUTS Bombay`).
2. **Vehicles:**
   - **Owned Fleet (`MH04MR6328`, `MH04NJ4524`, plus legacy `MH04JK0415`, `NL01AC9588`, and support/other vehicles `HR20AE2238`, `RJ49CB1143`)** with Chassis/Engine numbers and compliance certificates (Insurance, Fitness, PUCC, N.P., Permit, Tax, Service KM/Date).
   - **Market / Attached Vehicles** (29 distinct registrations observed in `#OP`).
3. **Transporters / Booking Parties (Customers):** e.g., `SKCM GGN`, `Jaiveer sharma GGN`, `Banty Euro`, `Rajkumar Choudhary haryana tempo`, `Parveen Bhiwandi`, plus legacy transporters in `Self Vehicle Balance` (`FR8`, `Baba Jasnath Bombay`, `Vijaypal Bombay`, `Vikash Haridwar`, etc.).
4. **Fleet Operators / Truck Suppliers:** e.g., `KTS Bombay`, `Euro Foji`, `BUTS Bombay`, `Vijaypal Bombay`.
5. **Routes (Origin / Destination hubs):** `Sohna`, `Lumax`, `Manesar`, `Faridabad`, `Bawal`, `Noida`, `Bhagwanpur`, `Selaquie`, `Taudo`, `Dhuri`, `Ludhiyana`, `Jalandhar`, `Vapi`, etc. -> `Kandiwali`, `Bhiwandi`, `Punne`, `Nasik`, `Goregoan`, `Ambernath`, `Jammu`, `Ahmdabad`, etc.
6. **Market / Brokerage Trips (`#OP` & `$SP`):** Dual-sided trip record (Customer Billing `$SP` + Operator Payable `#OP`).
7. **Own-Vehicle Trips & Round-Trip Settlement Cycles (`MH04MR6328`, `MH04NJ4524`):** Individual freight legs grouped into numbered round-trip cycles (`15=95`, `16=95`, etc.) for odometer & driver settlement.
8. **Fuel Pump & Diesel Transactions (`Pump`):** `Hamsafer Indian Oil Pump` credit deposits (`Cred Pay`) and vehicle diesel fills (liters + ₹ amount), which can also fund operator advances on `#OP`.
9. **Vehicle Fixed / Overhead Expenses & EMIs:** Monthly EMIs (`48,264` for `MH04MR6328`, `50,549` for `MH04NJ4524`), Insurance (`49,000`), GPS Recharge (`8,916`), Driver payments (`V` notes).
10. **POD (Proof of Delivery) & Settlement Batches:** Independent POD tracking (`Submitted`/`Pending`) and multi-trip lump-sum balance payments.

---

## 4. Cross-Worksheet Relationships

| Source Sheet | Target Sheet | Mechanism in Excel | Business Relationship |
|---|---|---|---|
| `#OP` (`A3:H252`) | `$SP` (`A3:H252`) | Direct formula `='#OP'!{col}{r}` (with `+1000`/`+2000` markup on 5 rows) | Single trip has both a Customer/Transporter receivable (`$SP`) and an Operator payable (`#OP`). |
| `$SP` (`H1`) & `#OP` (`H1`) | `#OP` (`F1`) | `='$SP'!H1-'#OP'!H1` | Tracks gross freight rate markup difference across all brokerage trips. |
| `Pump` (`B4:B11`, `E4:E11`) | `#OP` (`C`, `J`, `L`) | Manual matching (no Excel formula) | Diesel issued at Hamsafer Pump to market trucks is recorded as `Advance` paid to the operator on `#OP`. |
| `MH04MR6328` (`B4:U51`) | `P&L3628` (`B57:O104`) | Direct formula `=MH04MR6328!{col}{r}` | Rolls up trip revenue, expenses, EMI, and driver settlement into FY & cumulative P&L. |
| `MH04NJ4524` (`B4:U22`) | `P&L4524` (`B4:O22`) | Direct formula `=MH04NJ4524!{col}{r}` | Rolls up trip revenue, expenses, EMI, and driver settlement into FY & cumulative P&L. |
| `MH04MR6328` (`A3:U3`) | `P&L3628` & `P&L4524` | Formula header references | Header labels shared across P&L sheets. |

---

## 5. Flagged Broken Formulas, External References & Uncertain Calculations

### 5.1 Broken Formulas (`#REF!`)
1. **`#OP!S3:S252`**: `='[1]#OP'!S3` — points to external deleted/unlinked workbook `C:\Users\computer care\Downloads\BUTS 2026-27 Copy.xlsx`.
2. **`MH04MR6328!H1`**: `=SUBTOTAL(9,#REF!)` — broken Advance total (`#REF!`). True sum of `H4:H18` is `₹489,650`.
3. **`Pump!F1` and `Pump!F3:F17`**: `F3 = #REF!+D3-E3` and `F1 = D1-E1+#REF!` — opening balance reference was deleted, breaking the entire running pump balance column.
4. **`P&L3628` Rows 5–56, Row 3, Row 1, and `P2`**: `S.No 1–52` were deleted from `MH04MR6328`, causing `#REF!` across 52 rows and cascading into `F3:O3`, `F1:N1`, and `P2` (`=M1/M9+5`).

### 5.2 Truncated / Incorrect Formula Ranges
1. **`$SP!H1:P1`**: `SUBTOTAL(9, H2:H159)` stops at row 159 even though active trips go to row 182 (missing 23 trips / ₹702,000 of Fair!). This also corrupts `#OP!F1` (`='$SP'!H1-'#OP'!H1 = -695,000` instead of true `+7,000` Fair markup difference!).
2. **`Self Vehicle Balance!J1, L1, N1`**: `SUBTOTAL(9, J4:J50)` starts at row 4, skipping row 3 (`₹2,000` balance for `NL01AC9588`), and hides settled rows (`L1` reports `₹0` instead of `₹44,500`).
3. **`MH04NJ4524!Q1`**: Uses `=R1/48264` (EMI amount of `MH04MR6328`) instead of `MH04NJ4524`'s EMI (`50,549`), giving `1.0473` instead of `1`.
4. **`MH04MR6328` & `MH04NJ4524` `S4:S51` vs `P&L` `N2/N3`**: Per-trip `Trip Profit/loss` (`S`) does NOT deduct `EMI` or `Driver +/-`, whereas `T1` (`=S1-R1-U1`) and `P&L` `N2/N3` DO deduct `EMI` and `Driver +/-`.

### 5.3 Data & Spelling / Entry Anomalies
1. **`Pump` Row 4 `O4` (`MH04MR6328` Permit expiry)**: `11/13/1930` (likely `11/13/2030`).
2. **`MH04NJ4524!A2`**: Banner label says `MH04MR6328`.
3. **`MH04MR6328!O15`**: `Toll &Ext = 50000` on `12/10/2026` (10x normal ₹5,000 — possible typo).
4. **Inconsistent spelling across entries**: `Punne` vs Pune, `Goregoan`/`Goregaonv`, `Bambay` vs `Bombay`, `Opreter`, `Fair`, `Diesal`, `Uria`, `Insorance`, `Diffrence`, `Cammistion`.
5. **Blank date formatting**: Blank formula-linked cells render as `12/30/1899` in `$SP`, `#OP`, `P&L3628`, and `P&L4524`.

### 5.4 Uncertain Calculations (Require Business Confirmation)
1. **`MH04MR6328` Column `U` (`Driver +/-`) formulas**: e.g. `U4 = Q4-53060+6615`, `U6 = Q6-54600+5145`, `U8 = Q8-55100+7897+1300`, `U11 = Q11-73887+12134`, `U13 = Q13-50450+9388`. What are the subtracted constants (`53060`, `54600`, `55100`, `73887`, `50450`) — diesel consumed on the round trip? And what are the added constants (`6615`, `5145`, `7897+1300`, `12134`, `9388`) — driver bhatta / previous balance / extra?
2. **`KM*` multiplier (`18`)**: Why is `Q = Total KM * 18`? Is ₹18/km a fixed driver-cum-fuel rate or mileage allowance, and does it differ per vehicle (`MH04NJ4524` also has `*18`)?
3. **Round-trip column `T` notation (`15=95`, `16=95`, `17=100`, `18=115`, `19=102`, `1=50`)**: What do the two numbers on either side of `=` represent?
4. **Column `U` dual purpose**: Why are vehicle overheads (`Insorance 49000`, `GPS Recharge 2year 8916`) stored in `Driver +/-` (`U`) rather than a dedicated vehicle expense column?
5. **`#OP` settlement status**: Columns `M`, `Q`, `S` on `#OP` are empty even when `Remarks = "Nil"`. How are operator final balances paid and reconciled?
6. **Negative balances (`Gap < 0` or `Balance < 0`)**: e.g., `#OP` rows 103 & 115 (`-100`), `$SP` row 159 (`-233`), `$SP` rows 8, 62, 78, 85, 111, 113, 114 (`-100` to `-1000`). Are these overpayments/adjustments carried into next trip or absorbed?
