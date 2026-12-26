"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Plus,
  Search,
  CheckCircle2,
  Wallet,
  FileText,
  IndianRupee,
  Pencil,
  Download,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { FilteredExportButtons } from "@/components/export-buttons";
import { SuggestionInput } from "@/components/suggestion-input";
import {
  PartyAutoInfo,
  toPartyOptions,
  toVehicleOptions,
  VehicleAutoInfo,
} from "@/components/master-badges";
import {
  addAdvanceTrancheApi,
  AdvanceMode,
  BrokerageSummaryTotals,
  BrokerageTrip,
  createBrokerageTripApi,
  createSettlementBatchApi,
  downloadManagerExportApi,
  downloadProtectedFile,
  listBrokerageTripsApi,
  listPartiesApi,
  listRoutesApi,
  listSettlementBatchesApi,
  listVehiclesApi,
  openProtectedPdf,
  Party,
  PodStatus,
  RouteItem,
  SettlementBatch,
  SettlementSide,
  updateBrokerageTripApi,
  updatePodApi,
  Vehicle,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

const EMPTY_SUMMARY: BrokerageSummaryTotals = {
  trip_count: 0,
  party: {
    fair: 0,
    mamul: 0,
    advance: 0,
    balance: 0,
    hammali_tds: 0,
    net_amount: 0,
    bal_pay: 0,
    gap: 0,
    pod_pending_count: 0,
    pod_submitted_count: 0,
  },
  operator: {
    fair: 0,
    mamul: 0,
    advance: 0,
    balance: 0,
    hammali_tds: 0,
    net_amount: 0,
    bal_pay: 0,
    gap: 0,
    pod_pending_count: 0,
    pod_submitted_count: 0,
  },
  freight_diff: 0,
  mamul_diff: 0,
  gross_margin: 0,
};

function fmtINR(n: number) {
  return `₹${n.toLocaleString("en-IN")}`;
}

export default function BrokeragePage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const canWrite = Boolean(user && user.role !== "viewer");

  const [fy, setFy] = useState("2026-27");
  const [search, setSearch] = useState("");
  const [podFilter, setPodFilter] = useState("ALL");
  const [pendingOnly, setPendingOnly] = useState(false);

  const [trips, setTrips] = useState<BrokerageTrip[]>([]);
  const [summary, setSummary] = useState<BrokerageSummaryTotals>(EMPTY_SUMMARY);
  const [batches, setBatches] = useState<SettlementBatch[]>([]);

  const [transporters, setTransporters] = useState<Party[]>([]);
  const [operators, setOperators] = useState<Party[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [routes, setRoutes] = useState<RouteItem[]>([]);

  const [selectedPartyIds, setSelectedPartyIds] = useState<string[]>([]);
  const [selectedOpIds, setSelectedOpIds] = useState<string[]>([]);

  // Trip Create / Edit Dialog
  const [tripDialog, setTripDialog] = useState(false);
  const [editingTrip, setEditingTrip] = useState<BrokerageTrip | null>(null);
  const [tripForm, setTripForm] = useState({
    trip_date: "",
    vehicle_no: "",
    from_location: "",
    to_location: "",
    transporter_name: "",
    operator_name: "",
    party_fair: "",
    party_mamul: "300",
    party_adv: "0",
    party_adv_date: "",
    party_hammali: "0",
    party_pod: "Pending" as PodStatus,
    op_fair: "",
    op_mamul: "1300",
    op_adv: "0",
    op_adv_date: "",
    op_hammali: "0",
    op_pod: "Pending" as PodStatus,
  });

  // Add Advance Dialog
  const [advDialog, setAdvDialog] = useState<{
    open: boolean;
    trip: BrokerageTrip | null;
    side: "PARTY" | "OPERATOR";
  }>({ open: false, trip: null, side: "OPERATOR" });
  const [advForm, setAdvForm] = useState({
    amount: "",
    pay_date: "",
    mode: "BANK" as AdvanceMode,
    reference: "",
    notes: "",
  });

  // POD Dialog
  const [podDialog, setPodDialog] = useState<{
    open: boolean;
    trip: BrokerageTrip | null;
    side: "PARTY" | "OPERATOR";
  }>({ open: false, trip: null, side: "PARTY" });
  const [podForm, setPodForm] = useState<{
    pod_status: PodStatus;
    pod_date: string;
  }>({ pod_status: "Submitted", pod_date: "" });

  // Batch Settlement Dialog
  const [batchDialog, setBatchDialog] = useState<{
    open: boolean;
    side: SettlementSide;
    ids: string[];
  }>({ open: false, side: "PARTY_RECEIVABLE", ids: [] });
  const [batchForm, setBatchForm] = useState({
    settlement_date: "",
    total_paid_received: "",
    remarks: "Nil",
    notes: "",
  });

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  const reloadAll = useCallback(async () => {
    if (!user) return;
    const [tripRes, batchRes] = await Promise.all([
      listBrokerageTripsApi({
        financial_year: fy,
        search,
        party_pod_status: podFilter !== "ALL" ? podFilter : undefined,
        party_pending_only: pendingOnly,
      }),
      listSettlementBatchesApi(),
    ]);
    setTrips(tripRes.items);
    setSummary(tripRes.summary);
    setBatches(batchRes);
  }, [user, fy, search, podFilter, pendingOnly]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      listBrokerageTripsApi({
        financial_year: fy,
        search,
        party_pod_status: podFilter !== "ALL" ? podFilter : undefined,
        party_pending_only: pendingOnly,
      }),
      listSettlementBatchesApi(),
    ])
      .then(([tripRes, batchRes]) => {
        if (!active) return;
        setTrips(tripRes.items);
        setSummary(tripRes.summary);
        setBatches(batchRes);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, fy, search, podFilter, pendingOnly]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      listPartiesApi({ party_type: "TRANSPORTER" }),
      listPartiesApi({ party_type: "OPERATOR" }),
      listVehiclesApi(),
      listRoutesApi(),
    ])
      .then(([tr, op, vh, rt]) => {
        if (!active) return;
        setTransporters(tr);
        setOperators(op);
        setVehicles(vh);
        setRoutes(rt);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  function openNewTrip() {
    setEditingTrip(null);
    setTripForm({
      trip_date: new Date().toISOString().slice(0, 10),
      vehicle_no: "",
      from_location: "",
      to_location: "",
      transporter_name: transporters[0]?.name || "",
      operator_name: operators[0]?.name || "",
      party_fair: "",
      party_mamul: String(transporters[0]?.default_mamul ?? 300),
      party_adv: "0",
      party_adv_date: "",
      party_hammali: "0",
      party_pod: "Pending",
      op_fair: "",
      op_mamul: String(operators[0]?.default_mamul ?? 1300),
      op_adv: "0",
      op_adv_date: "",
      op_hammali: "0",
      op_pod: "Pending",
    });
    setFormError(null);
    setTripDialog(true);
  }

  function openEditTrip(t: BrokerageTrip) {
    setEditingTrip(t);
    setTripForm({
      trip_date: t.trip_date,
      vehicle_no: t.vehicle_no,
      from_location: t.from_location,
      to_location: t.to_location,
      transporter_name: t.transporter_name,
      operator_name: t.operator_name,
      party_fair: String(t.party_billing.fair),
      party_mamul: String(t.party_billing.mamul),
      party_adv: String(t.party_billing.advance_total),
      party_adv_date: t.party_billing.adv_pay_date || "",
      party_hammali: String(t.party_billing.hammali_tds),
      party_pod: t.party_billing.pod_status,
      op_fair: String(t.operator_payable.fair),
      op_mamul: String(t.operator_payable.mamul),
      op_adv: String(t.operator_payable.advance_total),
      op_adv_date: t.operator_payable.adv_pay_date || "",
      op_hammali: String(t.operator_payable.hammali_tds),
      op_pod: t.operator_payable.pod_status,
    });
    setFormError(null);
    setTripDialog(true);
  }

  async function handleSaveTrip(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const partyAdvAmt = Number(tripForm.party_adv || 0);
      const opAdvAmt = Number(tripForm.op_adv || 0);

      const partyTranches = editingTrip
        ? editingTrip.party_billing.advance_tranches
        : partyAdvAmt > 0
        ? [
            {
              amount: partyAdvAmt,
              pay_date: tripForm.party_adv_date || tripForm.trip_date,
              mode: "BANK" as AdvanceMode,
            },
          ]
        : [];
      const opTranches = editingTrip
        ? editingTrip.operator_payable.advance_tranches
        : opAdvAmt > 0
        ? [
            {
              amount: opAdvAmt,
              pay_date: tripForm.op_adv_date || tripForm.trip_date,
              mode: "BANK" as AdvanceMode,
            },
          ]
        : [];

      const payload = {
        financial_year: fy === "ALL" ? "2026-27" : fy,
        trip_date: tripForm.trip_date,
        vehicle_no: tripForm.vehicle_no,
        from_location: tripForm.from_location,
        to_location: tripForm.to_location,
        transporter_name: tripForm.transporter_name,
        operator_name: tripForm.operator_name,
        party_billing: {
          fair: Number(tripForm.party_fair),
          mamul: Number(tripForm.party_mamul || 0),
          advance_tranches: partyTranches,
          adv_pay_date: tripForm.party_adv_date || null,
          hammali_tds: Number(tripForm.party_hammali || 0),
          pod_status: tripForm.party_pod,
          pod_date: editingTrip?.party_billing.pod_date || null,
          bal_pay: editingTrip?.party_billing.bal_pay || 0,
          bal_pay_date: editingTrip?.party_billing.bal_pay_date || null,
          remarks: editingTrip?.party_billing.remarks || null,
          difference_note: editingTrip?.party_billing.difference_note || null,
        },
        operator_payable: {
          fair: Number(tripForm.op_fair || tripForm.party_fair),
          mamul: Number(tripForm.op_mamul || 0),
          advance_tranches: opTranches,
          adv_pay_date: tripForm.op_adv_date || null,
          hammali_tds: Number(tripForm.op_hammali || 0),
          pod_status: tripForm.op_pod,
          pod_date: editingTrip?.operator_payable.pod_date || null,
          bal_pay: editingTrip?.operator_payable.bal_pay || 0,
          bal_pay_date: editingTrip?.operator_payable.bal_pay_date || null,
          remarks: editingTrip?.operator_payable.remarks || null,
          difference_note: editingTrip?.operator_payable.difference_note || null,
        },
      };

      if (editingTrip) {
        await updateBrokerageTripApi(editingTrip.id, payload);
      } else {
        await createBrokerageTripApi(payload);
      }
      setTripDialog(false);
      await reloadAll();
      Promise.all([
        listPartiesApi({ party_type: "TRANSPORTER" }),
        listPartiesApi({ party_type: "OPERATOR" }),
        listVehiclesApi(),
      ])
        .then(([tr, op, vh]) => {
          setTransporters(tr);
          setOperators(op);
          setVehicles(vh);
        })
        .catch(() => {});
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save trip");
    } finally {
      setSaving(false);
    }
  }

  async function handleAddAdvance(e: React.FormEvent) {
    e.preventDefault();
    if (!advDialog.trip) return;
    setSaving(true);
    setFormError(null);
    try {
      await addAdvanceTrancheApi(advDialog.trip.id, {
        side: advDialog.side,
        amount: Number(advForm.amount),
        pay_date: advForm.pay_date || null,
        mode: advForm.mode,
        reference: advForm.reference || null,
        notes: advForm.notes || null,
      });
      setAdvDialog({ open: false, trip: null, side: "OPERATOR" });
      await reloadAll();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to add advance");
    } finally {
      setSaving(false);
    }
  }

  async function handleUpdatePod(e: React.FormEvent) {
    e.preventDefault();
    if (!podDialog.trip) return;
    setSaving(true);
    setFormError(null);
    try {
      await updatePodApi(podDialog.trip.id, {
        side: podDialog.side,
        pod_status: podForm.pod_status,
        pod_date: podForm.pod_status === "Submitted" ? podForm.pod_date : null,
      });
      setPodDialog({ open: false, trip: null, side: "PARTY" });
      await reloadAll();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to update POD");
    } finally {
      setSaving(false);
    }
  }

  function openBatchSettlement(side: SettlementSide, ids: string[]) {
    const selected = trips.filter((t) => ids.includes(t.id));
    const expected = selected.reduce(
      (acc, t) =>
        acc +
        (side === "PARTY_RECEIVABLE"
          ? t.party_billing.gap
          : t.operator_payable.gap),
      0
    );
    setBatchForm({
      settlement_date: new Date().toISOString().slice(0, 10),
      total_paid_received: String(expected),
      remarks: "Nil",
      notes: "",
    });
    setFormError(null);
    setBatchDialog({ open: true, side, ids });
  }

  async function handleBatchSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      await createSettlementBatchApi({
        side: batchDialog.side,
        settlement_date: batchForm.settlement_date,
        total_paid_received: Number(batchForm.total_paid_received),
        trip_ids: batchDialog.ids,
        remarks: batchForm.remarks || null,
        notes: batchForm.notes || null,
      });
      setBatchDialog({ open: false, side: "PARTY_RECEIVABLE", ids: [] });
      setSelectedPartyIds([]);
      setSelectedOpIds([]);
      await reloadAll();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Settlement failed");
    } finally {
      setSaving(false);
    }
  }

  if (loading || !user) return null;

  const toggleSelect = (
    id: string,
    list: string[],
    setter: React.Dispatch<React.SetStateAction<string[]>>
  ) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const matchedVehicle = vehicles.find(
    (v) => v.vehicle_no === tripForm.vehicle_no.trim().toUpperCase()
  );
  const matchedTransporter = transporters.find(
    (p) => p.name.toLowerCase() === tripForm.transporter_name.trim().toLowerCase()
  );
  const matchedOperator = operators.find(
    (p) => p.name.toLowerCase() === tripForm.operator_name.trim().toLowerCase()
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Brokerage Operations (#OP &amp; $SP)
            </h1>
            <p className="text-sm text-slate-500">
              Unified market trips with dual-sided billing, multi-tranche advances,
              POD tracking, batch settlements, and Net Brokerage Margin.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              onClick={() =>
                openProtectedPdf(
                  `/reports/pdf/outstanding?side=PARTY_RECEIVABLE&financial_year=${encodeURIComponent(
                    fy
                  )}`,
                  "outstanding_party.pdf"
                )
              }
            >
              <FileText className="mr-2 h-4 w-4" />
              Outstanding PDF
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                downloadProtectedFile(
                  `/reports/export-excel?financial_year=${encodeURIComponent(
                    fy
                  )}&format=buts`,
                  `Beniwal_Logistics_${fy}_Backup.xlsx`
                )
              }
            >
              <Download className="mr-2 h-4 w-4" />
              Full Excel Backup
            </Button>
            {canWrite && (
              <Button onClick={openNewTrip} className="bg-blue-600 hover:bg-blue-700">
                <Plus className="mr-2 h-4 w-4" />
                New Brokerage Trip
              </Button>
            )}
          </div>
        </div>

        {/* Summary KPI Cards */}
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Party Receivable Gap ($SP)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-blue-700">
                {fmtINR(summary.party.gap)}
              </div>
              <p className="text-xs text-slate-500">
                Billed {fmtINR(summary.party.fair)} • Recd{" "}
                {fmtINR(summary.party.advance + summary.party.bal_pay)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Operator Payable Gap (#OP)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-amber-700">
                {fmtINR(summary.operator.gap)}
              </div>
              <p className="text-xs text-slate-500">
                Fair {fmtINR(summary.operator.fair)} • Paid{" "}
                {fmtINR(summary.operator.advance + summary.operator.bal_pay)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Net Brokerage Margin ({summary.trip_count} trips)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-emerald-700">
                {fmtINR(summary.gross_margin)}
              </div>
              <p className="text-xs text-slate-500">
                Freight +{fmtINR(summary.freight_diff)} • Mamul +
                {fmtINR(summary.mamul_diff)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Pending PODs
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-slate-800">
                {summary.party.pod_pending_count} / {summary.operator.pod_pending_count}
              </div>
              <p className="text-xs text-slate-500">
                Party ($SP) Pending / Operator (#OP) Pending
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Filters */}
        <Card>
          <CardContent className="flex flex-wrap items-center gap-3 pt-5">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                placeholder="Search vehicle, route, party, S.No..."
                className="pl-8"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <Select value={fy} onValueChange={(v) => v && setFy(v)}>
              <SelectTrigger className="w-36">
                <SelectValue>{fy === "ALL" ? "All FYs" : `FY ${fy}`}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="2026-27">FY 2026-27</SelectItem>
                <SelectItem value="2025-26">FY 2025-26</SelectItem>
                <SelectItem value="ALL">All FYs</SelectItem>
              </SelectContent>
            </Select>
            <Select value={podFilter} onValueChange={(v) => v && setPodFilter(v)}>
              <SelectTrigger className="w-44">
                <SelectValue>
                  {podFilter === "ALL"
                    ? "All POD Status"
                    : podFilter === "Pending"
                    ? "Party POD Pending"
                    : "Party POD Submitted"}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">All POD Status</SelectItem>
                <SelectItem value="Pending">Party POD Pending</SelectItem>
                <SelectItem value="Submitted">Party POD Submitted</SelectItem>
              </SelectContent>
            </Select>
            <Button
              variant={pendingOnly ? "default" : "outline"}
              size="sm"
              onClick={() => setPendingOnly(!pendingOnly)}
            >
              {pendingOnly ? "Showing Pending Due Only" : "Filter Pending Due"}
            </Button>
            <div className="ml-auto">
              <FilteredExportButtons
                onExcel={() =>
                  downloadManagerExportApi("brokerage", "excel", {
                    financial_year: fy,
                    search,
                    party_pod_status: podFilter,
                    party_pending_only: pendingOnly || undefined,
                  })
                }
                onPdf={() =>
                  downloadManagerExportApi("brokerage", "pdf", {
                    financial_year: fy,
                    search,
                    party_pod_status: podFilter,
                    party_pending_only: pendingOnly || undefined,
                  })
                }
              />
            </div>
          </CardContent>
        </Card>

        <Tabs defaultValue="sp" className="space-y-4">
          <TabsList>
            <TabsTrigger value="sp">Party Billing ($SP)</TabsTrigger>
            <TabsTrigger value="op">Operator Payable (#OP)</TabsTrigger>
            <TabsTrigger value="margin">Combined Margin</TabsTrigger>
            <TabsTrigger value="batches">
              Settlement Batches ({batches.length})
            </TabsTrigger>
          </TabsList>

          {/* $SP Tab */}
          <TabsContent value="sp">
            <Card>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle className="text-base">
                    $SP — Party / Transporter Receivable Ledger
                  </CardTitle>
                  <CardDescription>
                    Total Fair: {fmtINR(summary.party.fair)} • Mamul:{" "}
                    {fmtINR(summary.party.mamul)} • Hammali/TDS:{" "}
                    {fmtINR(summary.party.hammali_tds)} • Gap:{" "}
                    {fmtINR(summary.party.gap)}
                  </CardDescription>
                </div>
                {canWrite && selectedPartyIds.length > 0 && (
                  <Button
                    size="sm"
                    className="bg-emerald-600 hover:bg-emerald-700"
                    onClick={() =>
                      openBatchSettlement("PARTY_RECEIVABLE", selectedPartyIds)
                    }
                  >
                    <IndianRupee className="mr-1.5 h-4 w-4" />
                    Settle Selected ({selectedPartyIds.length})
                  </Button>
                )}
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-8"></TableHead>
                      <TableHead>S.No / Date</TableHead>
                      <TableHead>Vehicle / Route</TableHead>
                      <TableHead>Transporter</TableHead>
                      <TableHead className="text-right">Fair</TableHead>
                      <TableHead className="text-right">Mamul</TableHead>
                      <TableHead className="text-right">Advance</TableHead>
                      <TableHead className="text-right">Ham/TDS</TableHead>
                      <TableHead className="text-right">Bal Pay</TableHead>
                      <TableHead className="text-right">Gap</TableHead>
                      <TableHead>POD</TableHead>
                      {canWrite && <TableHead className="text-right">Actions</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {trips.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={12} className="text-center text-slate-500">
                          No brokerage trips yet. Click &ldquo;New Brokerage Trip&rdquo;
                          to add one.
                        </TableCell>
                      </TableRow>
                    ) : (
                      trips.map((t) => {
                        const s = t.party_billing;
                        return (
                          <TableRow key={t.id}>
                            <TableCell>
                              <input
                                type="checkbox"
                                checked={selectedPartyIds.includes(t.id)}
                                onChange={() =>
                                  toggleSelect(
                                    t.id,
                                    selectedPartyIds,
                                    setSelectedPartyIds
                                  )
                                }
                              />
                            </TableCell>
                            <TableCell className="text-xs">
                              <div className="font-semibold">#{t.s_no}</div>
                              <div className="text-slate-500">{t.trip_date}</div>
                            </TableCell>
                            <TableCell className="text-xs">
                              <div className="font-semibold">{t.vehicle_no}</div>
                              <div className="text-slate-500">
                                {t.from_location} &rarr; {t.to_location}
                              </div>
                            </TableCell>
                            <TableCell className="text-xs font-medium">
                              {t.transporter_name}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(s.fair)}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(s.mamul)}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              <div>{fmtINR(s.advance_total)}</div>
                              {s.advance_tranches.length > 1 && (
                                <div className="text-[10px] text-slate-400">
                                  {s.advance_tranches.length} tranches
                                </div>
                              )}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(s.hammali_tds)}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(s.bal_pay)}
                            </TableCell>
                            <TableCell className="text-right text-xs font-semibold">
                              <span
                                className={
                                  s.gap === 0
                                    ? "text-emerald-600"
                                    : s.gap < 0
                                    ? "text-red-600"
                                    : "text-blue-700"
                                }
                              >
                                {fmtINR(s.gap)}
                              </span>
                            </TableCell>
                            <TableCell>
                              <Badge
                                variant={
                                  s.pod_status === "Submitted"
                                    ? "default"
                                    : "secondary"
                                }
                                className={
                                  s.pod_status === "Submitted"
                                    ? "bg-emerald-600 text-[10px]"
                                    : "text-[10px]"
                                }
                              >
                                {s.pod_status}
                              </Badge>
                            </TableCell>
                            {canWrite && (
                              <TableCell className="text-right space-x-1 whitespace-nowrap">
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Add Party Advance"
                                  onClick={() => {
                                    setAdvForm({
                                      amount: "",
                                      pay_date: new Date().toISOString().slice(0, 10),
                                      mode: "BANK",
                                      reference: "",
                                      notes: "",
                                    });
                                    setFormError(null);
                                    setAdvDialog({ open: true, trip: t, side: "PARTY" });
                                  }}
                                >
                                  <Wallet className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Update Party POD"
                                  onClick={() => {
                                    setPodForm({
                                      pod_status:
                                        s.pod_status === "Submitted"
                                          ? "Pending"
                                          : "Submitted",
                                      pod_date:
                                        s.pod_date ||
                                        new Date().toISOString().slice(0, 10),
                                    });
                                    setFormError(null);
                                    setPodDialog({ open: true, trip: t, side: "PARTY" });
                                  }}
                                >
                                  <FileText className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Open Trip Slip PDF"
                                  onClick={() =>
                                    openProtectedPdf(
                                      `/reports/pdf/brokerage-trip/${t.id}`,
                                      `trip_slip_${t.s_no}.pdf`
                                    )
                                  }
                                >
                                  <FileText className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Edit Trip"
                                  onClick={() => openEditTrip(t)}
                                >
                                  <Pencil className="h-3.5 w-3.5" />
                                </Button>
                              </TableCell>
                            )}
                          </TableRow>
                        );
                      })
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          {/* #OP Tab */}
          <TabsContent value="op">
            <Card>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle className="text-base">
                    #OP — Operator Payable Ledger
                  </CardTitle>
                  <CardDescription>
                    Total Fair: {fmtINR(summary.operator.fair)} • Mamul:{" "}
                    {fmtINR(summary.operator.mamul)} • Paid:{" "}
                    {fmtINR(summary.operator.advance + summary.operator.bal_pay)} • Gap:{" "}
                    {fmtINR(summary.operator.gap)}
                  </CardDescription>
                </div>
                {canWrite && selectedOpIds.length > 0 && (
                  <Button
                    size="sm"
                    className="bg-emerald-600 hover:bg-emerald-700"
                    onClick={() =>
                      openBatchSettlement("OPERATOR_PAYABLE", selectedOpIds)
                    }
                  >
                    <IndianRupee className="mr-1.5 h-4 w-4" />
                    Pay Selected ({selectedOpIds.length})
                  </Button>
                )}
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-8"></TableHead>
                      <TableHead>S.No / Date</TableHead>
                      <TableHead>Vehicle / Route</TableHead>
                      <TableHead>Operator</TableHead>
                      <TableHead className="text-right">Fair</TableHead>
                      <TableHead className="text-right">Mamul</TableHead>
                      <TableHead className="text-right">Advance</TableHead>
                      <TableHead className="text-right">Ham/TDS</TableHead>
                      <TableHead className="text-right">Bal Pay</TableHead>
                      <TableHead className="text-right">Gap</TableHead>
                      <TableHead>POD</TableHead>
                      {canWrite && <TableHead className="text-right">Actions</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {trips.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={12} className="text-center text-slate-500">
                          No trips found.
                        </TableCell>
                      </TableRow>
                    ) : (
                      trips.map((t) => {
                        const o = t.operator_payable;
                        return (
                          <TableRow key={t.id}>
                            <TableCell>
                              <input
                                type="checkbox"
                                checked={selectedOpIds.includes(t.id)}
                                onChange={() =>
                                  toggleSelect(t.id, selectedOpIds, setSelectedOpIds)
                                }
                              />
                            </TableCell>
                            <TableCell className="text-xs">
                              <div className="font-semibold">#{t.s_no}</div>
                              <div className="text-slate-500">{t.trip_date}</div>
                            </TableCell>
                            <TableCell className="text-xs">
                              <div className="font-semibold">{t.vehicle_no}</div>
                              <div className="text-slate-500">
                                {t.from_location} &rarr; {t.to_location}
                              </div>
                            </TableCell>
                            <TableCell className="text-xs font-medium">
                              {t.operator_name}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(o.fair)}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(o.mamul)}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              <div>{fmtINR(o.advance_total)}</div>
                              {o.advance_tranches.length > 1 && (
                                <div className="text-[10px] text-slate-400">
                                  {o.advance_tranches.length} tranches
                                </div>
                              )}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(o.hammali_tds)}
                            </TableCell>
                            <TableCell className="text-right text-xs">
                              {fmtINR(o.bal_pay)}
                            </TableCell>
                            <TableCell className="text-right text-xs font-semibold">
                              <span
                                className={
                                  o.gap === 0 ? "text-emerald-600" : "text-amber-700"
                                }
                              >
                                {fmtINR(o.gap)}
                              </span>
                            </TableCell>
                            <TableCell>
                              <Badge
                                variant={
                                  o.pod_status === "Submitted"
                                    ? "default"
                                    : "secondary"
                                }
                                className={
                                  o.pod_status === "Submitted"
                                    ? "bg-emerald-600 text-[10px]"
                                    : "text-[10px]"
                                }
                              >
                                {o.pod_status}
                              </Badge>
                            </TableCell>
                            {canWrite && (
                              <TableCell className="text-right space-x-1 whitespace-nowrap">
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Add Operator Advance"
                                  onClick={() => {
                                    setAdvForm({
                                      amount: "",
                                      pay_date: new Date().toISOString().slice(0, 10),
                                      mode: "BANK",
                                      reference: "",
                                      notes: "",
                                    });
                                    setFormError(null);
                                    setAdvDialog({
                                      open: true,
                                      trip: t,
                                      side: "OPERATOR",
                                    });
                                  }}
                                >
                                  <Wallet className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Update Operator POD"
                                  onClick={() => {
                                    setPodForm({
                                      pod_status:
                                        o.pod_status === "Submitted"
                                          ? "Pending"
                                          : "Submitted",
                                      pod_date:
                                        o.pod_date ||
                                        new Date().toISOString().slice(0, 10),
                                    });
                                    setFormError(null);
                                    setPodDialog({
                                      open: true,
                                      trip: t,
                                      side: "OPERATOR",
                                    });
                                  }}
                                >
                                  <FileText className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Open Trip Slip PDF"
                                  onClick={() =>
                                    openProtectedPdf(
                                      `/reports/pdf/brokerage-trip/${t.id}`,
                                      `trip_slip_${t.s_no}.pdf`
                                    )
                                  }
                                >
                                  <FileText className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  title="Edit Trip"
                                  onClick={() => openEditTrip(t)}
                                >
                                  <Pencil className="h-3.5 w-3.5" />
                                </Button>
                              </TableCell>
                            )}
                          </TableRow>
                        );
                      })
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Combined Margin View */}
          <TabsContent value="margin">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Brokerage Margin Reconciliation ($SP vs #OP)
                </CardTitle>
                <CardDescription>
                  Margin = (Party Fair - Party Mamul) - (Operator Fair - Operator Mamul)
                </CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>S.No / Date</TableHead>
                      <TableHead>Vehicle / Route</TableHead>
                      <TableHead>Transporter &rarr; Operator</TableHead>
                      <TableHead className="text-right">Party Net Fair</TableHead>
                      <TableHead className="text-right">Op Net Fair</TableHead>
                      <TableHead className="text-right">Freight Diff</TableHead>
                      <TableHead className="text-right">Mamul Diff</TableHead>
                      <TableHead className="text-right">Gross Margin</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {trips.map((t) => (
                      <TableRow key={t.id}>
                        <TableCell className="text-xs">
                          #{t.s_no} ({t.trip_date})
                        </TableCell>
                        <TableCell className="text-xs">
                          {t.vehicle_no} • {t.from_location} &rarr; {t.to_location}
                        </TableCell>
                        <TableCell className="text-xs">
                          {t.transporter_name} / {t.operator_name}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(t.party_billing.fair - t.party_billing.mamul)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(t.operator_payable.fair - t.operator_payable.mamul)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(t.margin.freight_diff)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(t.margin.mamul_diff)}
                        </TableCell>
                        <TableCell className="text-right text-xs font-bold text-emerald-700">
                          {fmtINR(t.margin.gross_margin)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Settlement Batches */}
          <TabsContent value="batches">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Batch Settlement History</CardTitle>
                <CardDescription>
                  Lump-sum receipts ($SP) and payouts (#OP) across trips.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Date</TableHead>
                      <TableHead>Side</TableHead>
                      <TableHead>Party</TableHead>
                      <TableHead>Trips</TableHead>
                      <TableHead className="text-right">Expected</TableHead>
                      <TableHead className="text-right">Paid / Recd</TableHead>
                      <TableHead className="text-right">Gap</TableHead>
                      <TableHead>Notes</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {batches.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={8} className="text-center text-slate-500">
                          No batch settlements recorded yet.
                        </TableCell>
                      </TableRow>
                    ) : (
                      batches.map((b) => (
                        <TableRow key={b.id}>
                          <TableCell className="text-xs">{b.settlement_date}</TableCell>
                          <TableCell>
                            <Badge variant="outline" className="text-[10px]">
                              {b.side}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-xs font-medium">
                            {b.party_name || "—"}
                          </TableCell>
                          <TableCell className="text-xs">
                            {b.trip_allocations.map((a) => `#${a.s_no}`).join(", ")}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(b.total_expected)}
                          </TableCell>
                          <TableCell className="text-right text-xs font-semibold">
                            {fmtINR(b.total_paid_received)}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(b.gap)}
                          </TableCell>
                          <TableCell className="text-xs text-slate-600">
                            {b.notes || "—"}
                          </TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* Create / Edit Trip Dialog */}
      <Dialog open={tripDialog} onOpenChange={setTripDialog}>
        <DialogContent className="max-w-4xl">
          <DialogHeader>
            <DialogTitle>
              {editingTrip ? `Edit Trip #${editingTrip.s_no}` : "New Brokerage Trip"}
            </DialogTitle>
            <DialogDescription>
              Shared trip details sync both $SP (Party) and #OP (Operator) ledgers.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSaveTrip} className="space-y-4">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1">
                <Label className="text-xs">Trip Date *</Label>
                <Input
                  type="date"
                  value={tripForm.trip_date}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, trip_date: e.target.value })
                  }
                  required
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Vehicle No. *</Label>
                <SuggestionInput
                  uppercase
                  value={tripForm.vehicle_no}
                  onChange={(val) =>
                    setTripForm((prev) => ({ ...prev, vehicle_no: val }))
                  }
                  options={toVehicleOptions(vehicles)}
                  onSelectOption={(opt) => {
                    const v = opt.raw;
                    setTripForm((prev) => {
                      const nextOp =
                        v.default_operator_name && (!editingTrip || !prev.operator_name)
                          ? v.default_operator_name
                          : prev.operator_name;
                      const matchedOp = operators.find(
                        (o) => o.name.toLowerCase() === nextOp.toLowerCase()
                      );
                      return {
                        ...prev,
                        vehicle_no: v.vehicle_no,
                        operator_name: nextOp,
                        op_mamul:
                          !editingTrip &&
                          matchedOp?.default_mamul != null &&
                          matchedOp.default_mamul > 0
                            ? String(matchedOp.default_mamul)
                            : prev.op_mamul,
                      };
                    });
                  }}
                  placeholder="Enter vehicle number"
                  required
                />
                <VehicleAutoInfo vehicle={matchedVehicle} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Quick Route Fill</Label>
                <Select
                  value="NONE"
                  onValueChange={(rid) => {
                    const rt = routes.find((r) => r.id === rid);
                    if (rt) {
                      setTripForm((prev) => ({
                        ...prev,
                        from_location: rt.origin,
                        to_location: rt.destination,
                        party_fair:
                          rt.reference_party_fair != null
                            ? String(rt.reference_party_fair)
                            : prev.party_fair,
                        op_fair:
                          rt.reference_operator_fair != null
                            ? String(rt.reference_operator_fair)
                            : prev.op_fair,
                        party_hammali:
                          rt.default_hammali != null
                            ? String(rt.default_hammali)
                            : prev.party_hammali,
                      }));
                    }
                  }}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Pick saved route">
                      Pick saved route
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="NONE">Pick saved route</SelectItem>
                    {routes.map((r) => (
                      <SelectItem key={r.id} value={r.id}>
                        {r.origin} &rarr; {r.destination}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">From *</Label>
                <Input
                  value={tripForm.from_location}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, from_location: e.target.value })
                  }
                  placeholder="Enter origin city"
                  required
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">To *</Label>
                <Input
                  value={tripForm.to_location}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, to_location: e.target.value })
                  }
                  placeholder="Enter destination city"
                  required
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Transporter ($SP) *</Label>
                <SuggestionInput
                  value={tripForm.transporter_name}
                  onChange={(val) =>
                    setTripForm((prev) => ({ ...prev, transporter_name: val }))
                  }
                  options={toPartyOptions(transporters)}
                  onSelectOption={(opt) => {
                    const p = opt.raw;
                    setTripForm((prev) => ({
                      ...prev,
                      transporter_name: p.name,
                      party_mamul:
                        !editingTrip && p.default_mamul != null && p.default_mamul > 0
                          ? String(p.default_mamul)
                          : prev.party_mamul,
                    }));
                  }}
                  placeholder="Enter transporter name"
                  required
                />
                <PartyAutoInfo party={matchedTransporter} labelPrefix="Transporter" />
              </div>
              <div className="space-y-1 sm:col-span-3">
                <Label className="text-xs">Operator (#OP) *</Label>
                <SuggestionInput
                  value={tripForm.operator_name}
                  onChange={(val) =>
                    setTripForm((prev) => ({ ...prev, operator_name: val }))
                  }
                  options={toPartyOptions(operators)}
                  onSelectOption={(opt) => {
                    const p = opt.raw;
                    setTripForm((prev) => ({
                      ...prev,
                      operator_name: p.name,
                      op_mamul:
                        !editingTrip && p.default_mamul != null && p.default_mamul > 0
                          ? String(p.default_mamul)
                          : prev.op_mamul,
                    }));
                  }}
                  placeholder="KTS Bombay"
                  required
                />
                <PartyAutoInfo party={matchedOperator} labelPrefix="Operator" />
              </div>
            </div>

            <div className="grid gap-4 border-t pt-3 sm:grid-cols-2">
              <div className="space-y-2 rounded-md border border-blue-100 bg-blue-50/40 p-3">
                <p className="text-xs font-semibold text-blue-900">
                  Party Billing ($SP Receivable)
                </p>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label className="text-[11px]">Party Fair (₹) *</Label>
                    <Input
                      type="number"
                      min={0}
                      value={tripForm.party_fair}
                      onChange={(e) =>
                        setTripForm({
                          ...tripForm,
                          party_fair: e.target.value,
                          op_fair: tripForm.op_fair || e.target.value,
                        })
                      }
                      required
                    />
                  </div>
                  <div>
                    <Label className="text-[11px]">Party Mamul (₹)</Label>
                    <Input
                      type="number"
                      min={0}
                      value={tripForm.party_mamul}
                      onChange={(e) =>
                        setTripForm({ ...tripForm, party_mamul: e.target.value })
                      }
                    />
                  </div>
                  {!editingTrip && (
                    <div>
                      <Label className="text-[11px]">Initial Advance (₹)</Label>
                      <Input
                        type="number"
                        min={0}
                        value={tripForm.party_adv}
                        onChange={(e) =>
                          setTripForm({ ...tripForm, party_adv: e.target.value })
                        }
                      />
                    </div>
                  )}
                  <div>
                    <Label className="text-[11px]">Hammali / TDS (₹)</Label>
                    <Input
                      type="number"
                      value={tripForm.party_hammali}
                      onChange={(e) =>
                        setTripForm({ ...tripForm, party_hammali: e.target.value })
                      }
                    />
                  </div>
                </div>
              </div>

              <div className="space-y-2 rounded-md border border-amber-100 bg-amber-50/40 p-3">
                <p className="text-xs font-semibold text-amber-900">
                  Operator Payable (#OP)
                </p>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label className="text-[11px]">Operator Fair (₹) *</Label>
                    <Input
                      type="number"
                      min={0}
                      value={tripForm.op_fair}
                      onChange={(e) =>
                        setTripForm({ ...tripForm, op_fair: e.target.value })
                      }
                      required
                    />
                  </div>
                  <div>
                    <Label className="text-[11px]">Operator Mamul (₹)</Label>
                    <Input
                      type="number"
                      min={0}
                      value={tripForm.op_mamul}
                      onChange={(e) =>
                        setTripForm({ ...tripForm, op_mamul: e.target.value })
                      }
                    />
                  </div>
                  {!editingTrip && (
                    <div>
                      <Label className="text-[11px]">Initial Advance (₹)</Label>
                      <Input
                        type="number"
                        min={0}
                        value={tripForm.op_adv}
                        onChange={(e) =>
                          setTripForm({ ...tripForm, op_adv: e.target.value })
                        }
                      />
                    </div>
                  )}
                  <div>
                    <Label className="text-[11px]">Hammali / TDS (₹)</Label>
                    <Input
                      type="number"
                      value={tripForm.op_hammali}
                      onChange={(e) =>
                        setTripForm({ ...tripForm, op_hammali: e.target.value })
                      }
                    />
                  </div>
                </div>
              </div>
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setTripDialog(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : editingTrip ? "Update Trip" : "Create Trip"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Add Advance Tranche Dialog */}
      <Dialog
        open={advDialog.open}
        onOpenChange={(open) => setAdvDialog({ ...advDialog, open })}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              Add {advDialog.side === "PARTY" ? "Party ($SP)" : "Operator (#OP)"}{" "}
              Advance — #{advDialog.trip?.s_no}
            </DialogTitle>
            <DialogDescription>
              Append a payment tranche without overwriting earlier advances.
            </DialogDescription>
          </DialogHeader>
          {advDialog.trip && (
            <div className="rounded bg-slate-50 p-2.5 text-xs text-slate-600">
              Existing tranches:{" "}
              {(advDialog.side === "PARTY"
                ? advDialog.trip.party_billing.advance_tranches
                : advDialog.trip.operator_payable.advance_tranches
              )
                .map((tr) => `${fmtINR(tr.amount)} (${tr.mode})`)
                .join(", ") || "None"}
            </div>
          )}
          <form onSubmit={handleAddAdvance} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Amount (₹) *</Label>
                <Input
                  type="number"
                  step="1"
                  value={advForm.amount}
                  onChange={(e) => setAdvForm({ ...advForm, amount: e.target.value })}
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Pay Date</Label>
                <Input
                  type="date"
                  value={advForm.pay_date}
                  onChange={(e) =>
                    setAdvForm({ ...advForm, pay_date: e.target.value })
                  }
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Mode</Label>
                <Select
                  value={advForm.mode}
                  onValueChange={(v) =>
                    v && setAdvForm({ ...advForm, mode: v as AdvanceMode })
                  }
                >
                  <SelectTrigger>
                    <SelectValue>
                      {
                        (
                          {
                            BANK: "Bank Transfer",
                            CASH: "Cash",
                            UPI: "UPI",
                            DIESEL_PUMP: "Diesel Pump",
                            OTHER: "Other",
                          } as Record<string, string>
                        )[advForm.mode]
                      }
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="BANK">Bank Transfer</SelectItem>
                    <SelectItem value="CASH">Cash</SelectItem>
                    <SelectItem value="UPI">UPI</SelectItem>
                    <SelectItem value="DIESEL_PUMP">Diesel Pump</SelectItem>
                    <SelectItem value="OTHER">Other</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs">Reference / Notes</Label>
                <Input
                  value={advForm.notes}
                  onChange={(e) => setAdvForm({ ...advForm, notes: e.target.value })}
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setAdvDialog({ ...advDialog, open: false })}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Add Advance"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* POD Dialog */}
      <Dialog
        open={podDialog.open}
        onOpenChange={(open) => setPodDialog({ ...podDialog, open })}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              Update {podDialog.side === "PARTY" ? "Party ($SP)" : "Operator (#OP)"}{" "}
              POD — #{podDialog.trip?.s_no}
            </DialogTitle>
          </DialogHeader>
          <form onSubmit={handleUpdatePod} className="space-y-3">
            <div>
              <Label className="text-xs">POD Status</Label>
              <Select
                value={podForm.pod_status}
                onValueChange={(v) =>
                  v && setPodForm({ ...podForm, pod_status: v as PodStatus })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Pending">Pending</SelectItem>
                  <SelectItem value="Submitted">Submitted</SelectItem>
                </SelectContent>
              </Select>
            </div>
            {podForm.pod_status === "Submitted" && (
              <div>
                <Label className="text-xs">POD Date</Label>
                <Input
                  type="date"
                  value={podForm.pod_date}
                  onChange={(e) =>
                    setPodForm({ ...podForm, pod_date: e.target.value })
                  }
                />
              </div>
            )}
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setPodDialog({ ...podDialog, open: false })}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Save POD"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Batch Settlement Dialog */}
      <Dialog
        open={batchDialog.open}
        onOpenChange={(open) => setBatchDialog({ ...batchDialog, open })}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
              Batch Settlement ({batchDialog.side})
            </DialogTitle>
            <DialogDescription>
              Settling {batchDialog.ids.length} selected trip(s).
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleBatchSubmit} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Settlement Date *</Label>
                <Input
                  type="date"
                  value={batchForm.settlement_date}
                  onChange={(e) =>
                    setBatchForm({ ...batchForm, settlement_date: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Total Paid / Received (₹) *</Label>
                <Input
                  type="number"
                  min={0}
                  value={batchForm.total_paid_received}
                  onChange={(e) =>
                    setBatchForm({
                      ...batchForm,
                      total_paid_received: e.target.value,
                    })
                  }
                  required
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Remarks on Settled Trips</Label>
                <Input
                  value={batchForm.remarks}
                  onChange={(e) =>
                    setBatchForm({ ...batchForm, remarks: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Batch Reconciliation Note</Label>
                <Input
                  value={batchForm.notes}
                  onChange={(e) =>
                    setBatchForm({ ...batchForm, notes: e.target.value })
                  }
                  placeholder="e.g. 79100 RcD"
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setBatchDialog({ ...batchDialog, open: false })}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-emerald-600 hover:bg-emerald-700"
              >
                {saving ? "Settling..." : "Confirm Settlement"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
