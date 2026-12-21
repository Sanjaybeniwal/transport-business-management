"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Fuel,
  Plus,
  QrCode,
  Trash2,
  CreditCard,
  Link2,
  Search,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { FilteredExportButtons } from "@/components/export-buttons";
import { SuggestionInput } from "@/components/suggestion-input";
import { toVehicleOptions, VehicleAutoInfo } from "@/components/master-badges";
import {
  BrokerageTrip,
  createPumpApi,
  createPumpTxApi,
  deletePumpTxApi,
  downloadManagerExportApi,
  FuelLedgerResponse,
  FuelPump,
  FuelTxType,
  getApiOrigin,
  listBrokerageTripsApi,
  listPumpsApi,
  listPumpTxsApi,
  listVehiclesApi,
  updatePumpApi,
  uploadPumpQrApi,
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

export default function PumpPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const canWrite = Boolean(user && user.role !== "viewer");

  const [pumps, setPumps] = useState<FuelPump[]>([]);
  const [selectedPumpId, setSelectedPumpId] = useState<string>("");
  const [ledger, setLedger] = useState<FuelLedgerResponse | null>(null);
  const [pumpSearch, setPumpSearch] = useState("");
  const [txTypeFilter, setTxTypeFilter] = useState("ALL");
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [brokerageTrips, setBrokerageTrips] = useState<BrokerageTrip[]>([]);

  const [pumpDialog, setPumpDialog] = useState(false);
  const [pumpForm, setPumpForm] = useState({ name: "", opening_balance: "0" });

  const [openBalDialog, setOpenBalDialog] = useState(false);
  const [openBalVal, setOpenBalVal] = useState("0");

  const [txDialog, setTxDialog] = useState<{
    open: boolean;
    txType: FuelTxType;
  }>({ open: false, txType: "DIESEL_FILL" });
  const [txForm, setTxForm] = useState({
    tx_date: "",
    vehicle_no: "",
    quantity_liters: "",
    amount: "",
    linked_brokerage_trip_id: "NONE",
  });

  const [qrDialog, setQrDialog] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  const reloadPumps = useCallback(async (preferredId?: string) => {
    const list = await listPumpsApi();
    setPumps(list);
    const nextId = preferredId || list[0]?.id || "";
    if (nextId) {
      setSelectedPumpId(nextId);
      const data = await listPumpTxsApi(nextId, {
        search: pumpSearch,
        tx_type: txTypeFilter,
      });
      setLedger(data);
    }
  }, [pumpSearch, txTypeFilter]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      listPumpsApi(),
      listVehiclesApi(),
      listBrokerageTripsApi({ financial_year: "2026-27" }),
    ])
      .then(async ([pList, vList, bRes]) => {
        if (!active) return;
        setPumps(pList);
        setVehicles(vList);
        setBrokerageTrips(bRes.items);
        if (pList.length > 0) {
          setSelectedPumpId(pList[0].id);
          const l = await listPumpTxsApi(pList[0].id);
          if (active) setLedger(l);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  useEffect(() => {
    if (!user || !selectedPumpId) return;
    let active = true;
    listPumpTxsApi(selectedPumpId, {
      search: pumpSearch,
      tx_type: txTypeFilter,
    })
      .then((res) => {
        if (active) setLedger(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, selectedPumpId, pumpSearch, txTypeFilter]);

  async function handleCreatePump(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const created = await createPumpApi({
        name: pumpForm.name,
        opening_balance: Number(pumpForm.opening_balance || 0),
      });
      setPumpDialog(false);
      await reloadPumps(created.id);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create pump");
    } finally {
      setSaving(false);
    }
  }

  async function handleUpdateOpeningBal(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedPumpId) return;
    setSaving(true);
    try {
      await updatePumpApi(selectedPumpId, {
        opening_balance: Number(openBalVal || 0),
      });
      setOpenBalDialog(false);
      await reloadPumps(selectedPumpId);
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveTx(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedPumpId) return;
    setSaving(true);
    setFormError(null);
    try {
      const amt = Number(txForm.amount);
      await createPumpTxApi(selectedPumpId, {
        tx_date: txForm.tx_date,
        tx_type: txDialog.txType,
        vehicle_no:
          txDialog.txType === "DIESEL_FILL" ? txForm.vehicle_no : undefined,
        description: txDialog.txType === "CREDIT_PAYMENT" ? "Cred Pay" : undefined,
        quantity_liters:
          txDialog.txType === "DIESEL_FILL"
            ? Number(txForm.quantity_liters || 0)
            : 0,
        credit_amount: txDialog.txType === "CREDIT_PAYMENT" ? amt : 0,
        diesel_amount: txDialog.txType === "DIESEL_FILL" ? amt : 0,
        linked_brokerage_trip_id:
          txDialog.txType === "DIESEL_FILL" &&
          txForm.linked_brokerage_trip_id !== "NONE"
            ? txForm.linked_brokerage_trip_id
            : null,
      });
      setTxDialog({ open: false, txType: "DIESEL_FILL" });
      await reloadPumps(selectedPumpId);
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Failed to record transaction"
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleQrUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !selectedPumpId) return;
    await uploadPumpQrApi(selectedPumpId, file);
    await reloadPumps(selectedPumpId);
  }

  if (loading || !user) return null;

  const activePump = ledger?.pump || pumps.find((p) => p.id === selectedPumpId);
  const summary = ledger?.summary;
  const totalCreditPool = Math.max(
    1,
    (summary?.opening_balance ?? 0) + (summary?.total_credit ?? 0)
  );
  const creditUsedPct = Math.min(
    100,
    Math.round(((summary?.total_diesel ?? 0) / totalCreditPool) * 100)
  );
  const linkedTrip = brokerageTrips.find(
    (t) => t.id === txForm.linked_brokerage_trip_id
  );
  const matchedPumpVehicle = vehicles.find(
    (v) => v.vehicle_no === txForm.vehicle_no.trim().toUpperCase()
  );
  const sortedTripsForVehicle = [...brokerageTrips].sort((a, b) => {
    const q = txForm.vehicle_no.trim().toUpperCase();
    const aMatch = q && a.vehicle_no === q ? 1 : 0;
    const bMatch = q && b.vehicle_no === q ? 1 : 0;
    return bMatch - aMatch;
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Fuel Pump &amp; Diesel Ledger
            </h1>
            <p className="text-sm text-slate-500">
              Track pump credit deposits (Cred Pay), diesel fills, chronological
              running balances, QR payment codes, and #OP trip advance links.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {pumps.length > 0 && (
              <Select
                value={selectedPumpId}
                onValueChange={(v) => v && setSelectedPumpId(v)}
              >
                <SelectTrigger className="w-64 bg-white font-semibold shadow-xs">
                  <SelectValue placeholder="Select fuel pump">
                    {activePump?.name || "Select fuel pump"}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  {pumps.map((p) => (
                    <SelectItem key={p.id} value={p.id}>
                      {p.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
            {canWrite && (
              <Button
                variant="outline"
                size="sm"
                className="bg-white shadow-xs"
                onClick={() => {
                  setPumpForm({ name: "Hamsafer Indian Oil Pump", opening_balance: "0" });
                  setFormError(null);
                  setPumpDialog(true);
                }}
              >
                <Plus className="mr-1.5 h-4 w-4" />
                New Pump
              </Button>
            )}
          </div>
        </div>

        {/* Summary KPIs */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="border-l-4 border-l-slate-400">
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                Opening Balance
              </CardTitle>
            </CardHeader>
            <CardContent className="flex items-center justify-between gap-2">
              <div className="text-xl font-bold tabular-nums text-slate-900 xl:text-2xl">
                {fmtINR(summary?.opening_balance ?? 0)}
              </div>
              {canWrite && activePump && (
                <Button
                  variant="outline"
                  size="sm"
                  className="h-7 px-2.5 text-xs text-blue-600"
                  onClick={() => {
                    setOpenBalVal(String(activePump.opening_balance));
                    setOpenBalDialog(true);
                  }}
                >
                  Edit
                </Button>
              )}
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-emerald-500">
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                Total Credit Paid
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold tabular-nums text-emerald-700 xl:text-2xl">
                {fmtINR(summary?.total_credit ?? 0)}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                Advance deposits (Cred Pay)
              </p>
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-amber-500">
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                Total Diesel Purchased
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold tabular-nums text-amber-700 xl:text-2xl">
                {fmtINR(summary?.total_diesel ?? 0)}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                {(summary?.total_liters ?? 0).toLocaleString("en-IN")} Liters fueled
              </p>
            </CardContent>
          </Card>

          <Card
            className={`border-l-4 ${
              (summary?.closing_balance ?? 0) >= 0
                ? "border-l-blue-600"
                : "border-l-red-500"
            }`}
          >
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                Closing Pump Balance
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div
                className={`text-xl font-bold tabular-nums xl:text-2xl ${
                  (summary?.closing_balance ?? 0) >= 0
                    ? "text-blue-700"
                    : "text-red-600"
                }`}
              >
                {fmtINR(summary?.closing_balance ?? 0)}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                {(summary?.closing_balance ?? 0) >= 0
                  ? "Credit available at pump"
                  : "Payable to pump"}
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Action Bar & Ledger Table */}
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <CardTitle className="flex items-center gap-2 text-base font-semibold">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                  <Fuel className="h-4 w-4" />
                </span>
                {activePump ? activePump.name : "Select or create a fuel pump"}
              </CardTitle>
              <CardDescription className="mt-1">
                Chronological ledger with automatic running balance calculation.
              </CardDescription>
            </div>
            {activePump && (
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative w-52">
                  <Search className="absolute left-2.5 top-2 h-4 w-4 text-slate-400" />
                  <Input
                    placeholder="Search vehicle, Cred Pay..."
                    className="h-8 pl-8 text-xs"
                    value={pumpSearch}
                    onChange={(e) => setPumpSearch(e.target.value)}
                  />
                </div>
                <Select
                  value={txTypeFilter}
                  onValueChange={(v) => v && setTxTypeFilter(v)}
                >
                  <SelectTrigger className="h-8 w-36 text-xs">
                    <SelectValue>
                      {txTypeFilter === "ALL"
                        ? "All Types"
                        : txTypeFilter === "DIESEL_FILL"
                        ? "Diesel Only"
                        : "Cred Pay Only"}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="ALL">All Types</SelectItem>
                    <SelectItem value="DIESEL_FILL">Diesel Only</SelectItem>
                    <SelectItem value="CREDIT_PAYMENT">Cred Pay Only</SelectItem>
                  </SelectContent>
                </Select>
                <FilteredExportButtons
                  onExcel={() =>
                    downloadManagerExportApi("pump", "excel", {
                      pump_id: activePump.id,
                      search: pumpSearch,
                      tx_type: txTypeFilter,
                    })
                  }
                  onPdf={() =>
                    downloadManagerExportApi("pump", "pdf", {
                      pump_id: activePump.id,
                      search: pumpSearch,
                      tx_type: txTypeFilter,
                    })
                  }
                />
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setQrDialog(true)}
                >
                  <QrCode className="mr-1.5 h-4 w-4" />
                  Payment QR ({activePump.qr_image_urls.length})
                </Button>
                {canWrite && (
                  <>
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-emerald-200 bg-emerald-50/70 text-emerald-800 hover:bg-emerald-100"
                      onClick={() => {
                        setTxForm({
                          tx_date: new Date().toISOString().slice(0, 10),
                          vehicle_no: "",
                          quantity_liters: "0",
                          amount: "",
                          linked_brokerage_trip_id: "NONE",
                        });
                        setFormError(null);
                        setTxDialog({ open: true, txType: "CREDIT_PAYMENT" });
                      }}
                    >
                      <CreditCard className="mr-1.5 h-4 w-4" />
                      Record Cred Pay
                    </Button>
                    <Button
                      size="sm"
                      className="bg-blue-600 hover:bg-blue-700"
                      onClick={() => {
                        setTxForm({
                          tx_date: new Date().toISOString().slice(0, 10),
                          vehicle_no: "",
                          quantity_liters: "",
                          amount: "",
                          linked_brokerage_trip_id: "NONE",
                        });
                        setFormError(null);
                        setTxDialog({ open: true, txType: "DIESEL_FILL" });
                      }}
                    >
                      <Plus className="mr-1.5 h-4 w-4" />
                      Record Diesel Fill
                    </Button>
                  </>
                )}
              </div>
            )}
          </CardHeader>
          {activePump && (summary?.total_credit ?? 0) > 0 && (
            <div className="border-b border-slate-100 bg-slate-50/60 px-4 py-2.5">
              <div className="mb-1 flex items-center justify-between text-xs text-slate-600">
                <span>
                  Pump Credit Utilization:{" "}
                  <strong className="text-slate-900">{creditUsedPct}%</strong>
                </span>
                <span className="tabular-nums">
                  {fmtINR(summary?.total_diesel ?? 0)} used of{" "}
                  {fmtINR(totalCreditPool)}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className={`h-full rounded-full transition-all ${
                    creditUsedPct > 95 ? "bg-red-500" : "bg-blue-600"
                  }`}
                  style={{ width: `${creditUsedPct}%` }}
                />
              </div>
            </div>
          )}
          <CardContent className="overflow-x-auto pt-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Date</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Vehicle / Details</TableHead>
                  <TableHead className="text-right">Qty (L)</TableHead>
                  <TableHead className="text-right">Cred Pay (+)</TableHead>
                  <TableHead className="text-right">Diesel (-)</TableHead>
                  <TableHead className="text-right">Running Balance</TableHead>
                  <TableHead>Link</TableHead>
                  {canWrite && <TableHead className="text-right">Del</TableHead>}
                </TableRow>
              </TableHeader>
              <TableBody>
                {!ledger || ledger.items.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={9} className="py-10 text-center text-slate-500">
                      No fuel transactions recorded yet. Record a Cred Pay deposit or
                      Diesel Fill above.
                    </TableCell>
                  </TableRow>
                ) : (
                  ledger.items.map((tx) => (
                    <TableRow key={tx.id}>
                      <TableCell className="font-mono text-xs text-slate-600">
                        {tx.tx_date}
                      </TableCell>
                      <TableCell>
                        {tx.tx_type === "CREDIT_PAYMENT" ? (
                          <Badge className="bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-50 text-[11px] font-medium">
                            Cred Pay
                          </Badge>
                        ) : (
                          <Badge className="bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-50 text-[11px] font-medium">
                            Diesel Fill
                          </Badge>
                        )}
                      </TableCell>
                      <TableCell className="text-xs font-semibold text-slate-800">
                        {tx.description}
                      </TableCell>
                      <TableCell className="text-right text-xs tabular-nums">
                        {tx.quantity_liters > 0 ? `${tx.quantity_liters} L` : "—"}
                      </TableCell>
                      <TableCell className="text-right text-xs font-medium tabular-nums text-emerald-700">
                        {tx.credit_amount > 0 ? fmtINR(tx.credit_amount) : "—"}
                      </TableCell>
                      <TableCell className="text-right text-xs font-medium tabular-nums text-amber-700">
                        {tx.diesel_amount > 0 ? fmtINR(tx.diesel_amount) : "—"}
                      </TableCell>
                      <TableCell
                        className={`text-right text-xs font-bold tabular-nums ${
                          tx.running_balance >= 0 ? "text-slate-900" : "text-red-600"
                        }`}
                      >
                        {fmtINR(tx.running_balance)}
                      </TableCell>
                      <TableCell>
                        {tx.linked_brokerage_trip_id ? (
                          <Badge
                            variant="outline"
                            className="border-blue-200 bg-blue-50 text-blue-700 text-[10px]"
                          >
                            <Link2 className="mr-1 h-3 w-3" />
                            #OP Adv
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
                            onClick={async () => {
                              await deletePumpTxApi(tx.id);
                              await reloadPumps(selectedPumpId);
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
      </div>

      {/* Create Pump Dialog */}
      <Dialog open={pumpDialog} onOpenChange={setPumpDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Fuel Pump</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreatePump} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div>
              <Label className="text-xs">Pump Name *</Label>
              <Input
                value={pumpForm.name}
                onChange={(e) =>
                  setPumpForm({ ...pumpForm, name: e.target.value })
                }
                required
              />
            </div>
            <div>
              <Label className="text-xs">Opening Credit Balance (₹)</Label>
              <Input
                type="number"
                value={pumpForm.opening_balance}
                onChange={(e) =>
                  setPumpForm({ ...pumpForm, opening_balance: e.target.value })
                }
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setPumpDialog(false)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? "Saving..." : "Create Pump"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Edit Opening Balance Dialog */}
      <Dialog open={openBalDialog} onOpenChange={setOpenBalDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Update Opening Balance</DialogTitle>
            <DialogDescription>
              Recalculates chronological running balances for all entries.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleUpdateOpeningBal} className="space-y-3">
            <div>
              <Label className="text-xs">Opening Balance (₹)</Label>
              <Input
                type="number"
                value={openBalVal}
                onChange={(e) => setOpenBalVal(e.target.value)}
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setOpenBalDialog(false)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                Save
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Record Transaction Dialog */}
      <Dialog
        open={txDialog.open}
        onOpenChange={(open) => setTxDialog({ ...txDialog, open })}
      >
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>
              {txDialog.txType === "CREDIT_PAYMENT"
                ? "Record Credit Payment (Cred Pay)"
                : "Record Diesel Fill"}
            </DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSaveTx} className="space-y-3">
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
                  value={txForm.tx_date}
                  onChange={(e) =>
                    setTxForm({ ...txForm, tx_date: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">
                  {txDialog.txType === "CREDIT_PAYMENT"
                    ? "Credit Amount (₹) *"
                    : "Diesel Amount (₹) *"}
                </Label>
                <Input
                  type="number"
                  min={1}
                  value={txForm.amount}
                  onChange={(e) =>
                    setTxForm({ ...txForm, amount: e.target.value })
                  }
                  required
                />
              </div>
            </div>

            {txDialog.txType === "DIESEL_FILL" && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label className="text-xs">Vehicle No. *</Label>
                    <SuggestionInput
                      uppercase
                      value={txForm.vehicle_no}
                      onChange={(val) =>
                        setTxForm((prev) => ({ ...prev, vehicle_no: val }))
                      }
                      options={toVehicleOptions(vehicles)}
                      placeholder="Enter vehicle number"
                      required
                    />
                    <VehicleAutoInfo vehicle={matchedPumpVehicle} />
                  </div>
                  <div>
                    <Label className="text-xs">Quantity (Liters)</Label>
                    <Input
                      type="number"
                      min={0}
                      step="0.1"
                      value={txForm.quantity_liters}
                      onChange={(e) =>
                        setTxForm({ ...txForm, quantity_liters: e.target.value })
                      }
                    />
                  </div>
                </div>
                <div>
                  <Label className="text-xs">
                    Link to Brokerage Trip (#OP Diesel Advance — Optional)
                  </Label>
                  <Select
                    value={txForm.linked_brokerage_trip_id}
                    onValueChange={(v) =>
                      v && setTxForm({ ...txForm, linked_brokerage_trip_id: v })
                    }
                  >
                    <SelectTrigger className="w-full">
                      <SelectValue placeholder="None">
                        {linkedTrip
                          ? `#${linkedTrip.s_no} • ${linkedTrip.vehicle_no} (${linkedTrip.operator_name})`
                          : "Do not link"}
                      </SelectValue>
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="NONE">Do not link</SelectItem>
                      {sortedTripsForVehicle.map((t) => {
                        const isMatch =
                          txForm.vehicle_no.trim() &&
                          t.vehicle_no === txForm.vehicle_no.trim().toUpperCase();
                        return (
                          <SelectItem key={t.id} value={t.id}>
                            {isMatch ? "★ " : ""}#{t.s_no} • {t.vehicle_no} (
                            {t.trip_date}) • {t.operator_name}
                          </SelectItem>
                        );
                      })}
                    </SelectContent>
                  </Select>
                </div>
              </>
            )}

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setTxDialog({ open: false, txType: "DIESEL_FILL" })}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Save Entry"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* QR Viewer / Upload Dialog */}
      <Dialog open={qrDialog} onOpenChange={setQrDialog}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>Pump Payment QR Codes</DialogTitle>
            <DialogDescription>
              {activePump?.name} — Upload UPI / Pump QR images for fast payments.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            {activePump && activePump.qr_image_urls.length > 0 ? (
              <div className="grid grid-cols-2 gap-3">
                {activePump.qr_image_urls.map((url) => (
                  <div key={url} className="rounded border p-2 text-center">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={`${getApiOrigin()}${url}`}
                      alt="Pump QR"
                      className="mx-auto max-h-48 object-contain"
                    />
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">No QR images uploaded yet.</p>
            )}
            {canWrite && (
              <div>
                <Label className="text-xs">Upload QR Image (PNG / JPG)</Label>
                <Input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={handleQrUpload}
                />
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
