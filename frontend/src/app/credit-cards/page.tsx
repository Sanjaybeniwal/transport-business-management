"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  BellRing,
  Calendar,
  CalendarClock,
  CheckCircle2,
  Clock,
  CreditCard,
  Flag,
  History,
  LayoutGrid,
  List,
  Pencil,
  Plus,
  Search,
  Trash2,
  Wallet,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { FilteredExportButtons } from "@/components/export-buttons";
import {
  addCreditCardTxApi,
  createCreditCardApi,
  CreditCardAlertItem,
  CreditCardBoardResponse,
  CreditCardItem,
  CreditCardStatusFilter,
  CreditCardTx,
  CreditCardTxType,
  deleteCreditCardApi,
  deleteCreditCardTxApi,
  downloadManagerExportApi,
  listCreditCardAlertsApi,
  listCreditCardsApi,
  listCreditCardTxsApi,
  updateCreditCardApi,
  upsertCreditCardMonthApi,
} from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

function fmtMonthLabel(ym: string): string {
  const [y, m] = ym.split("-").map(Number);
  if (!y || !m) return ym;
  return new Date(y, m - 1, 1).toLocaleDateString("en-IN", {
    month: "short",
    year: "numeric",
  });
}

function fmtShortDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  if (!y || !m || !d) return iso;
  return new Date(y, m - 1, d).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
  });
}

function ordinalDay(day: number): string {
  const mod100 = day % 100;
  if (mod100 >= 11 && mod100 <= 13) return `${day}th`;
  switch (day % 10) {
    case 1:
      return `${day}st`;
    case 2:
      return `${day}nd`;
    case 3:
      return `${day}rd`;
    default:
      return `${day}th`;
  }
}

function monthOptionsWithNeighbors(apiMonths: string[], asOfDate?: string): string[] {
  const base = asOfDate ? new Date(`${asOfDate}T00:00:00`) : null;
  if (!base || Number.isNaN(base.getTime())) {
    return Array.from(new Set(apiMonths)).sort().reverse();
  }
  const cur = `${base.getFullYear()}-${String(base.getMonth() + 1).padStart(2, "0")}`;
  const prevD = new Date(base.getFullYear(), base.getMonth() - 1, 1);
  const prev = `${prevD.getFullYear()}-${String(prevD.getMonth() + 1).padStart(2, "0")}`;
  const nextD = new Date(base.getFullYear(), base.getMonth() + 1, 1);
  const next = `${nextD.getFullYear()}-${String(nextD.getMonth() + 1).padStart(2, "0")}`;
  return Array.from(new Set([...apiMonths, next, cur, prev])).sort().reverse();
}

function bankAccentClasses(bankName: string): {
  strip: string;
  pill: string;
} {
  const b = bankName.toLowerCase();
  if (b.includes("hdfc")) return { strip: "bg-blue-600", pill: "bg-blue-50 text-blue-700 border-blue-200" };
  if (b.includes("sbi")) return { strip: "bg-sky-600", pill: "bg-sky-50 text-sky-700 border-sky-200" };
  if (b.includes("icici")) return { strip: "bg-orange-600", pill: "bg-orange-50 text-orange-700 border-orange-200" };
  if (b.includes("axis")) return { strip: "bg-rose-700", pill: "bg-rose-50 text-rose-700 border-rose-200" };
  if (b.includes("rbl")) return { strip: "bg-indigo-600", pill: "bg-indigo-50 text-indigo-700 border-indigo-200" };
  if (b.includes("indus")) return { strip: "bg-amber-700", pill: "bg-amber-50 text-amber-800 border-amber-200" };
  if (b.includes("idfc")) return { strip: "bg-teal-600", pill: "bg-teal-50 text-teal-700 border-teal-200" };
  if (b.includes("yes")) return { strip: "bg-cyan-600", pill: "bg-cyan-50 text-cyan-700 border-cyan-200" };
  return { strip: "bg-slate-700", pill: "bg-slate-100 text-slate-700 border-slate-200" };
}

