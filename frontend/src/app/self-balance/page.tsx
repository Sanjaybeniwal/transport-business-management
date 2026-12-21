"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Plus, Search, IndianRupee } from "lucide-react";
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
  createSelfBalanceApi,
  downloadManagerExportApi,
  listPartiesApi,
  listSelfBalancesApi,
  listVehiclesApi,
  Party,
  receiveSelfBalanceApi,
  SelfBalanceListResponse,
  SelfBalanceRecord,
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

export default function SelfBalancePage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const canWrite = Boolean(user && user.role !== "viewer");

  const [statusFilter, setStatusFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [data, setData] = useState<SelfBalanceListResponse | null>(null);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [transporters, setTransporters] = useState<Party[]>([]);

  const [addDialog, setAddDialog] = useState(false);
  const [addForm, setAddForm] = useState({
    trip_date: "",
    vehicle_no: "",
    from_location: "",
    to_location: "",
    transporter_name: "",
    fair: "",
    comi_ext: "0",
    advance: "0",
    remarks: "",
  });

  const [recDialog, setRecDialog] = useState<{
    open: boolean;
    row: SelfBalanceRecord | null;
  }>({ open: false, row: null });
  const [recForm, setRecForm] = useState({
    amount_received: "",
    receipt_date: "",
    remarks: "Nil",
    mark_settled: true,
  });

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  const reload = useCallback(async () => {
    if (!user) return;
    const res = await listSelfBalancesApi(statusFilter, search);
    setData(res);
  }, [user, statusFilter, search]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([listVehiclesApi(), listPartiesApi({ party_type: "TRANSPORTER" })])
      .then(([vList, pList]) => {
        if (!active) return;
        setVehicles(vList);
        setTransporters(pList);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    listSelfBalancesApi(statusFilter, search)
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, statusFilter, search]);

  async function saveNew(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      await createSelfBalanceApi({
        trip_date: addForm.trip_date,
        vehicle_no: addForm.vehicle_no,
        from_location: addForm.from_location,
        to_location: addForm.to_location,
        transporter_name: addForm.transporter_name,
        fair: Number(addForm.fair),
        comi_ext: Number(addForm.comi_ext || 0),
        advance: Number(addForm.advance || 0),
        remarks: addForm.remarks || null,
      });
      setAddDialog(false);
      await reload();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to add record");
    } finally {
      setSaving(false);
    }
  }

  async function saveReceive(e: React.FormEvent) {
    e.preventDefault();
    if (!recDialog.row) return;
    setSaving(true);
    setFormError(null);
    try {
      await receiveSelfBalanceApi(recDialog.row.id, {
        amount_received: Number(recForm.amount_received),
        receipt_date: recForm.receipt_date,
        remarks: recForm.remarks || null,
        mark_settled: recForm.mark_settled,
      });
      setRecDialog({ open: false, row: null });
      await reload();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to record payment");
    } finally {
      setSaving(false);
    }
  }

  if (loading || !user) return null;

  const s = data?.summary;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Self Vehicle Balance Recovery
            </h1>
            <p className="text-sm text-slate-500">
              Track historical and legacy receivables for owned vehicles (all rows
              included in totals—no hidden row omissions).
            </p>
          </div>
          {canWrite && (
            <Button
              className="bg-blue-600 hover:bg-blue-700"
              onClick={() => {
                setAddForm({
                  trip_date: new Date().toISOString().slice(0, 10),
                  vehicle_no: vehicles[0]?.vehicle_no || "",
                  from_location: "",
                  to_location: "",
                  transporter_name: "",
                  fair: "",
                  comi_ext: "0",
                  advance: "0",
                  remarks: "",
                });
                setFormError(null);
                setAddDialog(true);
              }}
            >
              <Plus className="mr-1.5 h-4 w-4" />
              Add Balance Record
            </Button>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Total Balance ({s?.total_count ?? 0} rows)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold xl:text-2xl">
                {fmtINR(s?.total_balance ?? 0)}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Total Received
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold text-emerald-700 xl:text-2xl">
                {fmtINR(s?.total_received ?? 0)}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Open Recoverable ({s?.open_count ?? 0} rows)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold text-blue-700 xl:text-2xl">
                {fmtINR(s?.open_difference ?? 0)}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Total Difference (incl. settled)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold text-slate-800 xl:text-2xl">
                {fmtINR(s?.total_difference ?? 0)}
              </div>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="text-base">Balance Ledger</CardTitle>
              <CardDescription>
                Filter open vs settled historical trips.
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-56">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                <Input
                  placeholder="Search vehicle, transporter..."
                  className="pl-8"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <Select
                value={statusFilter}
                onValueChange={(v) => v && setStatusFilter(v)}
              >
                <SelectTrigger className="w-36">
                  <SelectValue>
                    {
                      (
                        {
                          ALL: "All Rows",
                          OPEN: "Open Only",
                          SETTLED: "Settled Only",
                        } as Record<string, string>
                      )[statusFilter]
                    }
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All Rows</SelectItem>
                  <SelectItem value="OPEN">Open Only</SelectItem>
                  <SelectItem value="SETTLED">Settled Only</SelectItem>
                </SelectContent>
              </Select>
              <FilteredExportButtons
                onExcel={() =>
                  downloadManagerExportApi("self_balance", "excel", {
                    status_filter: statusFilter,
                    search,
                  })
                }
                onPdf={() =>
                  downloadManagerExportApi("self_balance", "pdf", {
                    status_filter: statusFilter,
                    search,
                  })
                }
              />
            </div>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>S.No / Date</TableHead>
                  <TableHead>Vehicle / Route</TableHead>
                  <TableHead>Transporter</TableHead>
                  <TableHead className="text-right">Fair</TableHead>
                  <TableHead className="text-right">Comi</TableHead>
                  <TableHead className="text-right">Advance</TableHead>
                  <TableHead className="text-right">Balance</TableHead>
                  <TableHead className="text-right">Rcd</TableHead>
                  <TableHead className="text-right">Diffrence</TableHead>
                  <TableHead>Status</TableHead>
                  {canWrite && <TableHead className="text-right">Action</TableHead>}
                </TableRow>
              </TableHeader>
              <TableBody>
                {!data || data.items.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={11} className="text-center text-slate-500">
                      No records found.
                    </TableCell>
                  </TableRow>
                ) : (
                  data.items.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell className="text-xs">
                        <div className="font-semibold">#{r.s_no}</div>
                        <div className="text-slate-500">{r.trip_date}</div>
                      </TableCell>
                      <TableCell className="text-xs">
                        <div className="font-semibold">{r.vehicle_no}</div>
                        <div className="text-slate-500">
                          {r.from_location} &rarr; {r.to_location}
                        </div>
                      </TableCell>
                      <TableCell className="text-xs">{r.transporter_name}</TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(r.fair)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(r.comi_ext)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(r.advance)}
                      </TableCell>
                      <TableCell className="text-right text-xs font-medium">
                        {fmtINR(r.balance)}
                      </TableCell>
                      <TableCell className="text-right text-xs text-emerald-700">
                        {fmtINR(r.balance_rcd)}
                      </TableCell>
                      <TableCell className="text-right text-xs font-bold">
                        {fmtINR(r.difference)}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={r.is_settled ? "default" : "secondary"}
                          className={
                            r.is_settled ? "bg-emerald-600 text-[10px]" : "text-[10px]"
                          }
                        >
                          {r.is_settled ? r.remarks || "Settled" : "Open"}
                        </Badge>
                      </TableCell>
                      {canWrite && (
                        <TableCell className="text-right">
                          {!r.is_settled && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setRecForm({
                                  amount_received: String(r.difference),
                                  receipt_date: new Date().toISOString().slice(0, 10),
                                  remarks: "Nil",
                                  mark_settled: true,
                                });
                                setFormError(null);
                                setRecDialog({ open: true, row: r });
                              }}
                            >
                              <IndianRupee className="mr-1 h-3.5 w-3.5" />
                              Receive
                            </Button>
                          )}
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

      {/* Add Record Dialog */}
      <Dialog open={addDialog} onOpenChange={setAddDialog}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>Add Self Vehicle Balance Record</DialogTitle>
          </DialogHeader>
          <form onSubmit={saveNew} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Trip Date *</Label>
                <Input
                  type="date"
                  value={addForm.trip_date}
                  onChange={(e) =>
                    setAddForm({ ...addForm, trip_date: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Vehicle No. *</Label>
                <SuggestionInput
                  uppercase
                  value={addForm.vehicle_no}
                  onChange={(val) =>
                    setAddForm((prev) => ({ ...prev, vehicle_no: val }))
                  }
                  options={toVehicleOptions(vehicles)}
                  placeholder="Enter vehicle number"
                  required
                />
                <VehicleAutoInfo
                  vehicle={vehicles.find(
                    (v) => v.vehicle_no === addForm.vehicle_no.trim().toUpperCase()
                  )}
                />
              </div>
              <div>
                <Label className="text-xs">From *</Label>
                <Input
                  value={addForm.from_location}
                  onChange={(e) =>
                    setAddForm({ ...addForm, from_location: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">To *</Label>
                <Input
                  value={addForm.to_location}
                  onChange={(e) =>
                    setAddForm({ ...addForm, to_location: e.target.value })
                  }
                  required
                />
              </div>
              <div className="col-span-2">
                <Label className="text-xs">Transporter *</Label>
                <SuggestionInput
                  value={addForm.transporter_name}
                  onChange={(val) =>
                    setAddForm((prev) => ({ ...prev, transporter_name: val }))
                  }
                  options={toPartyOptions(transporters)}
                  placeholder="Enter transporter name"
                  required
                />
                <PartyAutoInfo
                  party={transporters.find(
                    (p) =>
                      p.name.toLowerCase() ===
                      addForm.transporter_name.trim().toLowerCase()
                  )}
                  labelPrefix="Transporter"
                />
              </div>
              <div>
                <Label className="text-xs">Fair *</Label>
                <Input
                  type="number"
                  value={addForm.fair}
                  onChange={(e) =>
                    setAddForm({ ...addForm, fair: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Comi+Ext</Label>
                <Input
                  type="number"
                  value={addForm.comi_ext}
                  onChange={(e) =>
                    setAddForm({ ...addForm, comi_ext: e.target.value })
                  }
                />
              </div>
              <div className="col-span-2">
                <Label className="text-xs">Advance</Label>
                <Input
                  type="number"
                  value={addForm.advance}
                  onChange={(e) =>
                    setAddForm({ ...addForm, advance: e.target.value })
                  }
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setAddDialog(false)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                Save Record
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Receive Payment Dialog */}
      <Dialog
        open={recDialog.open}
        onOpenChange={(open) => setRecDialog({ ...recDialog, open })}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              Record Recovery Payment — #{recDialog.row?.s_no} (
              {recDialog.row?.vehicle_no})
            </DialogTitle>
            <DialogDescription>
              Remaining Difference: {fmtINR(recDialog.row?.difference ?? 0)}
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={saveReceive} className="space-y-3">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Amount Received (₹) *</Label>
                <Input
                  type="number"
                  min={1}
                  value={recForm.amount_received}
                  onChange={(e) =>
                    setRecForm({ ...recForm, amount_received: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Receipt Date *</Label>
                <Input
                  type="date"
                  value={recForm.receipt_date}
                  onChange={(e) =>
                    setRecForm({ ...recForm, receipt_date: e.target.value })
                  }
                  required
                />
              </div>
            </div>
            <div>
              <Label className="text-xs">Remarks</Label>
              <Input
                value={recForm.remarks}
                onChange={(e) =>
                  setRecForm({ ...recForm, remarks: e.target.value })
                }
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={recForm.mark_settled}
                onChange={(e) =>
                  setRecForm({ ...recForm, mark_settled: e.target.checked })
                }
              />
              Mark row as settled (e.g. Nil / Commission adjusted)
            </label>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setRecDialog({ open: false, row: null })}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-emerald-600 hover:bg-emerald-700"
              >
                Save Payment
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
