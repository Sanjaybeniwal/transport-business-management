"""Excel (OpenPyXL) import/export and ReportLab PDF endpoints."""

from typing import Any, List, Literal, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel
from app.core.database import get_database, reset_operational_data
from app.core.deps import get_current_user, require_roles
from app.routers.brokerage import list_brokerage_trips
from app.routers.credit_cards import list_credit_cards
from app.routers.drivers import list_drivers
from app.routers.fuel_pumps import list_pump_transactions
from app.routers.own_fleet import (
    get_driver_report,
    get_vehicle_pnl,
    list_cycles,
    list_expenses,
    list_own_trips,
)
from app.routers.parties import list_parties
from app.routers.routes import list_routes
from app.routers.self_balances import list_self_balances
from app.routers.vehicles import list_vehicles
from app.routers.website import list_admin_inquiries
from app.services.excel_service import (
    build_filtered_table_excel,
    export_buts_backup_bytes,
    export_driver_report_bytes,
    export_workbook_bytes,
    import_buts_workbook,
)
from app.services.pdf_service import (
    build_brokerage_trip_slip_pdf,
    build_driver_cycle_pdf,
    build_driver_report_pdf,
    build_filtered_table_pdf,
    build_outstanding_statement_pdf,
    build_pump_ledger_pdf,
    build_vehicle_pnl_pdf,
)

router = APIRouter(prefix="/reports", tags=["Reports, Excel & PDF"])


class ResetDatabaseRequest(BaseModel):
    confirm_text: str
    include_credit_cards: bool = False
    include_km_rules: bool = False


@router.post("/reset-data")
async def reset_database_data(
    payload: ResetDatabaseRequest,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict:
    """Admin-only reset of operational ledger & master data before a fresh Excel upload."""
    if payload.confirm_text.strip().upper() != "RESET":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Confirmation failed: type "RESET" to clear database data',
        )
    deleted_counts = await reset_operational_data(
        db,
        include_credit_cards=payload.include_credit_cards,
        include_km_rules=payload.include_km_rules,
    )
    return {
        "status": "reset_complete",
        "deleted_counts": deleted_counts,
        "total_deleted": sum(deleted_counts.values()),
    }