export default function CreditCardsPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const isAdmin = user?.role === "admin";

  const [board, setBoard] = useState<CreditCardBoardResponse | null>(null);
  const [alerts, setAlerts] = useState<CreditCardAlertItem[]>([]);
  const [billingMonth, setBillingMonth] = useState<string>("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<CreditCardStatusFilter>("ALL");
  const [viewMode, setViewMode] = useState<"CARDS" | "LIST">("CARDS");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Add/Edit Card Modal
  const [cardModalOpen, setCardModalOpen] = useState(false);
  const [editingCard, setEditingCard] = useState<CreditCardItem | null>(null);
  const [cardForm, setCardForm] = useState({
    card_label: "",
    bank_name: "",
    last4: "",
    holder_name: "Sanjay",
    cycle_tag: "",
    bill_day: "12",
    pay_day: "1",
    credit_limit: "0",
    default_swap_limit: "0",
    is_flagged: false,
    is_active: true,
    display_order: "100",
    notes: "",
    initial_bill_amount: "0",
    initial_use_value: "0",
  });

  // Use / Payment / Monthly Bill Modal
  const [usageModalOpen, setUsageModalOpen] = useState(false);
  const [usageCard, setUsageCard] = useState<CreditCardItem | null>(null);
  const [usageMode, setUsageMode] = useState<"LOG_TX" | "EDIT_MONTH">("LOG_TX");
  const [txForm, setTxForm] = useState({
    tx_date: "",
    tx_type: "USE" as CreditCardTxType,
    amount: "",
    use_units: "",
    description: "",
    reference: "",
  });
  const [monthForm, setMonthForm] = useState({
    bill_amount: "0",
    paid_amount: "0",
    use_value: "0",
    is_paid: false,
    paid_date: "",
    remarks: "",
  });

  // History Modal
  const [historyCard, setHistoryCard] = useState<CreditCardItem | null>(null);
  const [historyTxs, setHistoryTxs] = useState<CreditCardTx[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  const loadData = useCallback(async () => {
    if (!user) return;
    setBusy(true);
    setError(null);
    try {
      const [boardRes, alertRes] = await Promise.all([
        listCreditCardsApi({
          billing_month: billingMonth || undefined,
          search: search || undefined,
          status_filter: statusFilter,
        }),
        listCreditCardAlertsApi(2),
      ]);
      setBoard(boardRes);
      if (!billingMonth) setBillingMonth(boardRes.billing_month);
      setAlerts(alertRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load credit cards");
    } finally {
      setBusy(false);
    }
  }, [user, billingMonth, search, statusFilter]);

  useEffect(() => {
    const t = setTimeout(() => {
      loadData();
    }, 150);
    return () => clearTimeout(t);
  }, [loadData]);

  const monthsList = useMemo(
    () => monthOptionsWithNeighbors(board?.available_months ?? [], board?.as_of_date),
    [board?.available_months, board?.as_of_date]
  );

  function openAddCard() {
    setEditingCard(null);
    setCardForm({
      card_label: "",
      bank_name: "",
      last4: "",
      holder_name: "Sanjay",
      cycle_tag: "",
      bill_day: "15",
      pay_day: "5",
      credit_limit: "0",
      default_swap_limit: "0",
      is_flagged: false,
      is_active: true,
      display_order: String((board?.items.length ?? 0) + 1),
      notes: "",
      initial_bill_amount: "0",
      initial_use_value: "0",
    });
    setCardModalOpen(true);
  }

  function openEditCard(card: CreditCardItem) {
    setEditingCard(card);
    setCardForm({
      card_label: card.card_label,
      bank_name: card.bank_name,
      last4: card.last4,
      holder_name: card.holder_name,
      cycle_tag: card.cycle_tag || "",
      bill_day: String(card.bill_day),
      pay_day: String(card.pay_day),
      credit_limit: String(card.credit_limit || 0),
      default_swap_limit: String(card.default_swap_limit || 0),
      is_flagged: card.is_flagged,
      is_active: card.is_active,
      display_order: String(card.display_order || 0),
      notes: card.notes || "",
      initial_bill_amount: String(card.bill_amount || 0),
      initial_use_value: String(card.use_value || 0),
    });
    setCardModalOpen(true);
  }

  async function handleSaveCard(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    const activeMonth = billingMonth || board?.billing_month || new Date().toISOString().slice(0, 7);
    try {
      const payload = {
        card_label: cardForm.card_label.trim(),
        bank_name: cardForm.bank_name.trim(),
        last4: cardForm.last4.trim(),
        holder_name: cardForm.holder_name.trim() || "Sanjay",
        cycle_tag: cardForm.cycle_tag.trim() || null,
        bill_day: Number(cardForm.bill_day),
        pay_day: Number(cardForm.pay_day),
        credit_limit: Number(cardForm.credit_limit || 0),
        default_swap_limit: Number(cardForm.default_swap_limit || 0),
        is_flagged: cardForm.is_flagged,
        is_active: cardForm.is_active,
        display_order: Number(cardForm.display_order || 0),
        notes: cardForm.notes.trim() || null,
      };
      if (editingCard) {
        await updateCreditCardApi(editingCard.id, payload, activeMonth);
        setNotice(`Updated ${payload.card_label}`);
      } else {
        await createCreditCardApi(
          payload,
          activeMonth,
          Number(cardForm.initial_bill_amount || 0),
          Number(cardForm.initial_use_value || 0)
        );
        setNotice(`Added credit card ${payload.card_label}`);
      }
      setCardModalOpen(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save card");
    }
  }

  function openUsageModal(
    card: CreditCardItem,
    defaultMode: "LOG_TX" | "EDIT_MONTH" = "LOG_TX",
    defaultTxType: CreditCardTxType = "USE"
  ) {
    setUsageCard(card);
    setUsageMode(defaultMode);
    setTxForm({
      tx_date: new Date().toISOString().slice(0, 10),
      tx_type: defaultTxType,
      amount: defaultTxType === "PAYMENT" && card.balance_due > 0 ? String(card.balance_due) : "",
      use_units: "",
      description: "",
      reference: "",
    });
    setMonthForm({
      bill_amount: String(card.bill_amount),
      paid_amount: String(card.paid_amount),
      use_value: String(card.use_value),
      is_paid: card.is_paid,
      paid_date: card.paid_date || new Date().toISOString().slice(0, 10),
      remarks: card.remarks || "",
    });
    setUsageModalOpen(true);
  }

  async function handleSaveUsageOrMonth(e: React.FormEvent) {
    e.preventDefault();
    if (!usageCard) return;
    setError(null);
    setNotice(null);
    const activeMonth = billingMonth || usageCard.billing_month;
    try {
      if (usageMode === "LOG_TX") {
        await addCreditCardTxApi(usageCard.id, {
          billing_month: activeMonth,
          tx_date: txForm.tx_date,
          tx_type: txForm.tx_type,
          amount: Number(txForm.amount || 0),
          use_units: Number(txForm.use_units || 0),
          description: txForm.description.trim() || null,
          reference: txForm.reference.trim() || null,
        });
        setNotice(`Recorded ${txForm.tx_type.toLowerCase()} for ${usageCard.card_label}`);
      } else {
        await upsertCreditCardMonthApi(usageCard.id, {
          billing_month: activeMonth,
          bill_amount: Number(monthForm.bill_amount || 0),
          paid_amount: Number(monthForm.paid_amount || 0),
          use_value: Number(monthForm.use_value || 0),
          is_paid: monthForm.is_paid,
          paid_date: monthForm.is_paid
            ? monthForm.paid_date || new Date().toISOString().slice(0, 10)
            : null,
          remarks: monthForm.remarks.trim() || null,
        });
        setNotice(`Saved ${fmtMonthLabel(activeMonth)} statement for ${usageCard.card_label}`);
      }
      setUsageModalOpen(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save usage/payment");
    }
  }

  async function handleTogglePaid(card: CreditCardItem, targetMonth?: string) {
    setError(null);
    const activeMonth = targetMonth || billingMonth || card.billing_month;
    const nextPaid = !card.is_paid;
    try {
      await upsertCreditCardMonthApi(card.id, {
        billing_month: activeMonth,
        is_paid: nextPaid,
        paid_date: nextPaid ? new Date().toISOString().slice(0, 10) : null,
      });
      setNotice(`${card.card_label} marked as ${nextPaid ? "Paid" : "Unpaid"}`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update payment status");
    }
  }

  async function handleMarkAlertPaid(alert: CreditCardAlertItem) {
    setError(null);
    try {
      await upsertCreditCardMonthApi(alert.card_id, {
        billing_month: alert.billing_month,
        is_paid: true,
        paid_date: new Date().toISOString().slice(0, 10),
      });
      setNotice(`${alert.card_label} (${fmtMonthLabel(alert.billing_month)}) marked Paid`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mark paid");
    }
  }

  async function openHistory(card: CreditCardItem) {
    setHistoryCard(card);
    setHistoryLoading(true);
    try {
      const txs = await listCreditCardTxsApi(card.id);
      setHistoryTxs(txs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load history");
    } finally {
      setHistoryLoading(false);
    }
  }

  async function handleDeleteTx(txId: string) {
    if (!historyCard) return;
    try {
      await deleteCreditCardTxApi(txId);
      const txs = await listCreditCardTxsApi(historyCard.id);
      setHistoryTxs(txs);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete transaction");
    }
  }

  async function handleDeleteCard(card: CreditCardItem) {
    if (!confirm(`Delete card ${card.card_label} and all its history?`)) return;
    try {
      await deleteCreditCardApi(card.id);
      setNotice(`Removed card ${card.card_label}`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete card");
    }
  }

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <p className="text-sm text-slate-500">Checking session...</p>
      </div>
    );
  }

  const summary = board?.summary;
  const activeMonth = billingMonth || board?.billing_month || "";

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Page Header */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Credit Card Manager
            </h1>
            <p className="text-sm text-slate-500">
              Manage card usage, statement bills, monthly bill &amp; payment dates, and 2-day advance reminders.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <FilteredExportButtons
              onExcel={() =>
                downloadManagerExportApi("credit_cards", "excel", {
                  billing_month: activeMonth,
                  search,
                  status_filter: statusFilter,
                })
              }
              onPdf={() =>
                downloadManagerExportApi("credit_cards", "pdf", {
                  billing_month: activeMonth,
                  search,
                  status_filter: statusFilter,
                })
              }
            />
            {isAdmin && (
              <Button onClick={openAddCard} className="bg-blue-600 hover:bg-blue-700">
                <Plus className="mr-1.5 h-4 w-4" />
                Add Card
              </Button>
            )}
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {notice}
          </div>
        )}

        {/* 2-Day Advance Reminders Section */}
        {alerts.length > 0 && (
          <Card className="border-amber-200 bg-gradient-to-br from-amber-50 via-white to-rose-50/70 shadow-sm">
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-100 text-amber-700">
                    <BellRing className="h-4 w-4" />
                  </span>
                  <div>
                    <CardTitle className="text-base text-slate-900">
                      Upcoming Reminders (2 Days Before Bill / Pay Date)
                    </CardTitle>
                    <p className="text-xs text-slate-500">
                      Cards with a bill or payment date in the next 2 days, plus any unpaid overdue bills.
                    </p>
                  </div>
                </div>
                <Badge variant="destructive">
                  {alerts.length} Alert{alerts.length === 1 ? "" : "s"}
                </Badge>
              </div>
            </CardHeader>
            <CardContent>
              <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {alerts.map((al, i) => {
                  const isOverdue = al.severity === "OVERDUE";
                  const isToday = al.severity === "DUE_TODAY";
                  return (
                    <div
                      key={`${al.card_id}-${al.alert_type}-${i}`}
                      className={`flex items-center justify-between gap-3 rounded-xl border bg-white p-3 shadow-xs ${
                        isOverdue
                          ? "border-rose-200"
                          : isToday
                            ? "border-red-200"
                            : "border-amber-200"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-slate-900">{al.card_label}</span>
                          <Badge
                            variant="outline"
                            className={`text-[10px] ${
                              isOverdue
                                ? "border-rose-200 bg-rose-50 text-rose-700"
                                : "border-amber-200 bg-amber-50 text-amber-800"
                            }`}
                          >
                            {al.alert_type === "BILL_DATE"
                              ? al.days_remaining === 0
                                ? "Bill Today"
                                : `Bill in ${al.days_remaining}d`
                              : al.alert_type === "PAY_DATE"
                                ? al.days_remaining === 0
                                  ? "Pay Today"
                                  : `Pay in ${al.days_remaining}d`
                                : `${Math.abs(al.days_remaining)}d Overdue`}
                          </Badge>
                        </div>
                        <p className="mt-1 truncate text-xs text-slate-600">
                          <span className="font-semibold text-slate-900">
                            {al.balance_due > 0
                              ? `Due ₹${al.balance_due.toLocaleString("en-IN")}`
                              : `Bill ₹${al.bill_amount.toLocaleString("en-IN")}`}
                          </span>
                          {" · "}
                          {al.alert_type === "BILL_DATE"
                            ? `Bill ${fmtShortDate(al.target_date)} · Use ${al.use_value}`
                            : `Pay ${fmtShortDate(al.target_date)}`}
                        </p>
                      </div>
                      {isAdmin && al.alert_type !== "BILL_DATE" && !al.is_paid && (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          className="shrink-0 border-emerald-300 bg-emerald-50 text-xs text-emerald-800 hover:bg-emerald-100"
                          onClick={() => handleMarkAlertPaid(al)}
                        >
                          Mark Paid
                        </Button>
                      )}
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Summary KPI Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Card className="border-slate-200 shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                {fmtMonthLabel(activeMonth)} Bill Total
              </CardTitle>
              <CreditCard className="h-4 w-4 text-slate-400" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-slate-900">
                ₹{(summary?.total_bill_amount ?? 0).toLocaleString("en-IN")}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                Across {summary?.card_count ?? 0} cards
              </p>
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-emerald-500 shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">Paid &amp; Cleared</CardTitle>
              <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-emerald-700">
                ₹{(summary?.total_paid_amount ?? 0).toLocaleString("en-IN")}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                {summary?.paid_count ?? 0} cards settled
              </p>
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-rose-500 shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">Balance Due</CardTitle>
              <AlertTriangle className="h-4 w-4 text-rose-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-rose-700">
                ₹{(summary?.total_balance_due ?? 0).toLocaleString("en-IN")}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                {summary?.unpaid_count ?? 0} unpaid statements
              </p>
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-blue-500 shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">Total Credit Use</CardTitle>
              <Wallet className="h-4 w-4 text-blue-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-blue-700">
                {(summary?.total_use_value ?? 0).toLocaleString("en-IN")}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">Monthly usage / swap count</p>
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-amber-500 shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">2-Day Due Watch</CardTitle>
              <Clock className="h-4 w-4 text-amber-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-amber-700">
                {alerts.length}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">Upcoming / overdue items</p>
            </CardContent>
          </Card>
        </div>

        {/* Search, Month Picker, Filter Chips & Layout Switch */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1.5">
              <Calendar className="h-4 w-4 text-slate-400" />
              <select
                aria-label="Statement Month"
                value={activeMonth}
                onChange={(e) => setBillingMonth(e.target.value)}
                className="h-9 rounded-lg border border-slate-200 bg-slate-50 px-3 text-sm font-medium text-slate-800"
              >
                {monthsList.map((m) => (
                  <option key={m} value={m}>
                    {fmtMonthLabel(m)}
                  </option>
                ))}
              </select>
            </div>

            <div className="relative w-64">
              <Search className="pointer-events-none absolute top-2.5 left-2.5 h-4 w-4 text-slate-400" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search bank, card, holder..."
                className="h-9 pl-8"
              />
            </div>

            <div className="flex flex-wrap items-center gap-1">
              {(
                [
                  ["ALL", "All"],
                  ["ALERT_2D", "Due Soon (2d)"],
                  ["UNPAID", "Unpaid"],
                  ["PAID", "Paid"],
                  ["FLAGGED", "Priority"],
                ] as const
              ).map(([val, label]) => (
                <Button
                  key={val}
                  type="button"
                  size="sm"
                  variant={statusFilter === val ? "default" : "ghost"}
                  onClick={() => setStatusFilter(val)}
                  className={
                    statusFilter === val
                      ? "h-8 bg-slate-900 text-xs text-white"
                      : "h-8 text-xs text-slate-600"
                  }
                >
                  {label}
                </Button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5">
            <Button
              type="button"
              size="sm"
              variant={viewMode === "CARDS" ? "default" : "ghost"}
              onClick={() => setViewMode("CARDS")}
              className={`h-7 px-2.5 text-xs ${
                viewMode === "CARDS" ? "bg-white text-slate-900 shadow-xs hover:bg-white" : "text-slate-600"
              }`}
            >
              <LayoutGrid className="mr-1 h-3.5 w-3.5" />
              Cards
            </Button>
            <Button
              type="button"
              size="sm"
              variant={viewMode === "LIST" ? "default" : "ghost"}
              onClick={() => setViewMode("LIST")}
              className={`h-7 px-2.5 text-xs ${
                viewMode === "LIST" ? "bg-white text-slate-900 shadow-xs hover:bg-white" : "text-slate-600"
              }`}
            >
              <List className="mr-1 h-3.5 w-3.5" />
              List
            </Button>
          </div>
        </div>

        {/* Main Content: Friendly Card Grid OR Clean Table List */}
        {(board?.items ?? []).length === 0 ? (
          <Card className="border-dashed">
            <CardContent className="py-12 text-center text-sm text-slate-500">
              {busy
                ? "Loading credit cards..."
                : "No credit cards match your current search or filter."}
            </CardContent>
          </Card>
        ) : viewMode === "CARDS" ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {(board?.items ?? []).map((card) => {
              const accent = bankAccentClasses(card.bank_name);
              const hasAlert = card.bill_alert_soon || card.pay_alert_soon || card.is_overdue;
              return (
                <Card
                  key={card.id}
                  className={`relative overflow-hidden transition-shadow hover:shadow-md ${
                    hasAlert ? "border-amber-300 ring-1 ring-amber-200/70" : "border-slate-200"
                  }`}
                >
                  {/* Top thin bank color strip */}
                  <div className={`h-1.5 w-full ${accent.strip}`} />

                  <CardContent className="space-y-4 p-4">
                    {/* Card Header */}
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold ${accent.pill}`}
                          >
                            {card.bank_name}
                          </span>
                          <span className="font-mono text-xs text-slate-500">
                            •••• {card.last4}
                          </span>
                          {card.is_flagged && (
                            <span
                              title="Priority / Flagged"
                              className="inline-flex items-center rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-medium text-rose-700"
                            >
                              <Flag className="mr-0.5 h-2.5 w-2.5" />
                              Priority
                            </span>
                          )}
                        </div>
                        <h3 className="mt-1.5 text-lg font-bold tracking-tight text-slate-900">
                          {card.card_label}
                        </h3>
                        <p className="text-xs text-slate-500">
                          Holder: <span className="font-medium text-slate-700">{card.holder_name}</span>
                          {card.cycle_tag ? ` · ${card.cycle_tag}` : ""}
                        </p>
                      </div>

                      <div className="flex flex-col items-end gap-1">
                        {card.bill_status === "PAID" ? (
                          <Badge className="bg-emerald-600 text-white">Paid</Badge>
                        ) : card.bill_status === "PARTIAL" ? (
                          <Badge className="bg-amber-500 text-white">Partial</Badge>
                        ) : card.bill_status === "PENDING" ? (
                          <Badge variant="destructive">Unpaid</Badge>
                        ) : (
                          <Badge variant="outline" className="text-slate-600">
                            No Bill
                          </Badge>
                        )}
                        {!card.is_active && (
                          <Badge variant="outline" className="text-[10px] text-slate-500">
                            Paused
                          </Badge>
                        )}
                      </div>
                    </div>

                    {/* Bill Date & Pay Date Schedule Pills */}
                    <div className="grid grid-cols-2 gap-2.5">
                      <div
                        className={`rounded-xl border p-2.5 ${
                          card.bill_alert_soon
                            ? "border-amber-300 bg-amber-50/80"
                            : "border-slate-100 bg-slate-50/80"
                        }`}
                      >
                        <div className="flex items-center justify-between text-[11px] text-slate-500">
                          <span>Bill Date ({ordinalDay(card.bill_day)})</span>
                          {card.bill_alert_soon && (
                            <span className="font-semibold text-amber-800">
                              {card.days_to_bill === 0 ? "Today" : `${card.days_to_bill}d`}
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 text-sm font-semibold text-slate-900">
                          {fmtShortDate(card.next_bill_date)}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {card.days_to_bill === 0
                            ? "Generates today"
                            : `In ${card.days_to_bill} days`}
                        </div>
                      </div>

                      <div
                        className={`rounded-xl border p-2.5 ${
                          card.is_overdue
                            ? "border-rose-300 bg-rose-50/80"
                            : card.pay_alert_soon
                              ? "border-amber-300 bg-amber-50/80"
                              : "border-slate-100 bg-slate-50/80"
                        }`}
                      >
                        <div className="flex items-center justify-between text-[11px] text-slate-500">
                          <span>Pay Due ({ordinalDay(card.pay_day)})</span>
                          {(card.pay_alert_soon || card.is_overdue) && (
                            <span className="font-semibold text-rose-700">
                              {card.is_overdue
                                ? "Overdue"
                                : card.days_to_pay === 0
                                  ? "Today"
                                  : `${card.days_to_pay}d`}
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 text-sm font-semibold text-slate-900">
                          {fmtShortDate(card.next_pay_date)}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {card.is_overdue
                            ? "Payment pending"
                            : card.days_to_pay === 0
                              ? "Due today"
                              : `In ${card.days_to_pay} days`}
                        </div>
                      </div>
                    </div>

                    {/* Financials Row */}
                    <div className="grid grid-cols-3 divide-x divide-slate-100 rounded-xl border border-slate-100 bg-white py-2.5 text-center">
                      <div className="px-2">
                        <p className="text-[11px] text-slate-500">Month Bill</p>
                        <p className="mt-0.5 text-sm font-bold tabular-nums text-slate-900">
                          ₹{card.bill_amount.toLocaleString("en-IN")}
                        </p>
                      </div>
                      <div className="px-2">
                        <p className="text-[11px] text-slate-500">
                          {card.balance_due > 0 ? "Due" : "Paid"}
                        </p>
                        <p
                          className={`mt-0.5 text-sm font-bold tabular-nums ${
                            card.balance_due > 0 ? "text-rose-600" : "text-emerald-600"
                          }`}
                        >
                          ₹
                          {(card.balance_due > 0
                            ? card.balance_due
                            : card.paid_amount
                          ).toLocaleString("en-IN")}
                        </p>
                      </div>
                      <div className="px-2">
                        <p className="text-[11px] text-slate-500">Credit Use</p>
                        <p className="mt-0.5 text-sm font-bold tabular-nums text-blue-700">
                          {card.use_value}
                          {card.default_swap_limit > 0 ? ` / ${card.default_swap_limit}` : ""}
                        </p>
                      </div>
                    </div>

                    {/* Action Bar */}
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isAdmin && (
                          <>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              className="h-8 text-xs"
                              onClick={() => openUsageModal(card, "LOG_TX", "USE")}
                            >
                              <Plus className="mr-1 h-3.5 w-3.5" />
                              Log Use
                            </Button>
                            {card.is_paid ? (
                              <Button
                                type="button"
                                size="sm"
                                variant="ghost"
                                className="h-8 text-xs text-slate-600"
                                onClick={() => handleTogglePaid(card)}
                              >
                                Reopen
                              </Button>
                            ) : (
                              <Button
                                type="button"
                                size="sm"
                                className="h-8 bg-emerald-600 text-xs text-white hover:bg-emerald-700"
                                onClick={() =>
                                  card.balance_due > 0
                                    ? openUsageModal(card, "LOG_TX", "PAYMENT")
                                    : handleTogglePaid(card)
                                }
                              >
                                <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                                Pay / Clear
                              </Button>
                            )}
                          </>
                        )}
                      </div>

                      <div className="flex items-center gap-0.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="h-8 w-8 p-0 text-slate-500"
                          onClick={() => openHistory(card)}
                          title="Usage & Payment History"
                        >
                          <History className="h-4 w-4" />
                        </Button>
                        {isAdmin && (
                          <>
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              className="h-8 w-8 p-0 text-slate-500"
                              onClick={() => openEditCard(card)}
                              title="Edit Card & Dates"
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              className="h-8 w-8 p-0 text-rose-500 hover:text-rose-700"
                              onClick={() => handleDeleteCard(card)}
                              title="Delete Card"
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </>
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        ) : (
          <Card className="border-slate-200 shadow-xs">
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow className="bg-slate-50/80">
                      <TableHead>Card</TableHead>
                      <TableHead>Holder</TableHead>
                      <TableHead>Bill Date</TableHead>
                      <TableHead>Pay Due Date</TableHead>
                      <TableHead className="text-right">Bill (₹)</TableHead>
                      <TableHead className="text-right">Balance Due (₹)</TableHead>
                      <TableHead className="text-right">Credit Use</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(board?.items ?? []).map((card) => (
                      <TableRow key={card.id}>
                        <TableCell>
                          <div className="font-semibold text-slate-900">{card.card_label}</div>
                          <div className="text-xs text-slate-500">
                            {card.bank_name} · •••• {card.last4}
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="text-sm text-slate-800">{card.holder_name}</div>
                          {card.cycle_tag && (
                            <span className="text-xs text-slate-500">{card.cycle_tag}</span>
                          )}
                        </TableCell>
                        <TableCell>
                          <div className="text-sm text-slate-800">
                            {fmtShortDate(card.next_bill_date)} ({ordinalDay(card.bill_day)})
                          </div>
                          <span
                            className={`text-xs ${
                              card.bill_alert_soon ? "font-semibold text-amber-700" : "text-slate-500"
                            }`}
                          >
                            {card.days_to_bill === 0 ? "Today" : `In ${card.days_to_bill}d`}
                          </span>
                        </TableCell>
                        <TableCell>
                          <div className="text-sm text-slate-800">
                            {fmtShortDate(card.next_pay_date)} ({ordinalDay(card.pay_day)})
                          </div>
                          <span
                            className={`text-xs ${
                              card.is_overdue
                                ? "font-semibold text-rose-700"
                                : card.pay_alert_soon
                                  ? "font-semibold text-amber-700"
                                  : "text-slate-500"
                            }`}
                          >
                            {card.is_overdue
                              ? "Overdue"
                              : card.days_to_pay === 0
                                ? "Due Today"
                                : `In ${card.days_to_pay}d`}
                          </span>
                        </TableCell>
                        <TableCell className="text-right font-semibold tabular-nums">
                          ₹{card.bill_amount.toLocaleString("en-IN")}
                        </TableCell>
                        <TableCell
                          className={`text-right font-semibold tabular-nums ${
                            card.balance_due > 0 ? "text-rose-600" : "text-emerald-600"
                          }`}
                        >
                          ₹{card.balance_due.toLocaleString("en-IN")}
                        </TableCell>
                        <TableCell className="text-right font-semibold tabular-nums text-blue-700">
                          {card.use_value}
                        </TableCell>
                        <TableCell>
                          {card.bill_status === "PAID" ? (
                            <Badge className="bg-emerald-600 text-white">Paid</Badge>
                          ) : card.bill_status === "PARTIAL" ? (
                            <Badge className="bg-amber-500 text-white">Partial</Badge>
                          ) : card.bill_status === "PENDING" ? (
                            <Badge variant="destructive">Unpaid</Badge>
                          ) : (
                            <Badge variant="outline">No Bill</Badge>
                          )}
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex justify-end gap-1">
                            {isAdmin && (
                              <>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() => openUsageModal(card, "LOG_TX", "USE")}
                                  title="Log Use / Payment"
                                >
                                  <Wallet className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant={card.is_paid ? "outline" : "default"}
                                  className={
                                    !card.is_paid
                                      ? "bg-emerald-600 text-white hover:bg-emerald-700"
                                      : undefined
                                  }
                                  onClick={() => handleTogglePaid(card)}
                                >
                                  {card.is_paid ? "Reopen" : "Pay"}
                                </Button>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => openEditCard(card)}
                                  title="Edit Card"
                                >
                                  <Pencil className="h-3.5 w-3.5" />
                                </Button>
                              </>
                            )}
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              onClick={() => openHistory(card)}
                              title="History"
                            >
                              <History className="h-3.5 w-3.5" />
                            </Button>
                            {isAdmin && (
                              <Button
                                type="button"
                                size="sm"
                                variant="ghost"
                                className="text-rose-600 hover:text-rose-700"
                                onClick={() => handleDeleteCard(card)}
                                title="Delete Card"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            )}
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Add / Edit Credit Card Modal */}
      <Dialog open={cardModalOpen} onOpenChange={setCardModalOpen}>
        <DialogContent className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>
              {editingCard ? `Edit ${editingCard.card_label}` : "Add New Credit Card"}
            </DialogTitle>
            <DialogDescription>
              Set cardholder details and monthly recurring Bill Generation Day &amp; Payment Due Day.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSaveCard} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <Label>Card Nickname / Label</Label>
                <Input
                  required
                  value={cardForm.card_label}
                  onChange={(e) => setCardForm({ ...cardForm, card_label: e.target.value })}
                  placeholder="e.g. HDFC4853"
                />
              </div>
              <div>
                <Label>Bank Name</Label>
                <Input
                  required
                  value={cardForm.bank_name}
                  onChange={(e) => setCardForm({ ...cardForm, bank_name: e.target.value })}
                  placeholder="e.g. HDFC, SBI, ICICI"
                />
              </div>
              <div>
                <Label>Last 4 Digits</Label>
                <Input
                  required
                  value={cardForm.last4}
                  onChange={(e) => setCardForm({ ...cardForm, last4: e.target.value })}
                  placeholder="4853"
                />
              </div>
              <div>
                <Label>Card Holder</Label>
                <Input
                  required
                  value={cardForm.holder_name}
                  onChange={(e) => setCardForm({ ...cardForm, holder_name: e.target.value })}
                />
              </div>
              <div>
                <Label>Monthly Bill Day (1-31)</Label>
                <Input
                  type="number"
                  min={1}
                  max={31}
                  required
                  value={cardForm.bill_day}
                  onChange={(e) => setCardForm({ ...cardForm, bill_day: e.target.value })}
                />
              </div>
              <div>
                <Label>Monthly Pay Due Day (1-31)</Label>
                <Input
                  type="number"
                  min={1}
                  max={31}
                  required
                  value={cardForm.pay_day}
                  onChange={(e) => setCardForm({ ...cardForm, pay_day: e.target.value })}
                />
              </div>
              <div>
                <Label>Schedule / Group Tag (optional)</Label>
                <Input
                  value={cardForm.cycle_tag}
                  onChange={(e) => setCardForm({ ...cardForm, cycle_tag: e.target.value })}
                  placeholder="e.g. Swap=50 or Fuel Card"
                />
              </div>
              <div>
                <Label>Sort Order</Label>
                <Input
                  type="number"
                  value={cardForm.display_order}
                  onChange={(e) => setCardForm({ ...cardForm, display_order: e.target.value })}
                />
              </div>
              <div>
                <Label>Credit Limit (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={cardForm.credit_limit}
                  onChange={(e) => setCardForm({ ...cardForm, credit_limit: e.target.value })}
                />
              </div>
              <div>
                <Label>Usage / Swap Target</Label>
                <Input
                  type="number"
                  min={0}
                  value={cardForm.default_swap_limit}
                  onChange={(e) =>
                    setCardForm({ ...cardForm, default_swap_limit: e.target.value })
                  }
                />
              </div>
              {!editingCard && (
                <>
                  <div>
                    <Label>Current Month Bill (₹)</Label>
                    <Input
                      type="number"
                      min={0}
                      value={cardForm.initial_bill_amount}
                      onChange={(e) =>
                        setCardForm({ ...cardForm, initial_bill_amount: e.target.value })
                      }
                    />
                  </div>
                  <div>
                    <Label>Current Month Use</Label>
                    <Input
                      type="number"
                      min={0}
                      step="0.01"
                      value={cardForm.initial_use_value}
                      onChange={(e) =>
                        setCardForm({ ...cardForm, initial_use_value: e.target.value })
                      }
                    />
                  </div>
                </>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-6">
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={cardForm.is_flagged}
                  onChange={(e) => setCardForm({ ...cardForm, is_flagged: e.target.checked })}
                />
                <span>Mark as Priority Card</span>
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={cardForm.is_active}
                  onChange={(e) => setCardForm({ ...cardForm, is_active: e.target.checked })}
                />
                <span>Active (enable 2-day dashboard reminders)</span>
              </label>
            </div>

            <div>
              <Label>Notes</Label>
              <Input
                value={cardForm.notes}
                onChange={(e) => setCardForm({ ...cardForm, notes: e.target.value })}
                placeholder="Optional card notes..."
              />
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setCardModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" className="bg-blue-600 hover:bg-blue-700">
                Save Card
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Log Use / Payment OR Edit Month Bill Modal */}
      <Dialog open={usageModalOpen} onOpenChange={setUsageModalOpen}>
        <DialogContent className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>
              {usageCard?.card_label} — {fmtMonthLabel(activeMonth)}
            </DialogTitle>
            <DialogDescription>
              Next Bill: {usageCard ? fmtShortDate(usageCard.next_bill_date) : ""} · Next Pay Due:{" "}
              {usageCard ? fmtShortDate(usageCard.next_pay_date) : ""}
            </DialogDescription>
          </DialogHeader>

          <div className="flex gap-2 border-b pb-2">
            <Button
              type="button"
              size="sm"
              variant={usageMode === "LOG_TX" ? "default" : "outline"}
              onClick={() => setUsageMode("LOG_TX")}
            >
              Add Transaction (Use / Payment)
            </Button>
            <Button
              type="button"
              size="sm"
              variant={usageMode === "EDIT_MONTH" ? "default" : "outline"}
              onClick={() => setUsageMode("EDIT_MONTH")}
            >
              Edit Month Totals Directly
            </Button>
          </div>

          <form onSubmit={handleSaveUsageOrMonth} className="space-y-4">
            {usageMode === "LOG_TX" ? (
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <Label>Action</Label>
                  <select
                    value={txForm.tx_type}
                    onChange={(e) =>
                      setTxForm({ ...txForm, tx_type: e.target.value as CreditCardTxType })
                    }
                    className="h-9 w-full rounded-md border border-slate-200 bg-white px-2.5 text-sm"
                  >
                    <option value="USE">Record Credit Use / Swipe</option>
                    <option value="PAYMENT">Record Bill Payment</option>
                    <option value="BILL_ADJUST">Adjust Statement Bill</option>
                  </select>
                </div>
                <div>
                  <Label>Date</Label>
                  <Input
                    type="date"
                    required
                    value={txForm.tx_date}
                    onChange={(e) => setTxForm({ ...txForm, tx_date: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Amount (₹)</Label>
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    value={txForm.amount}
                    onChange={(e) => setTxForm({ ...txForm, amount: e.target.value })}
                    placeholder="e.g. 25000"
                  />
                </div>
                <div>
                  <Label>Usage / Swap Count</Label>
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    value={txForm.use_units}
                    onChange={(e) => setTxForm({ ...txForm, use_units: e.target.value })}
                    placeholder="e.g. 25 or 50"
                  />
                </div>
                <div className="sm:col-span-2">
                  <Label>Description</Label>
                  <Input
                    value={txForm.description}
                    onChange={(e) => setTxForm({ ...txForm, description: e.target.value })}
                    placeholder="Fuel pump swipe, FASTag recharge, NEFT payment..."
                  />
                </div>
                <div className="sm:col-span-2">
                  <Label>Reference ID (optional)</Label>
                  <Input
                    value={txForm.reference}
                    onChange={(e) => setTxForm({ ...txForm, reference: e.target.value })}
                  />
                </div>
              </div>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <Label>Statement Bill Amount (₹)</Label>
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    required
                    value={monthForm.bill_amount}
                    onChange={(e) => setMonthForm({ ...monthForm, bill_amount: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Amount Paid (₹)</Label>
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    required
                    value={monthForm.paid_amount}
                    onChange={(e) => setMonthForm({ ...monthForm, paid_amount: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Credit Use / Swap Value</Label>
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    required
                    value={monthForm.use_value}
                    onChange={(e) => setMonthForm({ ...monthForm, use_value: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Payment Date</Label>
                  <Input
                    type="date"
                    value={monthForm.paid_date}
                    onChange={(e) => setMonthForm({ ...monthForm, paid_date: e.target.value })}
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="flex items-center gap-2 text-sm font-medium">
                    <input
                      type="checkbox"
                      checked={monthForm.is_paid}
                      onChange={(e) =>
                        setMonthForm({
                          ...monthForm,
                          is_paid: e.target.checked,
                          paid_amount: e.target.checked
                            ? monthForm.bill_amount
                            : monthForm.paid_amount,
                        })
                      }
                    />
                    <span>Mark Statement Paid (clears due alert for this cycle)</span>
                  </label>
                </div>
                <div className="sm:col-span-2">
                  <Label>Remarks</Label>
                  <Input
                    value={monthForm.remarks}
                    onChange={(e) => setMonthForm({ ...monthForm, remarks: e.target.value })}
                  />
                </div>
              </div>
            )}

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setUsageModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" className="bg-blue-600 hover:bg-blue-700">
                Save Changes
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Card Usage & Payment History Modal */}
      <Dialog open={!!historyCard} onOpenChange={(o) => !o && setHistoryCard(null)}>
        <DialogContent className="sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>
              <CalendarClock className="mr-1.5 inline h-4 w-4 text-blue-600" />
              {historyCard?.card_label} — Transaction History
            </DialogTitle>
            <DialogDescription>
              Recorded credit uses, swaps, and bill payments (latest first).
            </DialogDescription>
          </DialogHeader>
          <div className="max-h-96 overflow-y-auto">
            {historyLoading ? (
              <p className="py-6 text-center text-sm text-slate-500">Loading history...</p>
            ) : historyTxs.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-500">
                No transactions logged yet. Click &quot;Log Use&quot; on any card to start tracking entries.
              </p>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Month</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead className="text-right">Amount (₹)</TableHead>
                    <TableHead className="text-right">Use Units</TableHead>
                    <TableHead>Description</TableHead>
                    {isAdmin && <TableHead className="text-right">Delete</TableHead>}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {historyTxs.map((tx) => (
                    <TableRow key={tx.id}>
                      <TableCell className="text-xs">{tx.tx_date}</TableCell>
                      <TableCell className="text-xs">{fmtMonthLabel(tx.billing_month)}</TableCell>
                      <TableCell>
                        <Badge
                          variant={tx.tx_type === "PAYMENT" ? "default" : "secondary"}
                          className={
                            tx.tx_type === "PAYMENT"
                              ? "bg-emerald-600 text-white"
                              : "bg-blue-100 text-blue-900"
                          }
                        >
                          {tx.tx_type}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        ₹{tx.amount.toLocaleString("en-IN")}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{tx.use_units}</TableCell>
                      <TableCell className="text-xs text-slate-600">
                        {tx.description || tx.reference || "-"}
                      </TableCell>
                      {isAdmin && (
                        <TableCell className="text-right">
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            className="text-rose-600"
                            onClick={() => handleDeleteTx(tx.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </TableCell>
                      )}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setHistoryCard(null)}>
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
