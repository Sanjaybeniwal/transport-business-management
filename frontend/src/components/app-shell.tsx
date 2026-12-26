"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Truck,
  ArrowLeftRight,
  Fuel,
  BarChart3,
  FileCheck2,
  Receipt,
  Users,
  FileSpreadsheet,
  Globe,
  CreditCard,
  LogOut,
  Settings,
  UserCheck,
  ShieldCheck,
  Menu,
  X,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const NAV_SECTIONS = [
  {
    title: "Overview",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/vehicles", label: "Vehicles & Docs", icon: FileCheck2 },
      { href: "/masters", label: "Parties, Drivers & Routes", icon: Users },
    ],
  },
  {
    title: "Operations & Ledgers",
    items: [
      { href: "/brokerage", label: "Brokerage (#OP / $SP)", icon: ArrowLeftRight },
      { href: "/own-fleet", label: "Own Fleet & Expenses", icon: Truck },
      { href: "/pump", label: "Pump & Diesel", icon: Fuel },
    ],
  },
  {
    title: "Accounting & Reports",
    items: [
      { href: "/pnl", label: "Vehicle P&L", icon: BarChart3 },
      { href: "/driver-reports", label: "Driver Reports", icon: UserCheck },
      { href: "/self-balance", label: "Self Vehicle Balance", icon: Receipt },
      { href: "/credit-cards", label: "Credit Card Manager", icon: CreditCard },
      { href: "/reports", label: "Reports & Excel", icon: FileSpreadsheet },
    ],
  },
  {
    title: "Public Website",
    items: [
      { href: "/website", label: "Website & Inquiries", icon: Globe },
    ],
  },
];

const ROUTE_TITLES: Record<string, string> = {
  "/dashboard": "Executive Dashboard",
  "/vehicles": "Vehicles & Compliance",
  "/masters": "Parties, Drivers & Routes",
  "/brokerage": "Brokerage Operations (#OP & $SP)",
  "/own-fleet": "Own Fleet & Expenses",
  "/pump": "Fuel Pump & Diesel Ledger",
  "/pnl": "Vehicle Profit & Loss",
  "/driver-reports": "Driver Reports (Monthly & Trip-Based)",
  "/self-balance": "Self Vehicle Balance",
  "/credit-cards": "Credit Card Manager",
  "/reports": "Reports & Excel Center",
  "/website": "Public Website CMS & Inquiries",
  "/profile": "Profile & KM Fair Charge",
};

function SidebarNav({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
      {NAV_SECTIONS.map((sec) => (
        <div key={sec.title}>
          <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            {sec.title}
          </p>
          <div className="space-y-0.5">
            {sec.items.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={onNavigate}
                  className={cn(
                    "group flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] transition-all",
                    active
                      ? "bg-blue-600 font-semibold text-white shadow-sm shadow-blue-950/40"
                      : "font-medium text-slate-300 hover:bg-slate-800/80 hover:text-white"
                  )}
                >
                  <Icon
                    className={cn(
                      "h-4 w-4 shrink-0 transition-colors",
                      active ? "text-white" : "text-slate-400 group-hover:text-slate-200"
                    )}
                  />
                  <span className="truncate">{item.label}</span>
                </Link>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const pageTitle = ROUTE_TITLES[pathname] || "Beniwal Logistics";

  return (
    <div className="flex min-h-screen bg-slate-50/70">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-800 bg-slate-950 text-slate-100 md:flex">
        <div className="flex items-center gap-3 border-b border-slate-800/80 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-blue-700 text-white shadow-md shadow-blue-950/50">
            <Truck className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-white">Beniwal Logistics</p>
            <p className="text-[11px] text-slate-400">Transport Business ERP</p>
          </div>
        </div>

        <SidebarNav pathname={pathname} />

        <div className="border-t border-slate-800/80 bg-slate-900/60 p-4">
          <Link
            href="/profile"
            className={cn(
              "mb-2.5 flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs text-slate-300 transition hover:bg-slate-800/80 hover:text-white",
              pathname === "/profile" && "bg-blue-600/20 text-white"
            )}
          >
            <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
            <span className="truncate font-medium text-slate-100">
              {user?.full_name}
            </span>
            <Badge
              variant="secondary"
              className="ml-auto bg-slate-800 text-slate-200 capitalize text-[10px]"
            >
              {user?.role}
            </Badge>
          </Link>
          <div className="grid grid-cols-2 gap-1.5">
            <Link
              href="/profile"
              className={cn(
                "inline-flex items-center justify-center gap-1 rounded-md border border-slate-700 bg-slate-800/80 px-2 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700 hover:text-white",
                pathname === "/profile" && "border-blue-500 bg-blue-600 text-white"
              )}
            >
              <Settings className="h-3.5 w-3.5" />
              Profile
            </Link>
            <Button
              variant="outline"
              size="sm"
              onClick={logout}
              className="border-slate-700 bg-slate-800/80 text-slate-200 hover:bg-slate-700 hover:text-white"
            >
              <LogOut className="mr-1.5 h-3.5 w-3.5" />
              Out
            </Button>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col bg-slate-950 text-slate-100 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-800 px-4 py-4">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white">
                  <Truck className="h-4 w-4" />
                </div>
                <span className="text-sm font-bold text-white">Beniwal Logistics</span>
              </div>
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => setMobileOpen(false)}
                className="text-slate-300 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
            <SidebarNav
              pathname={pathname}
              onNavigate={() => setMobileOpen(false)}
            />
            <div className="space-y-2 border-t border-slate-800 p-4">
              <Link
                href="/profile"
                onClick={() => setMobileOpen(false)}
                className="flex w-full items-center justify-center gap-2 rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                <Settings className="h-3.5 w-3.5" />
                Profile &amp; KM Rate
              </Link>
              <Button
                variant="outline"
                size="sm"
                onClick={logout}
                className="w-full border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700"
              >
                <LogOut className="mr-2 h-3.5 w-3.5" />
                Sign Out ({user?.username})
              </Button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-md md:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <Button
              variant="ghost"
              size="icon-sm"
              className="md:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </Button>
            <span className="truncate text-sm font-semibold text-slate-800">
              {pageTitle}
            </span>
            <Badge
              variant="outline"
              className="hidden border-blue-200 bg-blue-50/70 text-[11px] font-medium text-blue-700 sm:inline-flex"
            >
              FY 2026-27
            </Badge>
          </div>
          <div className="flex items-center gap-2">
            <span className="hidden text-xs text-slate-500 sm:inline">
              Beniwal Logistics
            </span>
            <Badge
              variant="outline"
              className="border-emerald-200 bg-emerald-50 text-[11px] font-medium text-emerald-700"
            >
              Live Ledger
            </Badge>
          </div>
        </header>
        <main className="flex-1 p-4 md:p-6">
          <div className="mx-auto w-full max-w-[1400px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
