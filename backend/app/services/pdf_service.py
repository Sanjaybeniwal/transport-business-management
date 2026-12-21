"""Executive ReportLab PDF generators for slips, ledgers, statements, driver reports & P&L."""

from datetime import datetime
from io import BytesIO
from typing import Any, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


# Corporate palette
NAVY_DARK = colors.HexColor("#0F172A")
NAVY_MID = colors.HexColor("#1E293B")
BRAND_BLUE = colors.HexColor("#2563EB")
BLUE_SOFT = colors.HexColor("#EFF6FF")
BLUE_TOTAL_BG = colors.HexColor("#DBEAFE")
BLUE_BORDER = colors.HexColor("#93C5FD")
EMERALD_SOFT = colors.HexColor("#ECFDF5")
EMERALD_TEXT = colors.HexColor("#047857")
AMBER_SOFT = colors.HexColor("#FFFBEB")
AMBER_TEXT = colors.HexColor("#B45309")
ROSE_SOFT = colors.HexColor("#FFF1F2")
ROSE_TEXT = colors.HexColor("#BE123C")
SLATE_BG = colors.HexColor("#F8FAFC")
SLATE_ALT = colors.HexColor("#F1F5F9")
BORDER_LIGHT = colors.HexColor("#CBD5E1")
TEXT_MAIN = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#64748B")


def _inr(val: float, decimals: int = 2) -> str:
    """Format INR cleanly for ReportLab Helvetica."""
    v = float(val or 0.0)
    sign = "-" if v < 0 else ""
    av = abs(v)
    if decimals == 0:
        return f"{sign}Rs. {av:,.0f}"
    return f"{sign}Rs. {av:,.2f}"


