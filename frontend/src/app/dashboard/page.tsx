"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  ArrowLeftRight,
  BarChart3,
  BellRing,
  CheckCircle2,
  CreditCard,
  Database,
  FileCheck2,
  Fuel,
  IndianRupee,
  MapPin,
  Truck,
  Users,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import {
  BrokerageSummaryTotals,
  ComplianceAlertItem,
  CreditCardAlertItem,
  fetchHealthApi,
  HealthResponse,
  listBrokerageTripsApi,
  listComplianceAlertsApi,
  listCreditCardAlertsApi,
  listPartiesApi,
  listRoutesApi,
  listVehiclesApi,
  upsertCreditCardMonthApi,
} from "@/lib/api";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

const QUICK_MODULES = [
  {
    href: "/brokerage",
    label: "Brokerage (#OP / $SP)",
    desc: "Dual-sided trip billing, multi-tranche advances, POD tracking, and batch settlements.",
    icon: ArrowLeftRight,
  },
  {
    href: "/own-fleet",
    label: "Own Fleet & Expenses",
    desc: "Trip register, driver route advances, EMI & overhead expenses, and vehicle P&L.",
    icon: Truck,
  },
  {
    href: "/pump",
    label: "Fuel Pump & Diesel",
    desc: "Credit deposits, diesel fills, QR payment codes & #OP diesel advance links.",
    icon: Fuel,
  },
  {
    href: "/reports",
    label: "Excel & PDF Reports",
    desc: "OpenPyXL Excel import/export and ReportLab PDF slips, statements & P&L.",
    icon: BarChart3,
  },
];

