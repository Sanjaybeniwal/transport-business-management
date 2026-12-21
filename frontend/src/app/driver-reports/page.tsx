"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Calendar,
  FileSpreadsheet,
  FileText,
  Route,
  Search,
  UserCheck,
  Wallet,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import {
  downloadProtectedFile,
  Driver,
  DriverReportResponse,
  getDriverReportApi,
  listDriversApi,
  listVehiclesApi,
  openProtectedPdf,
  Vehicle,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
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
  return `₹${Math.round(n).toLocaleString("en-IN")}`;
}

function fmtMonthLabel(ym: string) {
  if (ym === "ALL") return "All Months";
  const [y, m] = ym.split("-");
  const dt = new Date(Number(y), Number(m) - 1, 1);
  if (Number.isNaN(dt.getTime())) return ym;
  return dt.toLocaleString("en-US", { month: "short", year: "numeric" });
}

export default function DriverReportsPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  const [mode, setMode] = useState<"monthly" | "trip">("monthly");
  const [fy, setFy] = useState("2026-27");
  const [vehicleNo, setVehicleNo] = useState("ALL");
  const [driverId, setDriverId] = useState("ALL");
  const [monthFilter, setMonthFilter] = useState("ALL");
  const [search, setSearch] = useState("");

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [report, setReport] = useState<DriverReportResponse | null>(null);
  const [fetching, setFetching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      listVehiclesApi({ ownership_type: "OWNED_COMMERCIAL" }),
      listDriversApi(),
    ])
      .then(([vList, dList]) => {
        if (!active) return;
        setVehicles(vList);
        setDrivers(dList);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    getDriverReportApi({
      financial_year: fy,
      vehicle_no: vehicleNo,
      driver_id: driverId,
      month: monthFilter,
      search,
    })
      .then((res) => {
        if (!active) return;
        setError(null);
        setFetching(false);
        setReport(res);
      })
      .catch((err) => {
        if (!active) return;
        setFetching(false);
        setError(
          err instanceof Error ? err.message : "Failed to load driver report"
        );
      });
    return () => {
      active = false;
    };
  }, [user, fy, vehicleNo, driverId, monthFilter, search]);

  function buildExportParams(extra?: Record<string, string>) {
    const qs = new URLSearchParams();
    qs.set("financial_year", fy);
    if (vehicleNo !== "ALL") qs.set("vehicle_no", vehicleNo);
    if (driverId !== "ALL") qs.set("driver_id", driverId);
    if (monthFilter !== "ALL") qs.set("month", monthFilter);
    if (search.trim()) qs.set("search", search.trim());
    if (extra) {
      Object.entries(extra).forEach(([k, v]) => qs.set(k, v));
    }
    return qs.toString();
  }

  if (loading || !user) return null;

  const summary = report?.summary;
  const selectedDriverName =
    driverId === "ALL"
      ? "All Drivers"
      : drivers.find((d) => d.id === driverId)?.name || "Driver";

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Header & Filters */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
              <UserCheck className="h-6 w-6 text-blue-600" />
              Driver Reports (Monthly &amp; Trip-Based)
            </h1>
            <p className="text-sm text-slate-500">
              Fetch driver performance, route advances, KM* allowances, diesel
              deductions, bhatta adjustments, and net settlements month-wise or
              trip-wise.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              onClick={() =>
                openProtectedPdf(
                  `/reports/pdf/driver-report?${buildExportParams({ mode })}`,
                  `driver_report_${mode}_${fy}.pdf`
                )
              }
            >
              <FileText className="mr-1.5 h-4 w-4" />
              PDF ({mode === "monthly" ? "Monthly" : "Trip-Based"})
            </Button>
            <Button
              className="bg-emerald-600 hover:bg-emerald-700"
              onClick={() =>
                downloadProtectedFile(
                  `/reports/excel/driver-report?${buildExportParams()}`,
                  `driver_report_${fy}.xlsx`
                )
              }
            >
              <FileSpreadsheet className="mr-1.5 h-4 w-4" />
              Excel Report (.xlsx)
            </Button>
          </div>
        </div>

        {/* Filters Card */}
        <Card>
          <CardContent className="grid gap-3 pt-5 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <p className="mb-1 text-xs font-medium text-slate-500">Search</p>
              <div className="relative">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                <Input
                  placeholder="Driver, route, cycle, S.No..."
                  className="bg-white pl-8"
                  value={search}
                  onChange={(e) => {
                    setFetching(true);
                    setSearch(e.target.value);
                  }}
                />
              </div>
            </div>
            <div>
              <p className="mb-1 text-xs font-medium text-slate-500">Driver</p>
              <Select
                value={driverId}
                onValueChange={(v) => {
                  if (!v) return;
                  setFetching(true);
                  setDriverId(v);
                }}
              >
                <SelectTrigger className="w-full bg-white">
                  <SelectValue>{selectedDriverName}</SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All Drivers</SelectItem>
                  {drivers.map((d) => {
                    const assignedVehs = vehicles
                      .filter((v) => v.assigned_driver_id === d.id)
                      .map((v) => v.vehicle_no);
                    return (
                      <SelectItem key={d.id} value={d.id}>
                        {d.name}
                        {assignedVehs.length > 0
                          ? ` (${assignedVehs.join(", ")})`
                          : ""}
                      </SelectItem>
                    );
                  })}
                </SelectContent>
              </Select>
            </div>

            <div>
              <p className="mb-1 text-xs font-medium text-slate-500">Vehicle</p>
              <Select
                value={vehicleNo}
                onValueChange={(v) => {
                  if (!v) return;
                  setFetching(true);
                  setVehicleNo(v);
                }}
              >
                <SelectTrigger className="w-full bg-white">
                  <SelectValue>
                    {vehicleNo === "ALL" ? "All Owned Vehicles" : vehicleNo}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All Owned Vehicles</SelectItem>
                  {vehicles.map((v) => (
                    <SelectItem key={v.id} value={v.vehicle_no}>
                      {v.vehicle_no}
                      {v.assigned_driver_name ? ` — ${v.assigned_driver_name}` : ""}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div>
              <p className="mb-1 text-xs font-medium text-slate-500">
                Financial Year
              </p>
              <Select
                value={fy}
                onValueChange={(v) => {
                  if (!v) return;
                  setFetching(true);
                  setMonthFilter("ALL");
                  setFy(v);
                }}
              >
                <SelectTrigger className="w-full bg-white">
                  <SelectValue>
                    {fy === "ALL" ? "All FYs" : `FY ${fy}`}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="2026-27">FY 2026-27</SelectItem>
                  <SelectItem value="2025-26">FY 2025-26</SelectItem>
                  <SelectItem value="ALL">All FYs</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div>
              <p className="mb-1 text-xs font-medium text-slate-500">Month</p>
              <Select
                value={monthFilter}
                onValueChange={(v) => {
                  if (!v) return;
                  setFetching(true);
                  setMonthFilter(v);
                }}
              >
                <SelectTrigger className="w-full bg-white">
                  <SelectValue>{fmtMonthLabel(monthFilter)}</SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">All Months</SelectItem>
                  {(report?.available_months || []).map((ym) => (
                    <SelectItem key={ym} value={ym}>
                      {fmtMonthLabel(ym)} ({ym})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </CardContent>
        </Card>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {/* KPI Cards */}
        {summary && (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                  <Route className="h-3.5 w-3.5 text-blue-600" />
                  Trips &amp; Round-Trip Cycles
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold text-slate-900">
                  {summary.trip_count} trips
                </div>
                <p className="text-xs text-slate-500">
                  {summary.cycle_count} cycles • {summary.months_count} active
                  month(s)
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                  <Calendar className="h-3.5 w-3.5 text-amber-600" />
                  Total Odometer &amp; KM*
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold text-slate-900">
                  {summary.total_km.toLocaleString("en-IN")} km
                </div>
                <p className="text-xs text-slate-500">
                  KM* Allowance {fmtINR(summary.km_amount)}
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                  <Wallet className="h-3.5 w-3.5 text-indigo-600" />
                  Route Advances (Dr Adv / Uria / Toll)
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold text-indigo-700">
                  {fmtINR(summary.dr_advance_total)}
                </div>
                <p className="text-xs text-slate-500">
                  Uria {fmtINR(summary.uria_total)} • Toll{" "}
                  {fmtINR(summary.toll_ext_total)}
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                  <UserCheck className="h-3.5 w-3.5 text-emerald-600" />
                  Net Driver +/- Settlement
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold text-emerald-700">
                  {fmtINR(summary.driver_settlement_total)}
                </div>
                <p className="text-xs text-slate-500">
                  Diesel -{fmtINR(summary.diesel_deduction_total)} • Bhatta +
                  {fmtINR(summary.adjustment_total)}
                </p>
              </CardContent>
            </Card>
          </div>
        )}

        {/* Report Mode Tabs */}
        <Tabs
          value={mode}
          onValueChange={(v) => v && setMode(v as "monthly" | "trip")}
          className="space-y-4"
        >
          <TabsList className="bg-white">
            <TabsTrigger value="monthly">
              Monthly Summary ({report?.monthly_rows.length ?? 0})
            </TabsTrigger>
            <TabsTrigger value="trip">
              Trip-Based Ledger ({report?.trip_rows.length ?? 0})
            </TabsTrigger>
          </TabsList>

          {/* Monthly Table */}
          <TabsContent value="monthly">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Monthly Driver Summary {fetching ? "(Loading...)" : ""}
                </CardTitle>
                <CardDescription>
                  Grouped by month &amp; vehicle (click any month&apos;s{" "}
                  <span className="font-semibold">View Trips</span> button to
                  inspect that month trip-by-trip).
                </CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Month</TableHead>
                      <TableHead>Vehicle</TableHead>
                      <TableHead>Assigned Driver</TableHead>
                      <TableHead className="text-right">Trips</TableHead>
                      <TableHead className="text-right">Cycles</TableHead>
                      <TableHead className="text-right">KM</TableHead>
                      <TableHead className="text-right">KM*</TableHead>
                      <TableHead className="text-right">Dr Adv</TableHead>
                      <TableHead className="text-right">Diesel (-)</TableHead>
                      <TableHead className="text-right">Bhatta (+)</TableHead>
                      <TableHead className="text-right">Driver +/-</TableHead>
                      <TableHead className="text-right">Action</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(report?.monthly_rows || []).map((m) => (
                      <TableRow key={`${m.month}-${m.vehicle_no}`}>
                        <TableCell className="font-semibold text-slate-900">
                          {m.month_label}
                        </TableCell>
                        <TableCell>
                          <Badge variant="outline">{m.vehicle_no}</Badge>
                        </TableCell>
                        <TableCell>
                          <div className="font-medium text-slate-900">
                            {m.driver_name}
                          </div>
                          {m.driver_phone && (
                            <div className="text-xs text-slate-500">
                              {m.driver_phone}
                            </div>
                          )}
                          {m.monthly_salary > 0 && (
                            <div className="text-[11px] text-emerald-700">
                              Salary: {fmtINR(m.monthly_salary)}/mo
                            </div>
                          )}
                        </TableCell>
                        <TableCell className="text-right">{m.trip_count}</TableCell>
                        <TableCell className="text-right">{m.cycle_count}</TableCell>
                        <TableCell className="text-right">
                          {m.total_km.toLocaleString("en-IN")}
                        </TableCell>
                        <TableCell className="text-right">
                          {fmtINR(m.km_amount)}
                        </TableCell>
                        <TableCell className="text-right">
                          {fmtINR(m.dr_advance_total)}
                        </TableCell>
                        <TableCell className="text-right text-red-700">
                          {fmtINR(m.diesel_deduction)}
                        </TableCell>
                        <TableCell className="text-right text-emerald-700">
                          {fmtINR(m.adjustment_amount)}
                        </TableCell>
                        <TableCell className="text-right font-semibold text-slate-950">
                          {fmtINR(m.driver_settlement_amount)}
                        </TableCell>
                        <TableCell className="text-right">
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 text-xs"
                            onClick={() => {
                              setMonthFilter(m.month);
                              setVehicleNo(m.vehicle_no);
                              setMode("trip");
                            }}
                          >
                            View Trips →
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                    {(report?.monthly_rows.length ?? 0) === 0 && (
                      <TableRow>
                        <TableCell
                          colSpan={12}
                          className="py-8 text-center text-sm text-slate-500"
                        >
                          No driver trips found for the selected filters.
                        </TableCell>
                      </TableRow>
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Trip-Based Table */}
          <TabsContent value="trip">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Trip-Based Driver Ledger {fetching ? "(Loading...)" : ""}
                </CardTitle>
                <CardDescription>
                  Every trip with driver route advances, Uria/Toll, and round-trip
                  cycle settlement (shown on each cycle&apos;s closing leg so totals
                  never double-count).
                </CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>S.No</TableHead>
                      <TableHead>Date</TableHead>
                      <TableHead>Vehicle / Driver</TableHead>
                      <TableHead>Route</TableHead>
                      <TableHead className="text-right">Dr Advance</TableHead>
                      <TableHead className="text-right">Uria</TableHead>
                      <TableHead className="text-right">Toll &amp; Ext</TableHead>
                      <TableHead>Cycle</TableHead>
                      <TableHead className="text-right">KM*</TableHead>
                      <TableHead className="text-right">Diesel</TableHead>
                      <TableHead className="text-right">Bhatta</TableHead>
                      <TableHead className="text-right">Driver +/-</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(report?.trip_rows || []).map((tr) => (
                      <TableRow key={tr.trip_id}>
                        <TableCell className="font-semibold">#{tr.s_no}</TableCell>
                        <TableCell>{tr.trip_date}</TableCell>
                        <TableCell>
                          <div className="font-medium text-slate-900">
                            {tr.vehicle_no}
                          </div>
                          <div className="text-xs text-slate-500">
                            {tr.driver_name}
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="font-medium text-slate-900">
                            {tr.from_location} → {tr.to_location}
                          </div>
                          <div className="text-xs text-slate-500">
                            {tr.transporter_name}
                          </div>
                        </TableCell>
                        <TableCell className="text-right">
                          {fmtINR(tr.dr_advance_total)}
                        </TableCell>
                        <TableCell className="text-right">
                          {tr.uria > 0 ? fmtINR(tr.uria) : "—"}
                        </TableCell>
                        <TableCell className="text-right">
                          {tr.toll_ext > 0 ? fmtINR(tr.toll_ext) : "—"}
                        </TableCell>
                        <TableCell>
                          {tr.cycle_label ? (
                            <Badge variant="outline">{tr.cycle_label}</Badge>
                          ) : (
                            "—"
                          )}
                        </TableCell>
                        <TableCell className="text-right">
                          {tr.cycle_km_amount > 0 ? fmtINR(tr.cycle_km_amount) : "—"}
                        </TableCell>
                        <TableCell className="text-right">
                          {tr.cycle_diesel_deduction > 0
                            ? fmtINR(tr.cycle_diesel_deduction)
                            : "—"}
                        </TableCell>
                        <TableCell className="text-right">
                          {tr.cycle_adjustment_amount !== 0
                            ? fmtINR(tr.cycle_adjustment_amount)
                            : "—"}
                        </TableCell>
                        <TableCell className="text-right font-semibold">
                          {tr.cycle_driver_settlement !== null &&
                          tr.cycle_driver_settlement !== undefined ? (
                            <div>
                              <span className="text-emerald-700">
                                {fmtINR(tr.cycle_driver_settlement)}
                              </span>
                              {tr.settlement_note && (
                                <div className="text-[11px] font-normal text-slate-500">
                                  {tr.settlement_note}
                                </div>
                              )}
                            </div>
                          ) : tr.cycle_label ? (
                            <span className="text-xs font-normal text-slate-400">
                              in {tr.cycle_label}
                            </span>
                          ) : (
                            "—"
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                    {(report?.trip_rows.length ?? 0) === 0 && (
                      <TableRow>
                        <TableCell
                          colSpan={12}
                          className="py-8 text-center text-sm text-slate-500"
                        >
                          No trips match the selected filters.
                        </TableCell>
                      </TableRow>
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </AppShell>
  );
}
