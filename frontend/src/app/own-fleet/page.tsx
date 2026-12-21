"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Plus,
  Truck,
  Link2,
  Wallet,
  Trash2,
  ReceiptIndianRupee,
  FileText,
  Search,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { FilteredExportButtons } from "@/components/export-buttons";
import { SuggestionInput } from "@/components/suggestion-input";
import {
  AssignedDriverBanner,
  PartyAutoInfo,
  toPartyOptions,
  VehicleAutoInfo,
} from "@/components/master-badges";
import {
  addDrAdvanceApi,
  createCycleApi,
  createExpenseApi,
  createOwnTripApi,
  deleteExpenseApi,
  downloadManagerExportApi,
  ExpenseCategory,
  getEffectiveKmRateApi,
  getVehiclePnLApi,
  listCyclesApi,
  listExpensesApi,
  listOwnTripsApi,
  listPartiesApi,
  listVehiclesApi,
  openProtectedPdf,
  OwnTrip,
  Party,
  RoundTripCycle,
  Vehicle,
  VehicleExpense,
  VehiclePnLResponse,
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

function fmtINR(n: number) {
  return `₹${n.toLocaleString("en-IN")}`;
}

export default function OwnFleetPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const canWrite = Boolean(user && user.role !== "viewer");

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [transporters, setTransporters] = useState<Party[]>([]);
  const [selectedVehicle, setSelectedVehicle] = useState("MH04MR6328");
  const [fy, setFy] = useState("2026-27");
  const [search, setSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"trips" | "cycles" | "expenses">("trips");

  const [trips, setTrips] = useState<OwnTrip[]>([]);
  const [cycles, setCycles] = useState<RoundTripCycle[]>([]);
  const [expenses, setExpenses] = useState<VehicleExpense[]>([]);
  const [pnl, setPnl] = useState<VehiclePnLResponse | null>(null);

  const [selectedTripIds, setSelectedTripIds] = useState<string[]>([]);

  // Dialogs
  const [tripDialog, setTripDialog] = useState(false);
  const [tripForm, setTripForm] = useState({
    trip_date: "",
    from_location: "",
    to_location: "",
    transporter_name: "",
    fair: "",
    comi_ext: "0",
    advance: "0",
    adv_pay_date: "",
    dr_advance: "0",
    uria: "0",
    toll_ext: "0",
  });

  const [drDialog, setDrDialog] = useState<{ open: boolean; trip: OwnTrip | null }>({
    open: false,
    trip: null,
  });
  const [drForm, setDrForm] = useState({ amount: "", pay_date: "", notes: "" });

  const [cycleDialog, setCycleDialog] = useState(false);
  const [cycleForm, setCycleForm] = useState({
    cycle_label: "",
    start_km: "",
    end_km: "",
    km_rate: "18",
    diesel_deduction: "0",
    adjustment_amount: "0",
    settlement_note: "",
  });

  const [expDialog, setExpDialog] = useState(false);
  const [expForm, setExpForm] = useState({
    expense_date: "",
    category: "EMI" as ExpenseCategory,
    description: "",
    amount: "",
  });

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      listVehiclesApi({ ownership_type: "OWNED_COMMERCIAL" }),
      listPartiesApi({ party_type: "TRANSPORTER" }),
    ])
      .then(([vList, pList]) => {
        if (!active) return;
        setVehicles(vList);
        setTransporters(pList);
        if (vList.length > 0) {
          setSelectedVehicle((prev) =>
            vList.some((v) => v.vehicle_no === prev) ? prev : vList[0].vehicle_no
          );
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  const reloadVehicleData = useCallback(async () => {
    if (!user || !selectedVehicle) return;
    const [tList, cList, eList, pRes] = await Promise.all([
      listOwnTripsApi(selectedVehicle, fy, search),
      listCyclesApi(selectedVehicle, fy, search),
      listExpensesApi(selectedVehicle, fy, search),
      getVehiclePnLApi(selectedVehicle, fy),
    ]);
    setTrips(tList);
    setCycles(cList);
    setExpenses(eList);
    setPnl(pRes);
  }, [user, selectedVehicle, fy, search]);

  useEffect(() => {
    if (!user || !selectedVehicle) return;
    let active = true;
    Promise.all([
      listOwnTripsApi(selectedVehicle, fy, search),
      listCyclesApi(selectedVehicle, fy, search),
      listExpensesApi(selectedVehicle, fy, search),
      getVehiclePnLApi(selectedVehicle, fy),
    ])
      .then(([tList, cList, eList, pRes]) => {
        if (!active) return;
        setTrips(tList);
        setCycles(cList);
        setExpenses(eList);
        setPnl(pRes);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, selectedVehicle, fy, search]);

  function openNewTrip() {
    setTripForm({
      trip_date: new Date().toISOString().slice(0, 10),
      from_location: "",
      to_location: "",
      transporter_name: transporters[0]?.name || "",
      fair: "",
      comi_ext: "0",
      advance: "0",
      adv_pay_date: "",
      dr_advance: "0",
      uria: "0",
      toll_ext: "0",
    });
    setFormError(null);
    setTripDialog(true);
  }

  async function saveTrip(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const drAmt = Number(tripForm.dr_advance || 0);
      await createOwnTripApi({
        vehicle_no: selectedVehicle,
        financial_year: fy,
        trip_date: tripForm.trip_date,
        from_location: tripForm.from_location,
        to_location: tripForm.to_location,
        transporter_name: tripForm.transporter_name,
        fair: Number(tripForm.fair),
        comi_ext: Number(tripForm.comi_ext || 0),
        advance: Number(tripForm.advance || 0),
        adv_pay_date: tripForm.adv_pay_date || null,
        dr_advance_tranches:
          drAmt > 0 ? [{ amount: drAmt, pay_date: tripForm.trip_date }] : [],
        uria: Number(tripForm.uria || 0),
        toll_ext: Number(tripForm.toll_ext || 0),
      });
      setTripDialog(false);
      await reloadVehicleData();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create trip");
    } finally {
      setSaving(false);
    }
  }

  async function saveDrAdvance(e: React.FormEvent) {
    e.preventDefault();
    if (!drDialog.trip) return;
    setSaving(true);
    setFormError(null);
    try {
      await addDrAdvanceApi(drDialog.trip.id, {
        amount: Number(drForm.amount),
        pay_date: drForm.pay_date || null,
        notes: drForm.notes || null,
      });
      setDrDialog({ open: false, trip: null });
      await reloadVehicleData();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to add advance");
    } finally {
      setSaving(false);
    }
  }

  function openCycleModal() {
    const activeVehicle = vehicles.find((v) => v.vehicle_no === selectedVehicle);
    const selectedTripsList = trips.filter((t) => selectedTripIds.includes(t.id));
    const latestTripDate =
      selectedTripsList.length > 0
        ? [...selectedTripsList].sort((a, b) => b.trip_date.localeCompare(a.trip_date))[0]
            .trip_date
        : undefined;
    setCycleForm({
      cycle_label: `${cycles.length + 1}=`,
      start_km: cycles.length > 0 ? String(cycles[0].end_km) : "",
      end_km: "",
      km_rate: String(activeVehicle?.km_rate ?? 18),
      diesel_deduction: "0",
      adjustment_amount: "0",
      settlement_note: "",
    });
    setFormError(null);
    setCycleDialog(true);
    getEffectiveKmRateApi(selectedVehicle, latestTripDate)
      .then((res) => {
        setCycleForm((prev) => ({ ...prev, km_rate: String(res.km_rate) }));
      })
      .catch(() => {});
  }

  async function saveCycle(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      await createCycleApi({
        vehicle_no: selectedVehicle,
        financial_year: fy,
        cycle_label: cycleForm.cycle_label,
        trip_ids: selectedTripIds,
        start_km: Number(cycleForm.start_km),
        end_km: Number(cycleForm.end_km),
        km_rate: Number(cycleForm.km_rate || 18),
        diesel_deduction: Number(cycleForm.diesel_deduction || 0),
        adjustment_amount: Number(cycleForm.adjustment_amount || 0),
        settlement_note: cycleForm.settlement_note || null,
      });
      setCycleDialog(false);
      setSelectedTripIds([]);
      await reloadVehicleData();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save cycle");
    } finally {
      setSaving(false);
    }
  }

  function openExpenseModal() {
    const activeVehicle = vehicles.find((v) => v.vehicle_no === selectedVehicle);
    setExpForm({
      expense_date: new Date().toISOString().slice(0, 10),
      category: "EMI",
      description: "Monthly EMI",
      amount: activeVehicle?.monthly_emi ? String(activeVehicle.monthly_emi) : "",
    });
    setFormError(null);
    setExpDialog(true);
  }

  async function saveExpense(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      await createExpenseApi({
        vehicle_no: selectedVehicle,
        financial_year: fy,
        expense_date: expForm.expense_date,
        category: expForm.category,
        description: expForm.description,
        amount: Number(expForm.amount),
      });
      setExpDialog(false);
      await reloadVehicleData();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save expense");
    } finally {
      setSaving(false);
    }
  }

  if (loading || !user) return null;

  const fyBlock = pnl?.selected_fy;
  const totalKm = cycles.reduce((a, c) => a + c.total_km, 0);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Own-Fleet Ledger &amp; Driver Cycles
            </h1>
            <p className="text-sm text-slate-500">
              Trip freight, route expenses, round-trip KM* &amp; Driver +/-
              settlements, and separated EMI / Overheads.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select
              value={selectedVehicle}
              onValueChange={(v) => {
                if (v) {
                  setSelectedVehicle(v);
                  setSelectedTripIds([]);
                }
              }}
            >
              <SelectTrigger className="w-44 bg-white font-semibold">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {vehicles.length === 0 ? (
                  <>
                    <SelectItem value="MH04MR6328">MH04MR6328</SelectItem>
                    <SelectItem value="MH04NJ4524">MH04NJ4524</SelectItem>
                  </>
                ) : (
                  vehicles.map((v) => (
                    <SelectItem key={v.id} value={v.vehicle_no}>
                      {v.vehicle_no}
                    </SelectItem>
                  ))
                )}
              </SelectContent>
            </Select>
            <Select value={fy} onValueChange={(v) => v && setFy(v)}>
              <SelectTrigger className="w-32 bg-white">
                <SelectValue>{`FY ${fy}`}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="2026-27">FY 2026-27</SelectItem>
                <SelectItem value="2025-26">FY 2025-26</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {/* KPI Cards */}
        <AssignedDriverBanner
          vehicle={vehicles.find((v) => v.vehicle_no === selectedVehicle)}
        />
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Trip Fair / Balance Due
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold text-slate-900">
                {fmtINR(fyBlock?.fair_total ?? 0)}
              </div>
              <p className="text-xs text-blue-700">
                Balance Due: {fmtINR(fyBlock?.balance_total ?? 0)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Trip Profit / Loss ({fyBlock?.trip_count ?? 0} trips)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold text-emerald-700">
                {fmtINR(fyBlock?.trip_profit_loss_total ?? 0)}
              </div>
              <p className="text-xs text-slate-500">
                Total Odometer: {totalKm.toLocaleString("en-IN")} km
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                EMI ({fyBlock?.emi_count ?? 0}) &amp; Overheads + Driver +/-
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold text-amber-700">
                {fmtINR(
                  (fyBlock?.emi_total ?? 0) +
                    (fyBlock?.overheads_total ?? 0) +
                    (fyBlock?.driver_plus_minus_total ?? 0)
                )}
              </div>
              <p className="text-xs text-slate-500">
                EMI {fmtINR(fyBlock?.emi_total ?? 0)} • Ovh{" "}
                {fmtINR(fyBlock?.overheads_total ?? 0)} • Dr{" "}
                {fmtINR(fyBlock?.driver_plus_minus_total ?? 0)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Net Vehicle P&amp;L ({fy})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div
                className={`text-xl font-bold ${
                  (fyBlock?.net_profit_loss ?? 0) >= 0
                    ? "text-emerald-700"
                    : "text-red-600"
                }`}
              >
                {fmtINR(fyBlock?.net_profit_loss ?? 0)}
              </div>
              <p className="text-xs text-slate-500">
                Till Today: {fmtINR(pnl?.till_today.net_profit_loss ?? 0)}
              </p>
            </CardContent>
          </Card>
        </div>

        <Tabs
          value={activeTab}
          onValueChange={(v) =>
            v && setActiveTab(v as "trips" | "cycles" | "expenses")
          }
          className="space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <TabsList>
              <TabsTrigger value="trips">Trips Register ({trips.length})</TabsTrigger>
              <TabsTrigger value="cycles">
                Round-Trip Cycles ({cycles.length})
              </TabsTrigger>
              <TabsTrigger value="expenses">
                EMI &amp; Overheads ({expenses.length})
              </TabsTrigger>
            </TabsList>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-60">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                <Input
                  placeholder="Search route, party, cycle, expense..."
                  className="bg-white pl-8"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <FilteredExportButtons
                onExcel={() => {
                  const mod =
                    activeTab === "cycles"
                      ? "own_cycles"
                      : activeTab === "expenses"
                      ? "own_expenses"
                      : "own_trips";
                  downloadManagerExportApi(mod, "excel", {
                    vehicle_no: selectedVehicle,
                    financial_year: fy,
                    search,
                  });
                }}
                onPdf={() => {
                  const mod =
                    activeTab === "cycles"
                      ? "own_cycles"
                      : activeTab === "expenses"
                      ? "own_expenses"
                      : "own_trips";
                  downloadManagerExportApi(mod, "pdf", {
                    vehicle_no: selectedVehicle,
                    financial_year: fy,
                    search,
                  });
                }}
              />
            </div>
          </div>

          {/* Trips Tab */}
          <TabsContent value="trips">
            <Card>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle className="text-base">
                    {selectedVehicle} — Trip Register
                  </CardTitle>
                  <CardDescription>
                    Select trips to group into a Round-Trip KM &amp; Driver +/-
                    settlement cycle.
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  {canWrite && selectedTripIds.length > 0 && (
                    <Button
                      size="sm"
                      variant="outline"
                      className="border-emerald-500 text-emerald-700"
                      onClick={openCycleModal}
                    >
                      <Link2 className="mr-1.5 h-4 w-4" />
                      Group Cycle ({selectedTripIds.length})
                    </Button>
                  )}
                  {canWrite && (
                    <Button
                      size="sm"
                      onClick={openNewTrip}
                      className="bg-blue-600 hover:bg-blue-700"
                    >
                      <Plus className="mr-1.5 h-4 w-4" />
                      New Trip
                    </Button>
                  )}
                </div>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-8"></TableHead>
                      <TableHead>S.No / Date</TableHead>
                      <TableHead>Route</TableHead>
                      <TableHead>Transporter</TableHead>
                      <TableHead className="text-right">Fair</TableHead>
                      <TableHead className="text-right">Comi+Ext</TableHead>
                      <TableHead className="text-right">Advance</TableHead>
                      <TableHead className="text-right">Balance</TableHead>
                      <TableHead className="text-right">Dr Adv</TableHead>
                      <TableHead className="text-right">Uria</TableHead>
                      <TableHead className="text-right">Toll&amp;Ext</TableHead>
                      <TableHead className="text-right">Trip P&amp;L</TableHead>
                      <TableHead>Cycle</TableHead>
                      {canWrite && <TableHead className="text-right">Dr+</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {trips.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={14} className="text-center text-slate-500">
                          No trips recorded for {selectedVehicle} in FY {fy}.
                        </TableCell>
                      </TableRow>
                    ) : (
                      trips.map((t) => (
                        <TableRow key={t.id}>
                          <TableCell>
                            <input
                              type="checkbox"
                              disabled={Boolean(t.round_trip_cycle_id)}
                              checked={selectedTripIds.includes(t.id)}
                              onChange={() =>
                                setSelectedTripIds((prev) =>
                                  prev.includes(t.id)
                                    ? prev.filter((x) => x !== t.id)
                                    : [...prev, t.id]
                                )
                              }
                            />
                          </TableCell>
                          <TableCell className="text-xs">
                            <div className="font-semibold">#{t.s_no}</div>
                            <div className="text-slate-500">{t.trip_date}</div>
                          </TableCell>
                          <TableCell className="text-xs">
                            {t.from_location} &rarr; {t.to_location}
                          </TableCell>
                          <TableCell className="text-xs">{t.transporter_name}</TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(t.fair)}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(t.comi_ext)}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(t.advance)}
                          </TableCell>
                          <TableCell className="text-right text-xs font-medium">
                            {fmtINR(t.balance)}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(t.dr_advance_total)}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(t.uria)}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(t.toll_ext)}
                          </TableCell>
                          <TableCell
                            className={`text-right text-xs font-bold ${
                              t.trip_profit_loss >= 0
                                ? "text-emerald-700"
                                : "text-red-600"
                            }`}
                          >
                            {fmtINR(t.trip_profit_loss)}
                          </TableCell>
                          <TableCell>
                            {t.cycle_label ? (
                              <Badge variant="outline" className="text-[10px]">
                                {t.cycle_label}
                              </Badge>
                            ) : (
                              <span className="text-xs text-slate-400">—</span>
                            )}
                          </TableCell>
                          {canWrite && (
                            <TableCell className="text-right">
                              <Button
                                variant="ghost"
                                size="sm"
                                title="Add Driver Advance Tranche"
                                onClick={() => {
                                  setDrForm({
                                    amount: "",
                                    pay_date: new Date().toISOString().slice(0, 10),
                                    notes: "",
                                  });
                                  setFormError(null);
                                  setDrDialog({ open: true, trip: t });
                                }}
                              >
                                <Wallet className="h-3.5 w-3.5" />
                              </Button>
                            </TableCell>
                          )}
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Cycles Tab */}
          <TabsContent value="cycles">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Round-Trip Odometer &amp; Driver +/- Settlements
                </CardTitle>
                <CardDescription>
                  Driver +/- = (End KM - Start KM) × KM Rate - Diesel Deduction +
                  Bhatta/Adjustments
                </CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Cycle Label</TableHead>
                      <TableHead>Trips</TableHead>
                      <TableHead className="text-right">Start KM</TableHead>
                      <TableHead className="text-right">End KM</TableHead>
                      <TableHead className="text-right">Total KM</TableHead>
                      <TableHead className="text-right">KM* (₹/km)</TableHead>
                      <TableHead className="text-right">Diesel</TableHead>
                      <TableHead className="text-right">Adj/Bhatta</TableHead>
                      <TableHead className="text-right">Driver +/-</TableHead>
                      <TableHead>Note</TableHead>
                      <TableHead className="text-right">Slip</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {cycles.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={11} className="text-center text-slate-500">
                          No round-trip cycles created yet.
                        </TableCell>
                      </TableRow>
                    ) : (
                      cycles.map((c) => (
                        <TableRow key={c.id}>
                          <TableCell className="font-semibold text-xs">
                            {c.cycle_label}
                          </TableCell>
                          <TableCell className="text-xs">
                            {c.trip_s_nos.map((s) => `#${s}`).join(", ")}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {c.start_km.toLocaleString()}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {c.end_km.toLocaleString()}
                          </TableCell>
                          <TableCell className="text-right text-xs font-medium">
                            {c.total_km.toLocaleString()}
                          </TableCell>
                          <TableCell className="text-right text-xs">
                            {fmtINR(c.km_amount)}{" "}
                            <span className="text-[10px] text-slate-400">
                              (₹{c.km_rate})
                            </span>
                          </TableCell>
                          <TableCell className="text-right text-xs text-red-600">
                            -{fmtINR(c.diesel_deduction)}
                          </TableCell>
                          <TableCell className="text-right text-xs text-emerald-700">
                            +{fmtINR(c.adjustment_amount)}
                          </TableCell>
                          <TableCell className="text-right text-xs font-bold">
                            {fmtINR(c.driver_settlement_amount)}
                          </TableCell>
                          <TableCell className="text-xs text-slate-600">
                            {c.settlement_note || "—"}
                          </TableCell>
                          <TableCell className="text-right">
                            <Button
                              variant="ghost"
                              size="sm"
                              title="Open Driver Settlement Slip PDF"
                              onClick={() =>
                                openProtectedPdf(
                                  `/reports/pdf/driver-cycle/${c.id}`,
                                  `driver_cycle_${c.vehicle_no}.pdf`
                                )
                              }
                            >
                              <FileText className="h-3.5 w-3.5" />
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Expenses Tab */}
          <TabsContent value="expenses">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-base">
                    EMI &amp; Vehicle Overheads
                  </CardTitle>
                  <CardDescription>
                    Dedicated tracking for EMI, Insurance, GPS, Service, Repair,
                    Permit &amp; Tax.
                  </CardDescription>
                </div>
                {canWrite && (
                  <Button
                    size="sm"
                    onClick={openExpenseModal}
                    className="bg-blue-600 hover:bg-blue-700"
                  >
                    <ReceiptIndianRupee className="mr-1.5 h-4 w-4" />
                    Add Expense / EMI
                  </Button>
                )}
              </CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Date</TableHead>
                      <TableHead>Category</TableHead>
                      <TableHead>Description</TableHead>
                      <TableHead className="text-right">Amount</TableHead>
                      {canWrite && <TableHead className="text-right">Action</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {expenses.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={5} className="text-center text-slate-500">
                          No EMI or overhead expenses recorded yet.
                        </TableCell>
                      </TableRow>
                    ) : (
                      expenses.map((ex) => (
                        <TableRow key={ex.id}>
                          <TableCell className="text-xs">{ex.expense_date}</TableCell>
                          <TableCell>
                            <Badge variant="outline" className="text-[10px]">
                              {ex.category}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-xs">{ex.description}</TableCell>
                          <TableCell className="text-right text-xs font-semibold">
                            {fmtINR(ex.amount)}
                          </TableCell>
                          {canWrite && (
                            <TableCell className="text-right">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={async () => {
                                  await deleteExpenseApi(ex.id);
                                  await reloadVehicleData();
                                }}
                              >
                                <Trash2 className="h-3.5 w-3.5 text-red-500" />
                              </Button>
                            </TableCell>
                          )}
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

      {/* New Trip Dialog */}
      <Dialog open={tripDialog} onOpenChange={setTripDialog}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Truck className="h-4 w-4 text-blue-600" />
              New Trip for {selectedVehicle}
            </DialogTitle>
            <DialogDescription>FY {fy}</DialogDescription>
            <VehicleAutoInfo
              vehicle={vehicles.find((v) => v.vehicle_no === selectedVehicle)}
            />
          </DialogHeader>
          <form onSubmit={saveTrip} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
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
              <div>
                <Label className="text-xs">From *</Label>
                <Input
                  value={tripForm.from_location}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, from_location: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">To *</Label>
                <Input
                  value={tripForm.to_location}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, to_location: e.target.value })
                  }
                  required
                />
              </div>
              <div className="sm:col-span-3">
                <Label className="text-xs">Transporter *</Label>
                <SuggestionInput
                  value={tripForm.transporter_name}
                  onChange={(val) =>
                    setTripForm((prev) => ({ ...prev, transporter_name: val }))
                  }
                  options={toPartyOptions(transporters)}
                  placeholder="Baba Jasnath / SKCM GGN"
                  required
                />
                <PartyAutoInfo
                  party={transporters.find(
                    (p) =>
                      p.name.toLowerCase() ===
                      tripForm.transporter_name.trim().toLowerCase()
                  )}
                  labelPrefix="Transporter"
                />
              </div>
              <div>
                <Label className="text-xs">Fair (₹) *</Label>
                <Input
                  type="number"
                  min={0}
                  value={tripForm.fair}
                  onChange={(e) => setTripForm({ ...tripForm, fair: e.target.value })}
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Comi+Ext (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={tripForm.comi_ext}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, comi_ext: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Party Advance (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={tripForm.advance}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, advance: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Dr Advance (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={tripForm.dr_advance}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, dr_advance: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Uria (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={tripForm.uria}
                  onChange={(e) => setTripForm({ ...tripForm, uria: e.target.value })}
                />
              </div>
              <div>
                <Label className="text-xs">Toll &amp; Ext (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={tripForm.toll_ext}
                  onChange={(e) =>
                    setTripForm({ ...tripForm, toll_ext: e.target.value })
                  }
                />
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
                {saving ? "Saving..." : "Create Trip"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Add Dr Advance Dialog */}
      <Dialog
        open={drDialog.open}
        onOpenChange={(open) => setDrDialog({ ...drDialog, open })}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Driver Advance — Trip #{drDialog.trip?.s_no}</DialogTitle>
          </DialogHeader>
          <form onSubmit={saveDrAdvance} className="space-y-3">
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
                  value={drForm.amount}
                  onChange={(e) => setDrForm({ ...drForm, amount: e.target.value })}
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Date</Label>
                <Input
                  type="date"
                  value={drForm.pay_date}
                  onChange={(e) => setDrForm({ ...drForm, pay_date: e.target.value })}
                />
              </div>
            </div>
            <div>
              <Label className="text-xs">Notes</Label>
              <Input
                value={drForm.notes}
                onChange={(e) => setDrForm({ ...drForm, notes: e.target.value })}
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setDrDialog({ open: false, trip: null })}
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

      {/* Group Round-Trip Cycle Dialog */}
      <Dialog open={cycleDialog} onOpenChange={setCycleDialog}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>Create Round-Trip Cycle ({selectedTripIds.length} trips)</DialogTitle>
            <DialogDescription>
              Driver +/- = (End KM - Start KM) × KM Rate - Diesel + Bhatta/Adj
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={saveCycle} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Cycle Label *</Label>
                <Input
                  value={cycleForm.cycle_label}
                  onChange={(e) =>
                    setCycleForm({ ...cycleForm, cycle_label: e.target.value })
                  }
                  placeholder="15=95"
                  required
                />
              </div>
              <div>
                <Label className="text-xs">KM Rate (₹/km)</Label>
                <Input
                  type="number"
                  step="0.5"
                  value={cycleForm.km_rate}
                  onChange={(e) =>
                    setCycleForm({ ...cycleForm, km_rate: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Start KM *</Label>
                <Input
                  type="number"
                  value={cycleForm.start_km}
                  onChange={(e) =>
                    setCycleForm({ ...cycleForm, start_km: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">End KM *</Label>
                <Input
                  type="number"
                  value={cycleForm.end_km}
                  onChange={(e) =>
                    setCycleForm({ ...cycleForm, end_km: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Diesel Deduction (₹)</Label>
                <Input
                  type="number"
                  value={cycleForm.diesel_deduction}
                  onChange={(e) =>
                    setCycleForm({ ...cycleForm, diesel_deduction: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Bhatta / Adjustment (₹)</Label>
                <Input
                  type="number"
                  value={cycleForm.adjustment_amount}
                  onChange={(e) =>
                    setCycleForm({ ...cycleForm, adjustment_amount: e.target.value })
                  }
                />
              </div>
              <div className="col-span-2">
                <Label className="text-xs">Driver Payout Note</Label>
                <Input
                  value={cycleForm.settlement_note}
                  onChange={(e) =>
                    setCycleForm({ ...cycleForm, settlement_note: e.target.value })
                  }
                  placeholder="e.g. 19000 pay at 28/10/26"
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setCycleDialog(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-emerald-600 hover:bg-emerald-700"
              >
                {saving ? "Saving..." : "Save Cycle"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Add Expense / EMI Dialog */}
      <Dialog open={expDialog} onOpenChange={setExpDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Record Expense / EMI — {selectedVehicle}</DialogTitle>
          </DialogHeader>
          <form onSubmit={saveExpense} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Date *</Label>
                <Input
                  type="date"
                  value={expForm.expense_date}
                  onChange={(e) =>
                    setExpForm({ ...expForm, expense_date: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Category *</Label>
                <Select
                  value={expForm.category}
                  onValueChange={(v) =>
                    v && setExpForm({ ...expForm, category: v as ExpenseCategory })
                  }
                >
                  <SelectTrigger>
                    <SelectValue>
                      {
                        (
                          {
                            EMI: "Monthly EMI",
                            INSURANCE: "Insurance",
                            GPS: "GPS Recharge",
                            SERVICE: "Service / Oil",
                            REPAIR: "Repairs",
                            PERMIT_TAX: "Permit / Tax",
                            OTHER: "Other",
                          } as Record<string, string>
                        )[expForm.category]
                      }
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="EMI">Monthly EMI</SelectItem>
                    <SelectItem value="INSURANCE">Insurance</SelectItem>
                    <SelectItem value="GPS">GPS Recharge</SelectItem>
                    <SelectItem value="SERVICE">Service / Oil</SelectItem>
                    <SelectItem value="REPAIR">Repairs</SelectItem>
                    <SelectItem value="PERMIT_TAX">Permit / Tax</SelectItem>
                    <SelectItem value="OTHER">Other</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div>
              <Label className="text-xs">Description *</Label>
              <Input
                value={expForm.description}
                onChange={(e) =>
                  setExpForm({ ...expForm, description: e.target.value })
                }
                required
              />
            </div>
            <div>
              <Label className="text-xs">Amount (₹) *</Label>
              <Input
                type="number"
                min={0}
                value={expForm.amount}
                onChange={(e) => setExpForm({ ...expForm, amount: e.target.value })}
                required
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setExpDialog(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Save Expense"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