@router.post("/import-excel")
async def import_excel(
    financial_year: str = Query(default="2026-27"),
    file: UploadFile = File(...),
    current_user: dict = Depends(require_roles("admin", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict:
    """Import BUTS-format Excel workbook via OpenPyXL and return reconciliation counts."""
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .xlsx Excel workbooks are supported",
        )
    content = await file.read()
    return await import_buts_workbook(
        db=db,
        file_bytes=content,
        user_id=current_user["_id"],
        financial_year=financial_year,
    )


@router.get("/export-excel")
async def export_excel(
    financial_year: str = Query(default="2026-27"),
    format: Literal["tbms", "buts"] = Query(default="tbms"),
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Export all live TBMS ledgers into OpenPyXL .xlsx (TBMS summary or exact BUTS 8-sheet backup format)."""
    if format == "buts":
        data = await export_buts_backup_bytes(db, financial_year=financial_year)
        filename = f"BUTS_{financial_year}_Backup.xlsx"
    else:
        data = await export_workbook_bytes(db, financial_year=financial_year)
        filename = f"BUTS_TBMS_{financial_year}.xlsx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/pdf/brokerage-trip/{trip_id}")
async def pdf_brokerage_trip_slip(
    trip_id: str,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Download single brokerage trip payment advice PDF."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")
    trip = await db.brokerage_trips.find_one({"_id": oid})
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    pdf_bytes = build_brokerage_trip_slip_pdf(trip)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="trip_slip_{trip["s_no"]}.pdf"'
        },
    )


@router.get("/pdf/outstanding")
async def pdf_outstanding_statement(
    side: Literal["PARTY_RECEIVABLE", "OPERATOR_PAYABLE"] = "PARTY_RECEIVABLE",
    financial_year: str = Query(default="2026-27"),
    party_name: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Download Outstanding Statement PDF for Party ($SP) or Operator (#OP)."""
    key = "party_billing" if side == "PARTY_RECEIVABLE" else "operator_payable"
    query: dict = {f"{key}.gap": {"$ne": 0}}
    if financial_year != "ALL":
        query["financial_year"] = financial_year
    if party_name and party_name.strip():
        field = "transporter_name" if side == "PARTY_RECEIVABLE" else "operator_name"
        query[field] = {"$regex": party_name.strip(), "$options": "i"}

    trips = (
        await db.brokerage_trips.find(query).sort("s_no", 1).to_list(length=2000)
    )
    pdf_bytes = build_outstanding_statement_pdf(
        trips, side=side, party_filter=party_name or "All Parties"
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="outstanding_{side.lower()}.pdf"'
        },
    )


@router.get("/pdf/driver-cycle/{cycle_id}")
async def pdf_driver_cycle_slip(
    cycle_id: str,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Download Driver Round-Trip Settlement Slip PDF."""
    try:
        oid = ObjectId(cycle_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid cycle id")
    cycle = await db.round_trip_cycles.find_one({"_id": oid})
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle not found")
    pdf_bytes = build_driver_cycle_pdf(cycle)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="driver_cycle_{cycle["vehicle_no"]}.pdf"'
        },
    )


@router.get("/pdf/vehicle-pnl")
async def pdf_vehicle_pnl(
    vehicle_no: str,
    financial_year: str = Query(default="2026-27"),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Download Vehicle-Wise P&L Report PDF."""
    pnl_obj = await get_vehicle_pnl(
        vehicle_no=vehicle_no,
        financial_year=financial_year,
        _=user,
        db=db,
    )
    pdf_bytes = build_vehicle_pnl_pdf(pnl_obj.model_dump())
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="pnl_{pnl_obj.vehicle_no}.pdf"'
        },
    )


@router.get("/pdf/pump/{pump_id}")
async def pdf_pump_ledger(
    pump_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Download Fuel Pump Credit & Diesel Statement PDF."""
    ledger_obj = await list_pump_transactions(pump_id=pump_id, _=user, db=db)
    pdf_bytes = build_pump_ledger_pdf(ledger_obj.model_dump())
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="pump_statement.pdf"'},
    )


@router.get("/pdf/driver-report")
async def pdf_driver_report(
    mode: Literal["monthly", "trip"] = "monthly",
    financial_year: str = Query(default="2026-27"),
    vehicle_no: Optional[str] = None,
    driver_id: Optional[str] = None,
    month: Optional[str] = None,
    search: Optional[str] = None,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Download Monthly or Trip-Based Driver Report PDF."""
    report_obj = await get_driver_report(
        financial_year=financial_year,
        vehicle_no=vehicle_no,
        driver_id=driver_id,
        month=month,
        search=search,
        _=user,
        db=db,
    )
    parts = [f"FY {financial_year}"]
    if vehicle_no:
        parts.append(vehicle_no.upper())
    if month and month != "ALL":
        parts.append(month)
    if search and search.strip():
        parts.append(f"Filter: {search.strip()}")
    pdf_bytes = build_driver_report_pdf(
        report_obj.model_dump(), mode=mode, title_filter=", ".join(parts)
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="driver_report_{mode}_{financial_year}.pdf"'
        },
    )


@router.get("/excel/driver-report")
async def excel_driver_report(
    financial_year: str = Query(default="2026-27"),
    vehicle_no: Optional[str] = None,
    driver_id: Optional[str] = None,
    month: Optional[str] = None,
    search: Optional[str] = None,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Download Monthly & Trip-Based Driver Report Excel workbook (.xlsx)."""
    report_obj = await get_driver_report(
        financial_year=financial_year,
        vehicle_no=vehicle_no,
        driver_id=driver_id,
        month=month,
        search=search,
        _=user,
        db=db,
    )
    data = export_driver_report_bytes(report_obj.model_dump())
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="driver_report_{financial_year}.xlsx"'
        },
    )


@router.get("/manager-export")
async def manager_filtered_export(
    module: Literal[
        "brokerage",
        "own_trips",
        "own_cycles",
        "own_expenses",
        "pump",
        "self_balance",
        "vehicles",
        "parties",
        "drivers",
        "routes",
        "inquiries",
        "credit_cards",
    ],
    format: Literal["excel", "pdf"] = "excel",
    financial_year: str = Query(default="2026-27"),
    billing_month: Optional[str] = None,
    search: Optional[str] = None,
    party_pod_status: Optional[Literal["Pending", "Submitted"]] = None,
    operator_pod_status: Optional[Literal["Pending", "Submitted"]] = None,
    party_pending_only: bool = False,
    operator_pending_only: bool = False,
    vehicle_no: Optional[str] = None,
    pump_id: Optional[str] = None,
    tx_type: Optional[Literal["CREDIT_PAYMENT", "DIESEL_FILL"]] = None,
    status_filter: Optional[str] = None,
    ownership_type: Optional[Literal["OWNED_COMMERCIAL", "OWNED_SUPPORT", "MARKET"]] = None,
    party_type: Optional[Literal["TRANSPORTER", "OPERATOR", "BOTH"]] = None,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Export the currently searched/filtered view of any Manager module as Excel or PDF."""
    title = module.replace("_", " ").title()
    subtitle_parts = [f"Filter: {search.strip()}"] if search and search.strip() else ["All Records"]
    headers: List[str] = []
    rows: List[List[Any]] = []
    num_cols: Optional[List[int]] = None
    totals_row: Optional[List[Any]] = None
    summary_line = ""

    if module == "brokerage":
        title = f"Brokerage Trips ($SP & #OP) — FY {financial_year}"
        res = await list_brokerage_trips(
            financial_year=financial_year,
            search=search,
            party_pod_status=party_pod_status,
            operator_pod_status=operator_pod_status,
            party_pending_only=party_pending_only,
            operator_pending_only=operator_pending_only,
            _=user,
            db=db,
        )
        headers = [
            "S.No", "Date", "Vehicle", "From", "To", "Transporter", "Operator",
            "SP Fair", "SP Gap", "SP POD", "OP Fair", "OP Gap", "OP POD", "Margin",
        ]
        for t in res.items:
            rows.append([
                t.s_no, str(t.trip_date), t.vehicle_no, t.from_location, t.to_location,
                t.transporter_name, t.operator_name,
                t.party_billing.fair, t.party_billing.gap, t.party_billing.pod_status,
                t.operator_payable.fair, t.operator_payable.gap, t.operator_payable.pod_status,
                t.margin.gross_margin,
            ])
        num_cols = [8, 9, 11, 12, 14]
        s = res.summary
        totals_row = [
            "", "", "", "", "", "TOTAL", f"{s.trip_count} trips",
            s.party.fair, s.party.gap, "", s.operator.fair, s.operator.gap, "", s.gross_margin,
        ]
        summary_line = (
            f"Trips: {s.trip_count} | SP Fair: Rs. {s.party.fair:,.0f} (Gap: Rs. {s.party.gap:,.0f}) | "
            f"OP Fair: Rs. {s.operator.fair:,.0f} (Gap: Rs. {s.operator.gap:,.0f}) | Margin: Rs. {s.gross_margin:,.0f}"
        )

    elif module == "own_trips":
        title = f"Own Fleet Trips ({vehicle_no or 'All Vehicles'}) — FY {financial_year}"
        items = await list_own_trips(
            vehicle_no=vehicle_no, financial_year=financial_year, search=search, _=user, db=db
        )
        headers = [
            "S.No", "Date", "Vehicle", "From", "To", "Transporter",
            "Fair", "Advance", "Balance", "Dr Adv", "Uria", "Toll", "Trip P&L", "Cycle",
        ]
        for ot in items:
            rows.append([
                ot.s_no, str(ot.trip_date), ot.vehicle_no, ot.from_location, ot.to_location,
                ot.transporter_name, ot.fair, ot.advance, ot.balance,
                ot.dr_advance_total, ot.uria, ot.toll_ext, ot.trip_profit_loss, ot.cycle_label or "",
            ])
        num_cols = [7, 8, 9, 10, 11, 12, 13]
        f_tot = round(sum(x.fair for x in items), 2)
        tpl_tot = round(sum(x.trip_profit_loss for x in items), 2)
        totals_row = ["", "", "", "", "", f"TOTAL ({len(items)})", f_tot, round(sum(x.advance for x in items), 2), round(sum(x.balance for x in items), 2), round(sum(x.dr_advance_total for x in items), 2), round(sum(x.uria for x in items), 2), round(sum(x.toll_ext for x in items), 2), tpl_tot, ""]
        summary_line = f"Trips: {len(items)} | Total Fair: Rs. {f_tot:,.0f} | Total Trip P&L: Rs. {tpl_tot:,.0f}"

    elif module == "own_cycles":
        title = f"Round-Trip Cycles ({vehicle_no or 'All Vehicles'}) — FY {financial_year}"
        items = await list_cycles(
            vehicle_no=vehicle_no, financial_year=financial_year, search=search, _=user, db=db
        )
        headers = ["Vehicle", "Cycle", "Trip S.Nos", "Start KM", "End KM", "Total KM", "Rate", "KM*", "Diesel", "Bhatta", "Driver +/-", "Note"]
        for c in items:
            rows.append([
                c.vehicle_no, c.cycle_label, ",".join(f"#{n}" for n in c.trip_s_nos),
                c.start_km, c.end_km, c.total_km, c.km_rate, c.km_amount,
                c.diesel_deduction, c.adjustment_amount, c.driver_settlement_amount, c.settlement_note or "",
            ])
        num_cols = [4, 5, 6, 7, 8, 9, 10, 11]
        drv_tot = round(sum(c.driver_settlement_amount for c in items), 2)
        km_tot = sum(c.total_km for c in items)
        totals_row = ["TOTAL", f"{len(items)} cycles", "", "", "", km_tot, "", round(sum(c.km_amount for c in items), 2), round(sum(c.diesel_deduction for c in items), 2), round(sum(c.adjustment_amount for c in items), 2), drv_tot, ""]
        summary_line = f"Cycles: {len(items)} | Total KM: {km_tot:,} | Net Driver +/-: Rs. {drv_tot:,.0f}"

    elif module == "own_expenses":
        title = f"Own Fleet Expenses ({vehicle_no or 'All Vehicles'}) — FY {financial_year}"
        items = await list_expenses(
            vehicle_no=vehicle_no, financial_year=financial_year, search=search, _=user, db=db
        )
        headers = ["Date", "Vehicle", "Category", "Description", "Amount"]
        for ex in items:
            rows.append([str(ex.expense_date), ex.vehicle_no, ex.category, ex.description, ex.amount])
        num_cols = [5]
        amt_tot = round(sum(ex.amount for ex in items), 2)
        totals_row = ["", "", "", f"TOTAL ({len(items)})", amt_tot]
        summary_line = f"Expenses: {len(items)} | Total Amount: Rs. {amt_tot:,.0f}"

    elif module == "pump":
        if not pump_id:
            first_pump = await db.fuel_pumps.find_one({}, sort=[("name", 1)])
            if not first_pump:
                raise HTTPException(status_code=404, detail="No fuel pump found")
            pump_id = str(first_pump["_id"])
        res = await list_pump_transactions(
            pump_id=pump_id, search=search, tx_type=tx_type, _=user, db=db
        )
        title = f"Pump Ledger — {res.pump.name}"
        headers = ["Date", "Type", "Description", "Vehicle", "Qty (L)", "Cred Pay (+)", "Diesel (-)", "Running Bal"]
        for tx in res.items:
            rows.append([
                str(tx.tx_date), tx.tx_type, tx.description, tx.vehicle_no or "",
                tx.quantity_liters, tx.credit_amount, tx.diesel_amount, tx.running_balance,
            ])
        num_cols = [5, 6, 7, 8]
        s = res.summary
        totals_row = ["", "", f"TOTAL ({len(res.items)} rows)", "", s.total_liters, s.total_credit, s.total_diesel, s.closing_balance]
        summary_line = f"Rows: {len(res.items)} | Liters: {s.total_liters:,.1f} L | Credit: Rs. {s.total_credit:,.0f} | Diesel: Rs. {s.total_diesel:,.0f} | Pump Closing: Rs. {s.closing_balance:,.0f}"

    elif module == "self_balance":
        sf: Literal["ALL", "OPEN", "SETTLED"] = status_filter if status_filter in ("ALL", "OPEN", "SETTLED") else "ALL"
        res = await list_self_balances(status_filter=sf, search=search, _=user, db=db)
        title = f"Self Vehicle Balance ({sf})"
        headers = ["S.No", "Date", "Vehicle", "From", "To", "Transporter", "Fair", "Balance", "Received", "Difference", "Status", "Remarks"]
        for it in res.items:
            rows.append([
                it.s_no, str(it.trip_date), it.vehicle_no, it.from_location, it.to_location,
                it.transporter_name, it.fair, it.balance, it.balance_rcd, it.difference,
                "Settled" if it.is_settled else "Open", it.remarks or "",
            ])
        num_cols = [7, 8, 9, 10]
        bal_sum = round(sum(x.balance for x in res.items), 2)
        rcd_sum = round(sum(x.balance_rcd for x in res.items), 2)
        diff_sum = round(sum(x.difference for x in res.items), 2)
        totals_row = ["", "", "", "", "", f"TOTAL ({len(res.items)})", round(sum(x.fair for x in res.items), 2), bal_sum, rcd_sum, diff_sum, "", ""]
        summary_line = f"Records: {len(res.items)} | Balance: Rs. {bal_sum:,.0f} | Received: Rs. {rcd_sum:,.0f} | Difference: Rs. {diff_sum:,.0f}"

    elif module == "vehicles":
        title = "Vehicles & Compliance Registry"
        items = await list_vehicles(ownership_type=ownership_type, search=search, _=user, db=db)
        headers = ["Vehicle No", "Type", "Driver", "Operator", "EMI", "KM Rate", "Insurance Exp", "Fitness Exp", "Permit Exp", "Tax Exp"]
        for v in items:
            rows.append([
                v.vehicle_no, v.ownership_type, v.assigned_driver_name or "",
                v.default_operator_name or "", v.monthly_emi or 0, v.km_rate or 0,
                str(v.compliance.insurance_expiry or ""), str(v.compliance.fitness_expiry or ""),
                str(v.compliance.permit_expiry or ""), str(v.compliance.tax_expiry or ""),
            ])
        num_cols = [5, 6]
        summary_line = f"Total Matched Vehicles: {len(items)}"

    elif module == "parties":
        title = "Parties Directory (Transporters & Operators)"
        items = await list_parties(party_type=party_type, search=search, _=user, db=db)
        headers = ["Name", "Type", "City", "Phone", "Default Mamul", "Notes"]
        for p in items:
            rows.append([p.name, p.party_type, p.city or "", p.phone or "", p.default_mamul or 0, p.notes or ""])
        num_cols = [5]
        summary_line = f"Matched Parties: {len(items)}"

    elif module == "drivers":
        title = "Fleet Drivers Directory"
        items = await list_drivers(search=search, active_only=False, _=user, db=db)
        headers = ["Name", "Phone", "License No", "License Expiry", "Emergency Contact", "Monthly Salary", "Status"]
        for d in items:
            rows.append([
                d.name, d.phone or "", d.license_no or "", str(d.license_expiry or ""),
                d.emergency_contact or "", d.monthly_salary or 0, "Active" if d.is_active else "Inactive",
            ])
        num_cols = [6]
        summary_line = f"Matched Drivers: {len(items)}"

    elif module == "routes":
        title = "Standard Freight Corridors / Routes"
        items = await list_routes(search=search, _=user, db=db)
        headers = ["Origin", "Destination", "Ref Party Fair", "Ref Operator Fair", "Default Hammali", "Active"]
        for r in items:
            rows.append([r.origin, r.destination, r.reference_party_fair or 0, r.reference_operator_fair or 0, r.default_hammali or 0, "Yes" if r.is_active else "No"])
        num_cols = [3, 4, 5]
        summary_line = f"Matched Routes: {len(items)}"

    elif module == "inquiries":
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin role required for inquiry export")
        title = "Website Freight Quote Inquiries"
        inq_sf = status_filter if status_filter in ("NEW", "CONTACTED", "QUOTED", "CLOSED") else None
        items = await list_admin_inquiries(status_filter=inq_sf, search=search, _=user, db=db)
        headers = ["Name", "Company", "Phone", "Email", "From", "To", "Vehicle", "Weight", "Status", "Notes"]
        for inq in items:
            rows.append([
                inq.name, inq.company or "", inq.phone, inq.email or "",
                inq.from_location, inq.to_location, inq.vehicle_type or "",
                inq.weight_or_load or "", inq.status, inq.admin_notes or inq.message or "",
            ])
        summary_line = f"Matched Inquiries: {len(items)}"

    elif module == "credit_cards":
        cc_sf: Literal["ALL", "PAID", "UNPAID", "ALERT_2D", "FLAGGED", "ACTIVE", "INACTIVE"] = (
            status_filter
            if status_filter in ("ALL", "PAID", "UNPAID", "ALERT_2D", "FLAGGED", "ACTIVE", "INACTIVE")
            else "ALL"
        )
        board = await list_credit_cards(
            billing_month=billing_month,
            search=search,
            status_filter=cc_sf,
            as_of_date=None,
            alert_days=2,
            _=user,
            db=db,
        )
        title = f"Credit Card Manager — {board.month_label}"
        subtitle_parts = [f"Month: {board.month_label}", f"Status: {cc_sf}"]
        if search and search.strip():
            subtitle_parts.append(f"Filter: {search.strip()}")
        headers = [
            "Card", "Bank", "Holder", "Cycle", "Next Bill Date", "Next Pay Date",
            "Bill Amt", "Paid Amt", "Balance Due", "Use", "Status", "Tag",
        ]
        for card in board.items:
            rows.append([
                card.card_label, card.bank_name, card.holder_name, card.cycle_code,
                card.next_bill_date, card.next_pay_date, card.bill_amount, card.paid_amount,
                card.balance_due, card.use_value, card.bill_status, card.cycle_tag or "",
            ])
        num_cols = [7, 8, 9, 10]
        cs = board.summary
        totals_row = [
            "TOTAL", f"{cs.card_count} cards", "", "", "", "",
            cs.total_bill_amount, cs.total_paid_amount, cs.total_balance_due,
            cs.total_use_value, f"{cs.alert_2d_count} alerts", "",
        ]
        summary_line = (
            f"Cards: {cs.card_count} | Bill: Rs. {cs.total_bill_amount:,.0f} | "
            f"Paid: Rs. {cs.total_paid_amount:,.0f} | Due: Rs. {cs.total_balance_due:,.0f} | "
            f"Total Use: {cs.total_use_value:g}"
        )

    subtitle = " | ".join(subtitle_parts)
    if format == "pdf":
        str_rows = [[str(c) if c is not None else "" for c in row] for row in rows]
        if totals_row:
            str_rows.append([str(c) if c is not None else "" for c in totals_row])
        pdf_bytes = build_filtered_table_pdf(
            title=title, subtitle=subtitle, headers=headers, rows=str_rows, summary_line=summary_line
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="{module}_filtered.pdf"'},
        )

    xlsx_bytes = build_filtered_table_excel(
        sheet_title=title, headers=headers, rows=rows, num_cols=num_cols, totals_row=totals_row
    )
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{module}_filtered.xlsx"'},
    )