export default function DashboardPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [counts, setCounts] = useState({ vehicles: 0, parties: 0, routes: 0 });
  const [alerts, setAlerts] = useState<ComplianceAlertItem[]>([]);
  const [ccAlerts, setCcAlerts] = useState<CreditCardAlertItem[]>([]);
  const [brokerage, setBrokerage] = useState<BrokerageSummaryTotals | null>(null);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [user, loading, router]);

  useEffect(() => {
    if (!user) return;
    fetchHealthApi()
      .then(setHealth)
      .catch((err) =>
        setHealthError(err instanceof Error ? err.message : "Backend unreachable")
      );
    Promise.all([
      listVehiclesApi(),
      listPartiesApi(),
      listRoutesApi(),
      listComplianceAlertsApi(30),
      listCreditCardAlertsApi(2),
      listBrokerageTripsApi({ financial_year: "2026-27" }),
    ])
      .then(([v, p, r, a, cca, br]) => {
        setCounts({ vehicles: v.length, parties: p.length, routes: r.length });
        setAlerts(a);
        setCcAlerts(cca);
        setBrokerage(br.summary);
      })
      .catch(() => {});
  }, [user]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <p className="text-sm text-slate-500">Checking session...</p>
      </div>
    );
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Welcome back, {user.full_name}
            </h1>
            <p className="text-sm text-slate-500">
              All TBMS core modules, Excel migration/export, and PDF reporting are
              active.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link href="/own-fleet">
              <Button variant="outline" size="sm">
                <Truck className="mr-1.5 h-4 w-4" />
                Own Fleet
              </Button>
            </Link>
            <Link href="/pump">
              <Button variant="outline" size="sm">
                <Fuel className="mr-1.5 h-4 w-4" />
                Pump Ledger
              </Button>
            </Link>
            <Link href="/credit-cards">
              <Button variant="outline" size="sm">
                <CreditCard className="mr-1.5 h-4 w-4" />
                Credit Cards
                {ccAlerts.length > 0 && (
                  <Badge variant="destructive" className="ml-1.5 px-1.5 py-0 text-[10px]">
                    {ccAlerts.length}
                  </Badge>
                )}
              </Button>
            </Link>
            <Link href="/reports">
              <Button variant="outline" size="sm">
                <BarChart3 className="mr-1.5 h-4 w-4" />
                Excel &amp; PDF
              </Button>
            </Link>
            <Badge className="bg-emerald-600 text-white">All Modules Active</Badge>
          </div>
        </div>

        {/* Brokerage Live KPIs */}
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="border-l-4 border-l-blue-600">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                Party Receivable Gap ($SP)
              </CardTitle>
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                <ArrowLeftRight className="h-4 w-4" />
              </span>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold tabular-nums text-blue-700 xl:text-2xl">
                ₹{(brokerage?.party.gap ?? 0).toLocaleString("en-IN")}
              </div>
              <Link
                href="/brokerage"
                className="mt-1 inline-block text-xs font-medium text-blue-600 hover:underline"
              >
                {brokerage?.trip_count ?? 0} trips in FY 2026-27 &rarr;
              </Link>
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-amber-500">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                Operator Payable Gap (#OP)
              </CardTitle>
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
                <IndianRupee className="h-4 w-4" />
              </span>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold tabular-nums text-amber-700 xl:text-2xl">
                ₹{(brokerage?.operator.gap ?? 0).toLocaleString("en-IN")}
              </div>
              <Link
                href="/brokerage"
                className="mt-1 inline-block text-xs font-medium text-amber-700 hover:underline"
              >
                Settle operator balances &rarr;
              </Link>
            </CardContent>
          </Card>

          <Card className="border-l-4 border-l-emerald-500">
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-slate-500">
                Gross Brokerage Margin
              </CardTitle>
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
                <BarChart3 className="h-4 w-4" />
              </span>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold tabular-nums text-emerald-700 xl:text-2xl">
                ₹{(brokerage?.gross_margin ?? 0).toLocaleString("en-IN")}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                POD Pending: {brokerage?.party.pod_pending_count ?? 0} ($SP) /{" "}
                {brokerage?.operator.pod_pending_count ?? 0} (#OP)
              </p>
            </CardContent>
          </Card>
        </div>

        {/* System & Master Counts */}
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-5">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-xs font-medium text-slate-600">
                System Status
              </CardTitle>
              <Activity className="h-4 w-4 text-blue-600" />
            </CardHeader>
            <CardContent>
              <div className="text-lg font-bold">
                {health ? (
                  <span className="text-emerald-600 uppercase">{health.status}</span>
                ) : healthError ? (
                  <span className="text-red-600">Offline</span>
                ) : (
                  "..."
                )}
              </div>
              <p className="mt-0.5 flex items-center gap-1 text-xs text-slate-500">
                <Database className="h-3 w-3" />
                {health?.database || "MongoDB"}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-xs font-medium text-slate-600">
                Vehicles
              </CardTitle>
              <FileCheck2 className="h-4 w-4 text-blue-600" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{counts.vehicles}</div>
              <Link href="/vehicles" className="text-xs text-blue-600 hover:underline">
                Manage registry &rarr;
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-xs font-medium text-slate-600">
                Parties
              </CardTitle>
              <Users className="h-4 w-4 text-indigo-600" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{counts.parties}</div>
              <Link href="/masters" className="text-xs text-blue-600 hover:underline">
                Transporters &amp; Ops &rarr;
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-xs font-medium text-slate-600">
                Routes
              </CardTitle>
              <MapPin className="h-4 w-4 text-emerald-600" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{counts.routes}</div>
              <Link href="/masters" className="text-xs text-blue-600 hover:underline">
                View corridors &rarr;
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-xs font-medium text-slate-600">
                Doc Alerts (30d)
              </CardTitle>
              <AlertTriangle
                className={`h-4 w-4 ${
                  alerts.length > 0 ? "text-amber-600" : "text-emerald-600"
                }`}
              />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{alerts.length}</div>
              <Link href="/vehicles" className="text-xs text-blue-600 hover:underline">
                View compliance &rarr;
              </Link>
            </CardContent>
          </Card>
        </div>

        {/* Credit Card 2-Day Advance Alerts */}
        <Card
          className={
            ccAlerts.length > 0
              ? "border-amber-300 bg-gradient-to-r from-amber-50/90 to-rose-50/80"
              : undefined
          }
        >
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <BellRing
                className={`h-5 w-5 ${
                  ccAlerts.length > 0 ? "text-amber-600" : "text-emerald-600"
                }`}
              />
              <div>
                <CardTitle className="text-base">
                  Credit Card Alerts (2 Days Before Bill / Pay Date)
                </CardTitle>
                <CardDescription>
                  Automatic alerts 2 days prior to monthly Bill Generation or Payment Due Date, plus unpaid overdue bills.
                </CardDescription>
              </div>
            </div>
            <Link href="/credit-cards">
              <Button variant="outline" size="sm">
                <CreditCard className="mr-1.5 h-4 w-4" />
                Open Credit Card Manager
              </Button>
            </Link>
          </CardHeader>
          <CardContent>
            {ccAlerts.length === 0 ? (
              <div className="flex items-center gap-2 text-sm text-emerald-700">
                <CheckCircle2 className="h-4 w-4" />
                No credit card bill date or payment date within the next 2 days.
              </div>
            ) : (
              <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {ccAlerts.map((al, idx) => {
                  const displayAmt =
                    al.balance_due > 0 ? al.balance_due : al.bill_amount;
                  const amtLabel =
                    al.balance_due > 0
                      ? "Due"
                      : al.alert_type === "BILL_DATE"
                        ? "Bill"
                        : "Bill";
                  return (
                    <div
                      key={`${al.card_id}-${al.alert_type}-${idx}`}
                      className={`flex items-center justify-between gap-3 rounded-xl border bg-white px-3 py-2.5 text-xs shadow-xs ${
                        al.severity === "OVERDUE"
                          ? "border-rose-300"
                          : al.severity === "DUE_TODAY"
                            ? "border-red-300"
                            : "border-amber-300"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <AlertTriangle
                            className={`h-3.5 w-3.5 shrink-0 ${
                              al.severity === "OVERDUE"
                                ? "text-rose-600"
                                : "text-amber-600"
                            }`}
                          />
                          <span className="font-bold text-slate-900">
                            {al.card_label}
                          </span>
                          <Badge
                            variant="outline"
                            className={`text-[10px] ${
                              al.severity === "OVERDUE"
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
                        <div className="mt-1 flex flex-wrap items-center gap-2 text-slate-600">
                          <span className="font-bold tabular-nums text-slate-900">
                            {amtLabel}: ₹{displayAmt.toLocaleString("en-IN")}
                          </span>
                          <span className="text-[11px] text-slate-500">
                            · {al.target_date}
                          </span>
                        </div>
                      </div>
                      {user.role === "admin" &&
                        al.alert_type !== "BILL_DATE" &&
                        !al.is_paid && (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            className="h-7 shrink-0 border-emerald-300 bg-emerald-50 px-2.5 text-[11px] text-emerald-800 hover:bg-emerald-100"
                            onClick={async () => {
                              await upsertCreditCardMonthApi(al.card_id, {
                                billing_month: al.billing_month,
                                is_paid: true,
                                paid_date: new Date().toISOString().slice(0, 10),
                              });
                              const refreshed = await listCreditCardAlertsApi(2);
                              setCcAlerts(refreshed);
                            }}
                          >
                            Mark Paid
                          </Button>
                        )}
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">
                Vehicle Compliance Expiry Watchlist (Next 30 Days)
              </CardTitle>
              <CardDescription>
                Insurance, Fitness, PUCC, National Permit, Permit, and Road Tax alerts.
              </CardDescription>
            </div>
            <Link href="/vehicles">
              <Button variant="outline" size="sm">
                Open Vehicles Registry
              </Button>
            </Link>
          </CardHeader>
          <CardContent>
            {alerts.length === 0 ? (
              <div className="flex items-center gap-2 text-sm text-emerald-700">
                <CheckCircle2 className="h-4 w-4" />
                All registered active vehicles are compliant for the next 30 days.
              </div>
            ) : (
              <div className="flex flex-wrap gap-2">
                {alerts.map((a) => (
                  <Badge
                    key={`${a.vehicle_id}-${a.document_type}`}
                    variant={a.severity === "EXPIRED" ? "destructive" : "secondary"}
                    className={
                      a.severity === "EXPIRING_SOON"
                        ? "bg-amber-200 text-amber-950"
                        : undefined
                    }
                  >
                    {a.vehicle_no} — {a.document_label} ({a.expiry_date},{" "}
                    {a.days_remaining < 0
                      ? `${Math.abs(a.days_remaining)}d expired`
                      : `${a.days_remaining}d left`}
                    )
                  </Badge>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <div>
          <h2 className="mb-3 text-lg font-semibold text-slate-800">
            Quick Module Navigation
          </h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {QUICK_MODULES.map((mod) => {
              const Icon = mod.icon;
              return (
                <Link key={mod.href} href={mod.href}>
                  <Card className="group h-full transition-all hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md">
                    <CardHeader>
                      <div className="flex items-center justify-between">
                        <Badge
                          variant="outline"
                          className="border-emerald-200 bg-emerald-50 text-emerald-700"
                        >
                          Active
                        </Badge>
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-600 transition-colors group-hover:bg-blue-600 group-hover:text-white">
                          <Icon className="h-4 w-4" />
                        </span>
                      </div>
                      <CardTitle className="pt-2 text-base font-semibold">
                        {mod.label}
                      </CardTitle>
                      <CardDescription className="text-xs leading-relaxed">
                        {mod.desc}
                      </CardDescription>
                    </CardHeader>
                  </Card>
                </Link>
              );
            })}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
