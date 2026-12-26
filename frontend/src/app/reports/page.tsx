"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Download,
  FileSpreadsheet,
  FileText,
  Upload,
  CheckCircle2,
  AlertTriangle,
  Trash2,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import {
  DatabaseResetResult,
  downloadProtectedFile,
  ExcelImportResult,
  FuelPump,
  importExcelApi,
  listPumpsApi,
  listVehiclesApi,
  openProtectedPdf,
  resetDatabaseDataApi,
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
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

export default function ReportsPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const canImport = Boolean(
    user && (user.role === "admin" || user.role === "accounts")
  );
  const isAdmin = Boolean(user && user.role === "admin");

  const [fy, setFy] = useState("2026-27");
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [pumps, setPumps] = useState<FuelPump[]>([]);

  const [outSide, setOutSide] = useState("PARTY_RECEIVABLE");
  const [outParty, setOutParty] = useState("");
  const [pnlVeh, setPnlVeh] = useState("");
  const [pumpId, setPumpId] = useState("");

  const [importFile, setImportFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ExcelImportResult | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetConfirmText, setResetConfirmText] = useState("");
  const [includeCreditCards, setIncludeCreditCards] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetResult, setResetResult] = useState<DatabaseResetResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      listVehiclesApi({ ownership_type: "OWNED_COMMERCIAL" }),
      listPumpsApi(),
    ])
      .then(([vList, pList]) => {
        if (!active) return;
        setVehicles(vList);
        setPumps(pList);
        if (vList.length > 0) setPnlVeh(vList[0].vehicle_no);
        if (pList.length > 0) setPumpId(pList[0].id);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  async function handleImport(e: React.FormEvent) {
    e.preventDefault();
    if (!importFile) return;
    setImporting(true);
    setError(null);
    setImportResult(null);
    try {
      const res = await importExcelApi(importFile, fy === "ALL" ? "2026-27" : fy);
      setImportResult(res);
      setResetResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Excel import failed");
    } finally {
      setImporting(false);
    }
  }

  async function handleResetDatabase(e: React.FormEvent) {
    e.preventDefault();
    setResetting(true);
    setError(null);
    try {
      const res = await resetDatabaseDataApi({
        confirm_text: resetConfirmText,
        include_credit_cards: includeCreditCards,
      });
      setResetResult(res);
      setImportResult(null);
      setVehicles([]);
      setPumps([]);
      setPnlVeh("");
      setPumpId("");
      setResetOpen(false);
      setResetConfirmText("");
      setIncludeCreditCards(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Database reset failed");
    } finally {
      setResetting(false);
    }
  }

  async function runDownload(path: string, filename: string) {
    setError(null);
    try {
      if (filename.toLowerCase().endsWith(".pdf") || path.includes("/pdf/")) {
        await openProtectedPdf(path, filename);
      } else {
        await downloadProtectedFile(path, filename);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to open/download file");
    }
  }

  if (loading || !user) return null;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Reports, Excel Export &amp; Workbook Migration
            </h1>
            <p className="text-sm text-slate-500">
              Export formatted OpenPyXL workbooks, import reference Excel data, and
              generate ReportLab PDF statements.
            </p>
          </div>
          <Select value={fy} onValueChange={(v) => v && setFy(v)}>
            <SelectTrigger className="w-36 bg-white">
              <SelectValue>{fy === "ALL" ? "All FYs" : `FY ${fy}`}</SelectValue>
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="2026-27">FY 2026-27</SelectItem>
              <SelectItem value="2025-26">FY 2025-26</SelectItem>
              <SelectItem value="ALL">All FYs</SelectItem>
            </SelectContent>
          </Select>
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Excel Export */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileSpreadsheet className="h-5 w-5 text-emerald-600" />
                Export Complete Excel Workbook (.xlsx)
              </CardTitle>
              <CardDescription>
                Download either the exact 8-sheet Beniwal Logistics 2026-27 backup workbook
                (100% compatible with Excel Import for safe keeping) or the compact
                summary workbook.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2.5">
              <Button
                className="w-full bg-emerald-600 whitespace-normal text-center hover:bg-emerald-700 sm:w-auto"
                onClick={() =>
                  runDownload(
                    `/reports/export-excel?financial_year=${encodeURIComponent(
                      fy
                    )}&format=buts`,
                    `Beniwal_Logistics_${fy}_Backup.xlsx`
                  )
                }
              >
                <Download className="mr-2 h-4 w-4" />
                Download Full Backup (.xlsx)
              </Button>
              <Button
                variant="outline"
                className="w-full whitespace-normal text-center sm:w-auto"
                onClick={() =>
                  runDownload(
                    `/reports/export-excel?financial_year=${encodeURIComponent(fy)}`,
                    `Beniwal_Logistics_${fy}.xlsx`
                  )
                }
              >
                <Download className="mr-2 h-4 w-4" />
                Download Summary Workbook (.xlsx)
              </Button>
            </CardContent>
          </Card>

          {/* Excel Import */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Upload className="h-5 w-5 text-blue-600" />
                Import Excel Workbook (.xlsx)
              </CardTitle>
              <CardDescription>
                Migrate your 2026-27 Excel workbook sheets into MongoDB with automatic anomaly
                checks (filters 12/30/1899 dates &amp; parses multi-tranche formulas).
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!canImport ? (
                <p className="text-xs text-slate-500">
                  Admin or Accounts role required to import workbooks.
                </p>
              ) : (
                <form onSubmit={handleImport} className="space-y-3">
                  <Input
                    type="file"
                    accept=".xlsx"
                    onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                    required
                  />
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="submit"
                      disabled={!importFile || importing}
                      className="bg-blue-600 hover:bg-blue-700"
                    >
                      {importing ? "Importing..." : "Import Workbook"}
                    </Button>
                    {isAdmin && (
                      <Button
                        type="button"
                        variant="outline"
                        className="border-red-300 text-red-700 hover:bg-red-50 hover:text-red-800"
                        onClick={() => {
                          setError(null);
                          setResetConfirmText("");
                          setResetOpen(true);
                        }}
                      >
                        <Trash2 className="mr-1.5 h-4 w-4" />
                        Reset Live Data
                      </Button>
                    )}
                  </div>
                </form>
              )}

              {resetResult && (
                <div className="mt-4 space-y-2 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs">
                  <div className="flex items-center gap-1.5 font-semibold text-amber-900">
                    <CheckCircle2 className="h-4 w-4 text-amber-700" />
                    Database Reset Complete ({resetResult.total_deleted} records deleted)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(resetResult.deleted_counts).map(([k, v]) => (
                      <Badge key={k} variant="outline" className="bg-white">
                        {k}: {v}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {importResult && (
                <div className="mt-4 space-y-2 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs">
                  <div className="flex items-center gap-1.5 font-semibold text-emerald-900">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    Import Reconciliation Summary
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(importResult.counts).map(([k, v]) => (
                      <Badge key={k} variant="outline" className="bg-white">
                        {k}: {v}
                      </Badge>
                    ))}
                  </div>
                  {importResult.warnings.length > 0 && (
                    <div className="mt-2 space-y-1 text-amber-800">
                      <div className="flex items-center gap-1 font-medium">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        Warnings ({importResult.warnings.length}):
                      </div>
                      {importResult.warnings.map((w) => (
                        <div key={w}>• {w}</div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* ReportLab PDF Reports */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="h-4 w-4 text-blue-600" />
                Outstanding Statement PDF
              </CardTitle>
              <CardDescription>
                Pending $SP receivables or #OP payables statement.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label className="text-xs">Ledger Side</Label>
                <Select value={outSide} onValueChange={(v) => v && setOutSide(v)}>
                  <SelectTrigger className="w-full">
                    <SelectValue>
                      {outSide === "PARTY_RECEIVABLE"
                        ? "Party Receivable ($SP)"
                        : "Operator Payable (#OP)"}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="PARTY_RECEIVABLE">
                      Party Receivable ($SP)
                    </SelectItem>
                    <SelectItem value="OPERATOR_PAYABLE">
                      Operator Payable (#OP)
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs">Party Name Filter (Optional)</Label>
                <Input
                  placeholder="Enter party name"
                  value={outParty}
                  onChange={(e) => setOutParty(e.target.value)}
                />
              </div>
              <Button
                variant="outline"
                className="w-full"
                onClick={() => {
                  const qs = new URLSearchParams({
                    side: outSide,
                    financial_year: fy,
                  });
                  if (outParty.trim()) qs.set("party_name", outParty.trim());
                  runDownload(
                    `/reports/pdf/outstanding?${qs.toString()}`,
                    `outstanding_${outSide.toLowerCase()}.pdf`
                  );
                }}
              >
                <Download className="mr-2 h-4 w-4" />
                Download PDF
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="h-4 w-4 text-emerald-600" />
                Vehicle-Wise P&amp;L PDF
              </CardTitle>
              <CardDescription>
                FY + Till Today summary including EMI count &amp; overheads.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label className="text-xs">Owned Vehicle</Label>
                <Select value={pnlVeh} onValueChange={(v) => v && setPnlVeh(v)}>
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Select owned vehicle" />
                  </SelectTrigger>
                  <SelectContent>
                    {vehicles.length === 0 ? (
                      <SelectItem value="NONE" disabled>
                        No owned commercial vehicles
                      </SelectItem>
                    ) : (
                      vehicles.map((v) => (
                        <SelectItem key={v.id} value={v.vehicle_no}>
                          {v.vehicle_no}
                        </SelectItem>
                      ))
                    )}
                  </SelectContent>
                </Select>
              </div>
              <Button
                variant="outline"
                className="w-full"
                disabled={!pnlVeh}
                onClick={() =>
                  runDownload(
                    `/reports/pdf/vehicle-pnl?vehicle_no=${encodeURIComponent(
                      pnlVeh
                    )}&financial_year=${encodeURIComponent(
                      fy === "ALL" ? "TILL_TODAY" : fy
                    )}`,
                    `pnl_${pnlVeh}.pdf`
                  )
                }
              >
                <Download className="mr-2 h-4 w-4" />
                Download P&amp;L PDF
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="h-4 w-4 text-amber-600" />
                Fuel Pump Statement PDF
              </CardTitle>
              <CardDescription>
                Chronological Cred Pay &amp; Diesel ledger statement.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label className="text-xs">Fuel Pump</Label>
                <Select value={pumpId} onValueChange={(v) => v && setPumpId(v)}>
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Select pump">
                      {pumps.find((p) => p.id === pumpId)?.name || "Select pump"}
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
              </div>
              <Button
                variant="outline"
                className="w-full"
                disabled={!pumpId}
                onClick={() =>
                  runDownload(`/reports/pdf/pump/${pumpId}`, "pump_statement.pdf")
                }
              >
                <Download className="mr-2 h-4 w-4" />
                Download Pump PDF
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="h-4 w-4 text-indigo-600" />
                Driver Report (Monthly &amp; Trip)
              </CardTitle>
              <CardDescription>
                Month-wise or trip-by-trip driver advances, KM*, and settlements.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <div className="grid grid-cols-2 gap-2">
                <Button
                  variant="outline"
                  className="w-full text-xs"
                  onClick={() =>
                    runDownload(
                      `/reports/pdf/driver-report?mode=monthly&financial_year=${encodeURIComponent(
                        fy
                      )}`,
                      `driver_report_monthly_${fy}.pdf`
                    )
                  }
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" />
                  Monthly PDF
                </Button>
                <Button
                  variant="outline"
                  className="w-full text-xs"
                  onClick={() =>
                    runDownload(
                      `/reports/pdf/driver-report?mode=trip&financial_year=${encodeURIComponent(
                        fy
                      )}`,
                      `driver_report_trip_${fy}.pdf`
                    )
                  }
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" />
                  Trip PDF
                </Button>
              </div>
              <Button
                variant="outline"
                className="w-full"
                onClick={() =>
                  runDownload(
                    `/reports/excel/driver-report?financial_year=${encodeURIComponent(
                      fy
                    )}`,
                    `driver_report_${fy}.xlsx`
                  )
                }
              >
                <FileSpreadsheet className="mr-2 h-4 w-4 text-emerald-600" />
                Download Excel (.xlsx)
              </Button>
              <Button
                type="button"
                variant="ghost"
                className="w-full text-xs text-blue-600"
                onClick={() => router.push("/driver-reports")}
              >
                Open Interactive Driver Report →
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>

      <Dialog open={resetOpen} onOpenChange={setResetOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-red-700">
              <AlertTriangle className="h-5 w-5" />
              Reset All Operational Data
            </DialogTitle>
            <DialogDescription>
              This permanently deletes all imported &amp; operational records
              (brokerage trips, own-fleet trips, expenses, FY baselines,
              fuel pumps &amp; diesel transactions, self vehicle balances,
              vehicles, parties, drivers, and routes) so you can upload a fresh
              Excel workbook. User logins and website settings are preserved.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleResetDatabase} className="space-y-4">
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={includeCreditCards}
                onChange={(e) => setIncludeCreditCards(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300"
              />
              Also delete Credit Card Manager cards, bills &amp; transactions
            </label>
            <div className="space-y-1.5">
              <Label htmlFor="reset-confirm" className="text-xs font-medium">
                Type <span className="font-mono font-bold text-red-700">RESET</span> to confirm
              </Label>
              <Input
                id="reset-confirm"
                value={resetConfirmText}
                onChange={(e) => setResetConfirmText(e.target.value)}
                placeholder="RESET"
                autoComplete="off"
                required
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setResetOpen(false)}
                disabled={resetting}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={
                  resetting || resetConfirmText.trim().toUpperCase() !== "RESET"
                }
                className="bg-red-600 text-white hover:bg-red-700"
              >
                {resetting ? "Deleting Data..." : "Delete All Data"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