class _NumberedCanvas(canvas.Canvas):
    """Canvas adding crisp corporate footer & 'Page X of Y' across all pages."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[dict] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        w, h = self._pagesize
        margin = 12 * mm
        self.saveState()
        # Top subtle accent bar
        self.setFillColor(BRAND_BLUE)
        self.rect(0, h - 2.2 * mm, w, 2.2 * mm, stroke=0, fill=1)
        # Bottom footer divider & text
        self.setStrokeColor(BORDER_LIGHT)
        self.setLineWidth(0.5)
        self.line(margin, 11 * mm, w - margin, 11 * mm)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(TEXT_MUTED)
        self.drawString(
            margin,
            7 * mm,
            "Beniwal Logistics  |  BUTS Transport Business Management System  |  beniwallogistics.com",
        )
        self.drawRightString(w - margin, 7 * mm, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def _create_doc(
    buf: BytesIO,
    title: str,
    is_landscape: bool = False,
) -> Tuple[SimpleDocTemplate, float]:
    """Return (SimpleDocTemplate, usable_width)."""
    pagesize = landscape(A4) if is_landscape else A4
    margin = 12 * mm
    doc = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=12 * mm,
        bottomMargin=15 * mm,
        title=title,
        author="Beniwal Logistics - BUTS TBMS",
    )
    usable_w = pagesize[0] - 2 * margin
    return doc, usable_w


def _styles() -> dict[str, ParagraphStyle]:
    return {
        "brand": ParagraphStyle(
            "brand", fontName="Helvetica-Bold", fontSize=13.5, leading=16, textColor=colors.white
        ),
        "brand_sub": ParagraphStyle(
            "brand_sub",
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=colors.HexColor("#94A3B8"),
        ),
        "doc_title": ParagraphStyle(
            "doc_title",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            alignment=TA_RIGHT,
            textColor=colors.white,
        ),
        "doc_meta": ParagraphStyle(
            "doc_meta",
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#93C5FD"),
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=colors.HexColor("#334155"),
        ),
        "section": ParagraphStyle(
            "section",
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=NAVY_DARK,
        ),
        "kpi_lbl": ParagraphStyle(
            "kpi_lbl", fontName="Helvetica-Bold", fontSize=6.8, leading=8.5, textColor=TEXT_MUTED
        ),
        "kpi_val": ParagraphStyle(
            "kpi_val", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=NAVY_DARK
        ),
        "th": ParagraphStyle(
            "th",
            fontName="Helvetica-Bold",
            fontSize=7.6,
            leading=9.5,
            textColor=colors.white,
            alignment=TA_LEFT,
        ),
        "th_r": ParagraphStyle(
            "th_r",
            fontName="Helvetica-Bold",
            fontSize=7.6,
            leading=9.5,
            textColor=colors.white,
            alignment=TA_RIGHT,
        ),
        "th_c": ParagraphStyle(
            "th_c",
            fontName="Helvetica-Bold",
            fontSize=7.6,
            leading=9.5,
            textColor=colors.white,
            alignment=TA_CENTER,
        ),
        "td": ParagraphStyle(
            "td",
            fontName="Helvetica",
            fontSize=7.6,
            leading=9.8,
            textColor=TEXT_MAIN,
            alignment=TA_LEFT,
        ),
        "td_r": ParagraphStyle(
            "td_r",
            fontName="Helvetica",
            fontSize=7.6,
            leading=9.8,
            textColor=TEXT_MAIN,
            alignment=TA_RIGHT,
        ),
        "td_c": ParagraphStyle(
            "td_c",
            fontName="Helvetica",
            fontSize=7.6,
            leading=9.8,
            textColor=TEXT_MAIN,
            alignment=TA_CENTER,
        ),
        "td_b": ParagraphStyle(
            "td_b",
            fontName="Helvetica-Bold",
            fontSize=7.8,
            leading=10,
            textColor=NAVY_DARK,
            alignment=TA_LEFT,
        ),
        "td_br": ParagraphStyle(
            "td_br",
            fontName="Helvetica-Bold",
            fontSize=7.8,
            leading=10,
            textColor=NAVY_DARK,
            alignment=TA_RIGHT,
        ),
        "note": ParagraphStyle(
            "note", fontName="Helvetica", fontSize=8, leading=11, textColor=colors.HexColor("#475569")
        ),
    }


def _build_letterhead(
    report_title: str,
    usable_w: float,
    subtitle: str = "",
) -> List[Any]:
    st = _styles()
    now_str = datetime.now().strftime("%d %b %Y, %I:%M %p")
    hdr = Table(
        [
            [
                [
                    Paragraph("BENIWAL LOGISTICS", st["brand"]),
                    Paragraph("BUTS Transport ERP  &bull;  www.beniwallogistics.com", st["brand_sub"]),
                ],
                [
                    Paragraph(escape(report_title), st["doc_title"]),
                    Paragraph(f"Generated: {escape(now_str)}", st["doc_meta"]),
                ],
            ]
        ],
        colWidths=[usable_w * 0.48, usable_w * 0.52],
    )
    hdr.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY_DARK),
                ("LINEBELOW", (0, 0), (-1, -1), 2.5, BRAND_BLUE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    flow: List[Any] = [hdr]
    if subtitle:
        bar = Table([[Paragraph(escape(subtitle), st["subtitle"])]], colWidths=[usable_w])
        bar.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), SLATE_ALT),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        flow.extend([Spacer(1, 2.5 * mm), bar])
    flow.append(Spacer(1, 3.5 * mm))
    return flow


def _build_kpi_strip(
    cards: List[Tuple[str, str, str]],
    usable_w: float,
) -> Table:
    """Render horizontal KPI summary boxes. tone in ('blue','emerald','amber','rose','slate')."""
    st = _styles()
    tone_bg = {
        "blue": BLUE_SOFT,
        "emerald": EMERALD_SOFT,
        "amber": AMBER_SOFT,
        "rose": ROSE_SOFT,
        "slate": SLATE_BG,
    }
    tone_fg = {
        "blue": colors.HexColor("#1D4ED8"),
        "emerald": EMERALD_TEXT,
        "amber": AMBER_TEXT,
        "rose": ROSE_TEXT,
        "slate": NAVY_DARK,
    }
    n = max(1, len(cards))
    col_w = usable_w / n
    cells = []
    cmds: List[Any] = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.6, BORDER_LIGHT),
    ]
    for idx, (label, value, tone) in enumerate(cards):
        val_style = ParagraphStyle(
            f"kpi_v_{idx}",
            parent=st["kpi_val"],
            textColor=tone_fg.get(tone, NAVY_DARK),
        )
        cells.append([Paragraph(escape(label.upper()), st["kpi_lbl"]), Paragraph(escape(value), val_style)])
        cmds.append(("BACKGROUND", (idx, 0), (idx, 0), tone_bg.get(tone, SLATE_BG)))
    tbl = Table([cells], colWidths=[col_w] * n)
    tbl.setStyle(TableStyle(cmds))
    return tbl


def _is_numeric_like(val: str) -> bool:
    s = val.strip()
    if not s or s in ("—", "-"):
        return False
    if s.startswith(("Rs.", "-Rs.", "₹")):
        return True
    cleaned = s.replace(",", "").replace(".", "").replace("-", "").replace("%", "").replace(" km", "").replace(" L", "")
    return cleaned.isdigit()


def _infer_col_widths(rows: List[List[str]], usable_w: float) -> List[float]:
    """Allocate proportional column widths across usable_w based on content lengths."""
    if not rows or not rows[0]:
        return []
    ncols = len(rows[0])
    weights = [0.0] * ncols
    sample = rows[:60]
    for c in range(ncols):
        hdr_len = len(str(rows[0][c]))
        max_len = max([len(str(r[c])) if c < len(r) else 0 for r in sample] + [hdr_len, 4])
        # Clamp extreme long notes so wide tables remain readable
        weights[c] = max(hdr_len + 2, min(max_len, 28))
    total_w = sum(weights) or 1.0
    widths = [(w / total_w) * usable_w for w in weights]
    min_w = max(9 * mm, usable_w / max(ncols * 2.1, 1))
    # Enforce floor and re-normalize so total == usable_w
    widths = [max(min_w, x) for x in widths]
    s = sum(widths)
    return [(x / s) * usable_w for x in widths]


def _styled_table(
    raw_rows: List[List[Any]],
    usable_w: float,
    col_widths: Optional[List[float]] = None,
    right_cols: Optional[Sequence[int]] = None,
    center_cols: Optional[Sequence[int]] = None,
    highlight_last_total: bool = True,
) -> Table:
    """Build wrapped, color-styled, proportionally sized ReportLab table."""
    st = _styles()
    str_rows = [[str(c) if c is not None else "" for c in row] for row in raw_rows]
    if not str_rows:
        return Table([["No data"]], colWidths=[usable_w])

    ncols = len(str_rows[0])
    widths = col_widths or _infer_col_widths(str_rows, usable_w)

    # Detect numeric columns automatically from body rows if not explicitly specified
    auto_right: set[int] = set(right_cols or [])
    auto_center: set[int] = set(center_cols or [])
    if right_cols is None and len(str_rows) > 1:
        for c in range(ncols):
            vals = [str_rows[r][c] for r in range(1, min(len(str_rows), 25)) if c < len(str_rows[r]) and str_rows[r][c].strip()]
            if vals and sum(1 for v in vals if _is_numeric_like(v)) >= max(1, len(vals) * 0.6):
                auto_right.add(c)
            elif str_rows[0][c].strip().lower() in ("s.no", "date", "status", "pod", "sp pod", "op pod", "active", "type", "cycle"):
                auto_center.add(c)

    last_is_total = False
    if highlight_last_total and len(str_rows) > 1:
        last_joined = " ".join(str_rows[-1]).upper()
        if "TOTAL" in last_joined:
            last_is_total = True

    wrapped: List[List[Paragraph]] = []
    style_cmds: List[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY_MID),
        ("LINEBELOW", (0, 0), (-1, 0), 1.5, BRAND_BLUE),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER_LIGHT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]

    for r_idx, row in enumerate(str_rows):
        is_hdr = r_idx == 0
        is_tot = last_is_total and r_idx == len(str_rows) - 1
        p_row: List[Paragraph] = []
        for c_idx in range(ncols):
            txt = row[c_idx] if c_idx < len(row) else ""
            if is_hdr:
                pst = st["th_r"] if c_idx in auto_right else (st["th_c"] if c_idx in auto_center else st["th"])
            elif is_tot:
                pst = st["td_br"] if c_idx in auto_right else st["td_b"]
            else:
                pst = st["td_r"] if c_idx in auto_right else (st["td_c"] if c_idx in auto_center else st["td"])
                up = txt.strip().upper()
                if up in ("PENDING", "UNPAID", "OVERDUE"):
                    pst = ParagraphStyle(f"bad_{r_idx}_{c_idx}", parent=pst, fontName="Helvetica-Bold", textColor=ROSE_TEXT)
                elif up in ("SUBMITTED", "PAID", "SETTLED", "ACTIVE"):
                    pst = ParagraphStyle(f"ok_{r_idx}_{c_idx}", parent=pst, fontName="Helvetica-Bold", textColor=EMERALD_TEXT)
                elif up in ("PARTIAL",):
                    pst = ParagraphStyle(f"warn_{r_idx}_{c_idx}", parent=pst, fontName="Helvetica-Bold", textColor=AMBER_TEXT)
            p_row.append(Paragraph(escape(txt), pst))
        wrapped.append(p_row)

    if last_is_total:
        style_cmds.extend(
            [
                ("BACKGROUND", (0, -1), (-1, -1), BLUE_TOTAL_BG),
                ("LINEABOVE", (0, -1), (-1, -1), 1.2, BRAND_BLUE),
                ("LINEBELOW", (0, -1), (-1, -1), 1.2, NAVY_MID),
            ]
        )

    tbl = Table(wrapped, colWidths=widths, repeatRows=1)
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def build_brokerage_trip_slip_pdf(trip: dict) -> bytes:
    """Generate an executive single-trip Brokerage Payment Advice Slip PDF."""
    buf = BytesIO()
    doc, usable_w = _create_doc(buf, f"Trip Slip #{trip['s_no']}", is_landscape=False)
    st = _styles()

    sp = trip["party_billing"]
    op = trip["operator_payable"]
    m = trip["margin"]

    story = _build_letterhead(
        f"Brokerage Trip Advice #{trip['s_no']}",
        usable_w,
        f"FY {trip['financial_year']}  |  Trip Date: {trip['trip_date']}  |  Vehicle: {trip['vehicle_no']}  |  Route: {trip['from_location']} -> {trip['to_location']}",
    )
    story.append(
        _build_kpi_strip(
            [
                ("Party Net ($SP)", _inr(sp["net_amount"], 0), "blue"),
                ("Party Gap ($SP)", _inr(sp["gap"], 0), "amber" if sp["gap"] else "emerald"),
                ("Operator Net (#OP)", _inr(op["net_amount"], 0), "slate"),
                ("Gross Margin", _inr(m["gross_margin"], 0), "emerald" if m["gross_margin"] >= 0 else "rose"),
            ],
            usable_w,
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Trip &amp; Party Assignment", st["section"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(
        _styled_table(
            [
                ["S.No", "Trip Date", "Vehicle No.", "Route", "Transporter ($SP)", "Operator (#OP)"],
                [
                    f"#{trip['s_no']}",
                    str(trip["trip_date"]),
                    trip["vehicle_no"],
                    f"{trip['from_location']} -> {trip['to_location']}",
                    trip["transporter_name"],
                    trip["operator_name"],
                ],
            ],
            usable_w,
            highlight_last_total=False,
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Dual-Ledger Financial Breakdown", st["section"]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(
        _styled_table(
            [
                ["Component", "Party Billing ($SP)", "Operator Payable (#OP)"],
                ["Freight (Fair)", _inr(sp["fair"]), _inr(op["fair"])],
                ["Mamul", _inr(sp["mamul"]), _inr(op["mamul"])],
                ["Advance Paid / Recd", _inr(sp["advance_total"]), _inr(op["advance_total"])],
                ["Balance", _inr(sp["balance"]), _inr(op["balance"])],
                ["Hammali / TDS", _inr(sp["hammali_tds"]), _inr(op["hammali_tds"])],
                ["Net Amount", _inr(sp["net_amount"]), _inr(op["net_amount"])],
                ["Balance Settled", _inr(sp["bal_pay"]), _inr(op["bal_pay"])],
                ["Remaining Gap", _inr(sp["gap"]), _inr(op["gap"])],
                ["POD Status", sp["pod_status"], op["pod_status"]],
            ],
            usable_w,
            col_widths=[usable_w * 0.36, usable_w * 0.32, usable_w * 0.32],
            right_cols=[1, 2],
            highlight_last_total=False,
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(
        Paragraph(
            f"<b>Margin Breakdown:</b> Gross Margin {_inr(m['gross_margin'])} "
            f"(Freight Diff: {_inr(m['freight_diff'])}, Mamul Diff: {_inr(m['mamul_diff'])})",
            st["note"],
        )
    )
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()


def build_outstanding_statement_pdf(
    trips: List[dict], side: str, party_filter: str = "All Parties"
) -> bytes:
    """Generate Landscape Outstanding Statement PDF for Party ($SP) or Operator (#OP)."""
    buf = BytesIO()
    label = "Party Receivable ($SP)" if side == "PARTY_RECEIVABLE" else "Operator Payable (#OP)"
    key = "party_billing" if side == "PARTY_RECEIVABLE" else "operator_payable"
    doc, usable_w = _create_doc(buf, f"Outstanding Statement - {label}", is_landscape=True)

    rows: List[List[str]] = [["S.No", "Date", "Vehicle", "Route", "Party / Account", "Net Amt", "Settled", "Gap Due", "POD"]]
    total_net = 0.0
    total_paid = 0.0
    total_gap = 0.0
    pod_pending = 0
    for t in trips:
        s = t[key]
        total_net += float(s["net_amount"])
        total_paid += float(s["bal_pay"])
        total_gap += float(s["gap"])
        if s["pod_status"] == "Pending":
            pod_pending += 1
        party_col = t["transporter_name"] if side == "PARTY_RECEIVABLE" else t["operator_name"]
        rows.append(
            [
                str(t["s_no"]),
                str(t["trip_date"]),
                t["vehicle_no"],
                f"{t['from_location']} -> {t['to_location']}",
                party_col,
                _inr(s["net_amount"], 0),
                _inr(s["bal_pay"], 0),
                _inr(s["gap"], 0),
                s["pod_status"],
            ]
        )
    rows.append(["", "", "", "", f"TOTAL ({len(trips)} Trips)", _inr(total_net, 0), _inr(total_paid, 0), _inr(total_gap, 0), ""])

    story = _build_letterhead(
        f"Outstanding Statement — {label}",
        usable_w,
        f"Account Scope: {party_filter}  |  Open Trips: {len(trips)}",
    )
    story.append(
        _build_kpi_strip(
            [
                ("Open Trips", str(len(trips)), "slate"),
                ("Total Net Amount", _inr(total_net, 0), "blue"),
                ("Amount Settled", _inr(total_paid, 0), "emerald"),
                ("Outstanding Gap", _inr(total_gap, 0), "rose"),
                ("POD Pending", str(pod_pending), "amber"),
            ],
            usable_w,
        )
    )
    story.append(Spacer(1, 3.5 * mm))
    story.append(_styled_table(rows, usable_w, right_cols=[5, 6, 7], center_cols=[0, 1, 8]))
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()


def build_driver_cycle_pdf(cycle: dict) -> bytes:
    """Generate Driver Round-Trip Settlement Slip PDF."""
    buf = BytesIO()
    doc, usable_w = _create_doc(buf, f"Driver Settlement {cycle['cycle_label']}", is_landscape=False)

    story = _build_letterhead(
        f"Driver Settlement — {cycle['vehicle_no']}",
        usable_w,
        f"Cycle: {cycle['cycle_label']}  |  Trips: {', '.join(f'#{s}' for s in cycle.get('trip_s_nos', []))}",
    )
    story.append(
        _build_kpi_strip(
            [
                ("Total Distance", f"{cycle['total_km']:,} km", "blue"),
                ("KM* Allowance", _inr(cycle["km_amount"], 0), "emerald"),
                ("Diesel Deducted", _inr(cycle["diesel_deduction"], 0), "amber"),
                ("Net Driver +/-", _inr(cycle["driver_settlement_amount"], 0), "rose" if cycle["driver_settlement_amount"] < 0 else "emerald"),
            ],
            usable_w,
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(
        _styled_table(
            [
                ["Settlement Component", "Value / Calculation"],
                ["Linked Trip S.Nos", ", ".join(f"#{s}" for s in cycle.get("trip_s_nos", [])) or "—"],
                ["Odometer Start KM", f"{cycle['start_km']:,}"],
                ["Odometer End KM", f"{cycle['end_km']:,}"],
                ["Total Distance Covered", f"{cycle['total_km']:,} km"],
                ["KM Rate", f"Rs. {cycle['km_rate']}/km"],
                ["KM* Gross Allowance", _inr(cycle["km_amount"])],
                ["Diesel Deduction (-)", _inr(cycle["diesel_deduction"])],
                ["Bhatta / Adjustments (+)", _inr(cycle["adjustment_amount"])],
                ["NET DRIVER SETTLEMENT (+/-)", _inr(cycle["driver_settlement_amount"])],
                ["Settlement Remark", cycle.get("settlement_note") or "—"],
            ],
            usable_w,
            col_widths=[usable_w * 0.42, usable_w * 0.58],
            right_cols=[1],
            highlight_last_total=False,
        )
    )
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()


def build_vehicle_pnl_pdf(pnl: dict) -> bytes:
    """Generate Landscape Vehicle-Wise Profit & Loss Statement PDF."""
    buf = BytesIO()
    doc, usable_w = _create_doc(buf, f"Vehicle P&L - {pnl['vehicle_no']}", is_landscape=True)

    rows: List[List[str]] = [
        [
            "Period",
            "Fair",
            "Comi+Ext",
            "Dr Adv",
            "Uria",
            "Toll",
            "Trip P&L",
            "EMI (Cnt)",
            "Driver +/-",
            "Overheads",
            "Net P&L",
        ]
    ]
    for block in [pnl["till_today"], *pnl["by_fy"]]:
        rows.append(
            [
                block["label"],
                f"Rs. {block['fair_total']:,.0f}",
                f"Rs. {block['comi_ext_total']:,.0f}",
                f"Rs. {block['dr_advance_total']:,.0f}",
                f"Rs. {block['uria_total']:,.0f}",
                f"Rs. {block['toll_ext_total']:,.0f}",
                f"Rs. {block['trip_profit_loss_total']:,.0f}",
                f"Rs. {block['emi_total']:,.0f} ({block['emi_count']})",
                f"Rs. {block['driver_plus_minus_total']:,.0f}",
                f"Rs. {block['overheads_total']:,.0f}",
                f"Rs. {block['net_profit_loss']:,.0f}",
            ]
        )

    tt = pnl["till_today"]
    story = _build_letterhead(
        f"Vehicle Profit & Loss — {pnl['vehicle_no']}",
        usable_w,
        f"Monthly EMI: {_inr(pnl['monthly_emi'], 0) if pnl.get('monthly_emi') else '—'}  |  KM Rate: Rs. {pnl['km_rate']}/km",
    )
    story.append(
        _build_kpi_strip(
            [
                ("Till-Today Freight Fair", _inr(tt["fair_total"], 0), "blue"),
                ("Total Trip P&L", _inr(tt["trip_profit_loss_total"], 0), "slate"),
                ("EMI + Overheads", _inr(tt["emi_total"] + tt["overheads_total"], 0), "amber"),
                ("Cumulative Net P&L", _inr(tt["net_profit_loss"], 0), "emerald" if tt["net_profit_loss"] >= 0 else "rose"),
            ],
            usable_w,
        )
    )
    story.append(Spacer(1, 3.5 * mm))
    story.append(
        _styled_table(
            rows,
            usable_w,
            right_cols=list(range(1, 11)),
            highlight_last_total=False,
        )
    )
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()


def build_pump_ledger_pdf(ledger: dict) -> bytes:
    """Generate Fuel Pump Credit & Diesel Statement PDF."""
    buf = BytesIO()
    pump = ledger["pump"]
    summary = ledger["summary"]
    doc, usable_w = _create_doc(buf, f"Pump Statement - {pump['name']}", is_landscape=False)

    rows: List[List[str]] = [["Date", "Description", "Qty (L)", "Cred Pay (+)", "Diesel (-)", "Running Bal"]]
    for tx in ledger["items"]:
        rows.append(
            [
                str(tx["tx_date"]),
                tx["description"],
                f"{tx['quantity_liters']:.1f}" if tx["quantity_liters"] else "—",
                _inr(tx["credit_amount"], 0) if tx["credit_amount"] else "—",
                _inr(tx["diesel_amount"], 0) if tx["diesel_amount"] else "—",
                _inr(tx["running_balance"], 0),
            ]
        )
    rows.append(
        [
            "",
            f"TOTAL ({len(ledger['items'])} entries)",
            f"{summary['total_liters']:.1f} L",
            _inr(summary["total_credit"], 0),
            _inr(summary["total_diesel"], 0),
            _inr(summary["closing_balance"], 0),
        ]
    )

    story = _build_letterhead(
        f"Fuel Pump Statement — {pump['name']}",
        usable_w,
        f"Entries: {len(ledger['items'])}  |  Opening Balance: {_inr(summary['opening_balance'], 0)}",
    )
    story.append(
        _build_kpi_strip(
            [
                ("Opening Balance", _inr(summary["opening_balance"], 0), "slate"),
                ("Credit Paid (+)", _inr(summary["total_credit"], 0), "emerald"),
                ("Diesel Filled (-)", f"{_inr(summary['total_diesel'], 0)} ({summary['total_liters']:.0f}L)", "amber"),
                ("Closing Balance", _inr(summary["closing_balance"], 0), "blue" if summary["closing_balance"] >= 0 else "rose"),
            ],
            usable_w,
        )
    )
    story.append(Spacer(1, 3.5 * mm))
    story.append(_styled_table(rows, usable_w, right_cols=[2, 3, 4, 5], center_cols=[0]))
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()


def build_driver_report_pdf(report: dict, mode: str = "monthly", title_filter: str = "") -> bytes:
    """Generate Monthly or Trip-Based Driver Performance & Settlement PDF."""
    buf = BytesIO()
    summary = report["summary"]
    doc, usable_w = _create_doc(buf, f"Driver Report ({mode.title()})", is_landscape=True)

    if mode == "trip":
        rows: List[List[str]] = [["S.No", "Date", "Vehicle", "Driver", "Route", "Dr Adv", "Cycle", "KM*", "Diesel", "Driver +/-"]]
        for tr in report.get("trip_rows", []):
            drv_set = (
                _inr(tr["cycle_driver_settlement"], 0)
                if tr.get("cycle_driver_settlement") is not None
                else (f"(in {tr['cycle_label']})" if tr.get("cycle_label") else "—")
            )
            rows.append(
                [
                    str(tr["s_no"]),
                    str(tr["trip_date"]),
                    tr["vehicle_no"],
                    tr["driver_name"],
                    f"{tr['from_location']} -> {tr['to_location']}",
                    _inr(tr["dr_advance_total"], 0),
                    tr.get("cycle_label") or "—",
                    _inr(tr["cycle_km_amount"], 0) if tr.get("cycle_km_amount") else "—",
                    _inr(tr["cycle_diesel_deduction"], 0) if tr.get("cycle_diesel_deduction") else "—",
                    drv_set,
                ]
            )
        rows.append(
            [
                "",
                "",
                "",
                f"TOTAL ({len(report.get('trip_rows', []))} trips)",
                "",
                _inr(summary["dr_advance_total"], 0),
                "",
                _inr(summary["km_amount"], 0),
                _inr(summary["diesel_deduction_total"], 0),
                _inr(summary["driver_settlement_total"], 0),
            ]
        )
    else:
        rows = [["Month", "Vehicle", "Driver", "Trips", "Cycles", "KM", "KM*", "Dr Adv", "Diesel", "Driver +/-", "Pending"]]
        for m in report.get("monthly_rows", []):
            rows.append(
                [
                    m["month_label"],
                    m["vehicle_no"],
                    m["driver_name"],
                    str(m["trip_count"]),
                    str(m["cycle_count"]),
                    f"{m['total_km']:,}",
                    _inr(m["km_amount"], 0),
                    _inr(m["dr_advance_total"], 0),
                    _inr(m["diesel_deduction"], 0),
                    _inr(m["driver_settlement_amount"], 0),
                    _inr(m["pending_amount"], 0),
                ]
            )
        rows.append(
            [
                "TOTAL",
                "",
                f"{summary['months_count']} months",
                str(summary["trip_count"]),
                str(summary["cycle_count"]),
                f"{summary['total_km']:,}",
                _inr(summary["km_amount"], 0),
                _inr(summary["dr_advance_total"], 0),
                _inr(summary["diesel_deduction_total"], 0),
                _inr(summary["driver_settlement_total"], 0),
                _inr(summary["pending_settlement_total"], 0),
            ]
        )

    story = _build_letterhead(
        f"Driver {mode.title()} Settlement Report",
        usable_w,
        title_filter or "All Vehicles & Drivers",
    )
    story.append(
        _build_kpi_strip(
            [
                ("Trips / Cycles", f"{summary['trip_count']} / {summary['cycle_count']}", "slate"),
                ("Total Distance", f"{summary['total_km']:,} km", "blue"),
                ("KM* Earned", _inr(summary["km_amount"], 0), "emerald"),
                ("Driver Advances", _inr(summary["dr_advance_total"], 0), "amber"),
                ("Net Driver +/-", _inr(summary["driver_settlement_total"], 0), "rose" if summary["driver_settlement_total"] < 0 else "emerald"),
            ],
            usable_w,
        )
    )
    story.append(Spacer(1, 3.5 * mm))
    story.append(_styled_table(rows, usable_w))
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()


def _parse_summary_kpis(summary_line: str) -> List[Tuple[str, str, str]]:
    """Turn 'Trips: 12 | Total: Rs. 5,000 | ...' into clean KPI boxes."""
    if not summary_line:
        return []
    tones = ["blue", "emerald", "amber", "rose", "slate"]
    cards: List[Tuple[str, str, str]] = []
    for idx, part in enumerate(summary_line.split("|")):
        chunk = part.strip()
        if not chunk:
            continue
        if ":" in chunk:
            k, v = chunk.split(":", 1)
            cards.append((k.strip(), v.strip(), tones[idx % len(tones)]))
        else:
            cards.append((f"Metric {idx + 1}", chunk, tones[idx % len(tones)]))
    return cards[:5]


def build_filtered_table_pdf(
    title: str,
    subtitle: str,
    headers: List[str],
    rows: List[List[str]],
    summary_line: str = "",
) -> bytes:
    """Export any filtered manager table into an executive ReportLab PDF."""
    buf = BytesIO()
    is_wide = len(headers) >= 7
    doc, usable_w = _create_doc(buf, title, is_landscape=is_wide)
    table_rows: List[List[Any]] = [headers] + (
        rows if rows else [["No matching records found"] + [""] * max(0, len(headers) - 1)]
    )

    story = _build_letterhead(title, usable_w, subtitle)
    kpis = _parse_summary_kpis(summary_line)
    if kpis:
        story.append(_build_kpi_strip(kpis, usable_w))
        story.append(Spacer(1, 3.5 * mm))
    story.append(_styled_table(table_rows, usable_w))
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()
