"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { BarChart3, FileText, Settings2 } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { AssignedDriverBanner } from "@/components/master-badges";
import {
  getVehiclePnLApi,
  listVehiclesApi,
  openProtectedPdf,
  upsertBaselineApi,
  Vehicle,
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

export default function PnLPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const canEditBaseline = Boolean(
    user && (user.role === "admin" || user.role === "accounts")
  );

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selectedVehicle, setSelectedVehicle] = useState("MH04MR6328");
  const [fy, setFy] = useState("2026-27");
  const [pnl, setPnl] = useState<VehiclePnLResponse | null>(null);

  const [baseDialog, setBaseDialog] = useState(false);
  const [baseForm, setBaseForm] = useState({
    financial_year: "2025-26",
    fair_total: "0",
    comi_ext_total: "0",
    advance_total: "0",
    balance_total: "0",
    dr_advance_total: "0",
    uria_total: "0",
    toll_ext_total: "0",
    emi_total: "0",
    emi_count: "0",
    driver_plus_minus_total: "0",
    overheads_total: "0",
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    listVehiclesApi({ ownership_type: "OWNED_COMMERCIAL" })
      .then((list) => {
        if (!active) return;
        setVehicles(list);
        if (list.length > 0) {
          setSelectedVehicle((prev) =>
            list.some((v) => v.vehicle_no === prev) ? prev : list[0].vehicle_no
          );
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  const reloadPnL = useCallback(async () => {
    if (!user || !selectedVehicle) return;
    const res = await getVehiclePnLApi(selectedVehicle, fy);
    setPnl(res);
  }, [user, selectedVehicle, fy]);

  useEffect(() => {
    if (!user || !selectedVehicle) return;
    let active = true;
    getVehiclePnLApi(selectedVehicle, fy)
      .then((res) => {
        if (active) setPnl(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, selectedVehicle, fy]);

  async function saveBaseline(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await upsertBaselineApi({
        vehicle_no: selectedVehicle,
        financial_year: baseForm.financial_year,
        fair_total: Number(baseForm.fair_total || 0),
        comi_ext_total: Number(baseForm.comi_ext_total || 0),
        advance_total: Number(baseForm.advance_total || 0),
        balance_total: Number(baseForm.balance_total || 0),
        dr_advance_total: Number(baseForm.dr_advance_total || 0),
        uria_total: Number(baseForm.uria_total || 0),
        toll_ext_total: Number(baseForm.toll_ext_total || 0),
        emi_total: Number(baseForm.emi_total || 0),
        emi_count: Number(baseForm.emi_count || 0),
        driver_plus_minus_total: Number(baseForm.driver_plus_minus_total || 0),
        overheads_total: Number(baseForm.overheads_total || 0),
      });
      setBaseDialog(false);
      await reloadPnL();
    } finally {
      setSaving(false);
    }
  }

  if (loading || !user) return null;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Vehicle-Wise Profit &amp; Loss (P&amp;L)
            </h1>
            <p className="text-sm text-slate-500">
              Multi-year P&amp;L combining opening FY baselines, live trips, EMI
              installment counts, Driver +/-, and vehicle overheads.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select
              value={selectedVehicle}
              onValueChange={(v) => v && setSelectedVehicle(v)}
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
              <SelectTrigger className="w-36 bg-white">
                <SelectValue>
                  {fy === "TILL_TODAY" ? "Till Today" : `FY ${fy}`}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="2026-27">FY 2026-27</SelectItem>
                <SelectItem value="2025-26">FY 2025-26</SelectItem>
                <SelectItem value="TILL_TODAY">Till Today</SelectItem>
              </SelectContent>
            </Select>
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                openProtectedPdf(
                  `/reports/pdf/vehicle-pnl?vehicle_no=${encodeURIComponent(
                    selectedVehicle
                  )}&financial_year=${encodeURIComponent(fy)}`,
                  `pnl_${selectedVehicle}.pdf`
                )
              }
            >
              <FileText className="mr-1.5 h-4 w-4" />
              PDF
            </Button>
            {canEditBaseline && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => setBaseDialog(true)}
              >
                <Settings2 className="mr-1.5 h-4 w-4" />
                Set FY Baseline
              </Button>
            )}
          </div>
        </div>

        {/* Summary Highlight Cards */}
        <AssignedDriverBanner
          vehicle={vehicles.find((v) => v.vehicle_no === selectedVehicle)}
        />
        <div className="grid gap-4 md:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                {pnl?.selected_fy.label || fy} Net P&amp;L
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div
                className={`text-2xl font-bold ${
                  (pnl?.selected_fy.net_profit_loss ?? 0) >= 0
                    ? "text-emerald-700"
                    : "text-red-600"
                }`}
              >
                {fmtINR(pnl?.selected_fy.net_profit_loss ?? 0)}
              </div>
              <p className="text-xs text-slate-500">
                Trip P&amp;L: {fmtINR(pnl?.selected_fy.trip_profit_loss_total ?? 0)}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Cumulative Till Today Net P&amp;L
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div
                className={`text-2xl font-bold ${
                  (pnl?.till_today.net_profit_loss ?? 0) >= 0
                    ? "text-emerald-700"
                    : "text-red-600"
                }`}
              >
                {fmtINR(pnl?.till_today.net_profit_loss ?? 0)}
              </div>
              <p className="text-xs text-slate-500">
                Total EMIs Paid: {pnl?.till_today.emi_count ?? 0}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Monthly EMI / KM Rate
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-slate-900">
                {pnl?.monthly_emi ? fmtINR(pnl.monthly_emi) : "—"}
              </div>
              <p className="text-xs text-slate-500">
                Configured KM Rate: ₹{pnl?.km_rate ?? 18}/km
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-xs font-medium text-slate-500">
                Receivable Balance ({pnl?.selected_fy.label || fy})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-blue-700">
                {fmtINR(pnl?.selected_fy.balance_total ?? 0)}
              </div>
              <p className="text-xs text-slate-500">
                Fair {fmtINR(pnl?.selected_fy.fair_total ?? 0)}
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Multi-FY Comparison Table */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <BarChart3 className="h-4 w-4 text-blue-600" />
              {selectedVehicle} — Financial Year P&amp;L Breakdown
            </CardTitle>
            <CardDescription>
              Net P&amp;L = Trip Profit/loss - EMI - Driver +/- - Vehicle Overheads
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Period</TableHead>
                  <TableHead className="text-right">Fair</TableHead>
                  <TableHead className="text-right">Comi+Ext</TableHead>
                  <TableHead className="text-right">Dr Adv</TableHead>
                  <TableHead className="text-right">Uria</TableHead>
                  <TableHead className="text-right">Toll&amp;Ext</TableHead>
                  <TableHead className="text-right">Trip P&amp;L</TableHead>
                  <TableHead className="text-right">EMI (Count)</TableHead>
                  <TableHead className="text-right">Driver +/-</TableHead>
                  <TableHead className="text-right">Overheads</TableHead>
                  <TableHead className="text-right">Net P&amp;L</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {pnl && (
                  <>
                    <TableRow className="bg-blue-50/50 font-semibold">
                      <TableCell>
                        <Badge>{pnl.till_today.label}</Badge>
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.fair_total)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.comi_ext_total)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.dr_advance_total)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.uria_total)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.toll_ext_total)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.trip_profit_loss_total)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.emi_total)} ({pnl.till_today.emi_count})
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.driver_plus_minus_total)}
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {fmtINR(pnl.till_today.overheads_total)}
                      </TableCell>
                      <TableCell
                        className={`text-right text-xs font-bold ${
                          pnl.till_today.net_profit_loss >= 0
                            ? "text-emerald-700"
                            : "text-red-600"
                        }`}
                      >
                        {fmtINR(pnl.till_today.net_profit_loss)}
                      </TableCell>
                    </TableRow>
                    {pnl.by_fy.map((row) => (
                      <TableRow key={row.label}>
                        <TableCell className="text-xs font-medium">
                          {row.label}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.fair_total)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.comi_ext_total)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.dr_advance_total)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.uria_total)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.toll_ext_total)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.trip_profit_loss_total)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.emi_total)} ({row.emi_count})
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.driver_plus_minus_total)}
                        </TableCell>
                        <TableCell className="text-right text-xs">
                          {fmtINR(row.overheads_total)}
                        </TableCell>
                        <TableCell
                          className={`text-right text-xs font-semibold ${
                            row.net_profit_loss >= 0
                              ? "text-emerald-700"
                              : "text-red-600"
                          }`}
                        >
                          {fmtINR(row.net_profit_loss)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </>
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </div>

      {/* FY Baseline Dialog */}
      <Dialog open={baseDialog} onOpenChange={setBaseDialog}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>
              Set Prior-FY Baseline — {selectedVehicle}
            </DialogTitle>
            <DialogDescription>
              Store historical closed-FY totals (e.g. FY 2025-26) for Till Today
              rollups.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={saveBaseline} className="space-y-3">
            <div className="grid grid-cols-3 gap-3">
              <div>
                <Label className="text-xs">Financial Year</Label>
                <Input
                  value={baseForm.financial_year}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, financial_year: e.target.value })
                  }
                  required
                />
              </div>
              <div>
                <Label className="text-xs">Fair Total</Label>
                <Input
                  type="number"
                  value={baseForm.fair_total}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, fair_total: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Comi+Ext</Label>
                <Input
                  type="number"
                  value={baseForm.comi_ext_total}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, comi_ext_total: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Dr Advance</Label>
                <Input
                  type="number"
                  value={baseForm.dr_advance_total}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, dr_advance_total: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Uria</Label>
                <Input
                  type="number"
                  value={baseForm.uria_total}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, uria_total: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Toll &amp; Ext</Label>
                <Input
                  type="number"
                  value={baseForm.toll_ext_total}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, toll_ext_total: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">EMI Total</Label>
                <Input
                  type="number"
                  value={baseForm.emi_total}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, emi_total: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">EMI Count</Label>
                <Input
                  type="number"
                  value={baseForm.emi_count}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, emi_count: e.target.value })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Driver +/- Total</Label>
                <Input
                  type="number"
                  value={baseForm.driver_plus_minus_total}
                  onChange={(e) =>
                    setBaseForm({
                      ...baseForm,
                      driver_plus_minus_total: e.target.value,
                    })
                  }
                />
              </div>
              <div>
                <Label className="text-xs">Overheads Total</Label>
                <Input
                  type="number"
                  value={baseForm.overheads_total}
                  onChange={(e) =>
                    setBaseForm({ ...baseForm, overheads_total: e.target.value })
                  }
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setBaseDialog(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Save Baseline"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
