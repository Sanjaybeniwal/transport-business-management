"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Plus,
  Search,
  Pencil,
  CheckCircle2,
  UserPlus,
  Phone,
  IdCard,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { FilteredExportButtons } from "@/components/export-buttons";
import {
  ComplianceAlertItem,
  createDriverApi,
  createVehicleApi,
  downloadManagerExportApi,
  Driver,
  listComplianceAlertsApi,
  listDriversApi,
  listPartiesApi,
  listVehiclesApi,
  OwnershipType,
  Party,
  updateVehicleApi,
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

const OWNERSHIP_LABELS: Record<OwnershipType, string> = {
  OWNED_COMMERCIAL: "Owned Commercial",
  OWNED_SUPPORT: "Owned Support",
  MARKET: "Market Vehicle",
};

interface VehicleFormState {
  vehicle_no: string;
  ownership_type: OwnershipType;
  chassis_no: string;
  engine_no: string;
  default_operator_id: string;
  assigned_driver_id: string;
  monthly_emi: string;
  km_rate: string;
  insurance_expiry: string;
  fitness_expiry: string;
  pucc_expiry: string;
  national_permit_expiry: string;
  permit_expiry: string;
  tax_expiry: string;
  last_service_km: string;
  last_service_date: string;
  notes: string;
}

const EMPTY_FORM: VehicleFormState = {
  vehicle_no: "",
  ownership_type: "OWNED_COMMERCIAL",
  chassis_no: "",
  engine_no: "",
  default_operator_id: "NONE",
  assigned_driver_id: "NONE",
  monthly_emi: "",
  km_rate: "18",
  insurance_expiry: "",
  fitness_expiry: "",
  pucc_expiry: "",
  national_permit_expiry: "",
  permit_expiry: "",
  tax_expiry: "",
  last_service_km: "",
  last_service_date: "",
  notes: "",
};

function dateBadge(exp?: string | null) {
  if (!exp) return <span className="text-xs text-slate-400">—</span>;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const target = new Date(exp + "T00:00:00");
  const days = Math.round((target.getTime() - today.getTime()) / 86400000);
  if (days < 0) {
    return (
      <Badge variant="destructive" className="text-[11px]">
        {exp} (Exp)
      </Badge>
    );
  }
  if (days <= 30) {
    return (
      <Badge className="bg-amber-500 text-white hover:bg-amber-600 text-[11px]">
        {exp} ({days}d)
      </Badge>
    );
  }
  return <span className="text-xs text-slate-700">{exp}</span>;
}

export default function VehiclesPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [alerts, setAlerts] = useState<ComplianceAlertItem[]>([]);
  const [operators, setOperators] = useState<Party[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [ownershipFilter, setOwnershipFilter] = useState<string>("ALL");
  const [search, setSearch] = useState("");
  const [fetching, setFetching] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Vehicle | null>(null);
  const [form, setForm] = useState<VehicleFormState>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Quick-add driver inline inside vehicle popup
  const [showNewDriver, setShowNewDriver] = useState(false);
  const [newDriver, setNewDriver] = useState({
    name: "",
    phone: "",
    license_no: "",
    license_expiry: "",
    monthly_salary: "",
  });
  const [savingDriver, setSavingDriver] = useState(false);

  const canWrite = user && user.role !== "viewer";

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  const reloadVehicles = useCallback(async () => {
    if (!user) return;
    try {
      const [vList, aList, opList, dList] = await Promise.all([
        listVehiclesApi({ ownership_type: ownershipFilter, search }),
        listComplianceAlertsApi(30),
        listPartiesApi({ party_type: "OPERATOR" }),
        listDriversApi(),
      ]);
      setVehicles(vList);
      setAlerts(aList);
      setOperators(opList);
      setDrivers(dList);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load vehicles");
    } finally {
      setFetching(false);
    }
  }, [user, ownershipFilter, search]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      listVehiclesApi({ ownership_type: ownershipFilter, search }),
      listComplianceAlertsApi(30),
      listPartiesApi({ party_type: "OPERATOR" }),
      listDriversApi(),
    ])
      .then(([vList, aList, opList, dList]) => {
        if (!active) return;
        setVehicles(vList);
        setAlerts(aList);
        setOperators(opList);
        setDrivers(dList);
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load vehicles");
        }
      })
      .finally(() => {
        if (active) setFetching(false);
      });
    return () => {
      active = false;
    };
  }, [user, ownershipFilter, search]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setShowNewDriver(false);
    setFormError(null);
    setDialogOpen(true);
  }

  function openEdit(v: Vehicle) {
    setEditing(v);
    setShowNewDriver(false);
    setForm({
      vehicle_no: v.vehicle_no,
      ownership_type: v.ownership_type,
      chassis_no: v.chassis_no || "",
      engine_no: v.engine_no || "",
      default_operator_id: v.default_operator_id || "NONE",
      assigned_driver_id: v.assigned_driver_id || "NONE",
      monthly_emi: v.monthly_emi != null ? String(v.monthly_emi) : "",
      km_rate: v.km_rate != null ? String(v.km_rate) : "18",
      insurance_expiry: v.compliance.insurance_expiry || "",
      fitness_expiry: v.compliance.fitness_expiry || "",
      pucc_expiry: v.compliance.pucc_expiry || "",
      national_permit_expiry: v.compliance.national_permit_expiry || "",
      permit_expiry: v.compliance.permit_expiry || "",
      tax_expiry: v.compliance.tax_expiry || "",
      last_service_km:
        v.service.last_service_km != null ? String(v.service.last_service_km) : "",
      last_service_date: v.service.last_service_date || "",
      notes: v.notes || "",
    });
    setFormError(null);
    setDialogOpen(true);
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const payload = {
        vehicle_no: form.vehicle_no,
        ownership_type: form.ownership_type,
        chassis_no: form.chassis_no || null,
        engine_no: form.engine_no || null,
        default_operator_id:
          form.default_operator_id === "NONE" ? null : form.default_operator_id,
        assigned_driver_id:
          form.assigned_driver_id === "NONE" ? null : form.assigned_driver_id,
        monthly_emi: form.monthly_emi ? Number(form.monthly_emi) : null,
        km_rate: form.km_rate ? Number(form.km_rate) : null,
        compliance: {
          insurance_expiry: form.insurance_expiry || null,
          fitness_expiry: form.fitness_expiry || null,
          pucc_expiry: form.pucc_expiry || null,
          national_permit_expiry: form.national_permit_expiry || null,
          permit_expiry: form.permit_expiry || null,
          tax_expiry: form.tax_expiry || null,
        },
        service: {
          last_service_km: form.last_service_km
            ? Number(form.last_service_km)
            : null,
          last_service_date: form.last_service_date || null,
        },
        notes: form.notes || null,
      };
      if (editing) {
        await updateVehicleApi(editing.id, payload);
      } else {
        await createVehicleApi(payload);
      }
      setDialogOpen(false);
      await reloadVehicles();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save vehicle");
    } finally {
      setSaving(false);
    }
  }

  async function handleQuickAddDriver() {
    if (!newDriver.name.trim()) {
      setFormError("Driver name is required");
      return;
    }
    setSavingDriver(true);
    setFormError(null);
    try {
      const created = await createDriverApi({
        name: newDriver.name.trim(),
        phone: newDriver.phone.trim() || null,
        license_no: newDriver.license_no.trim() || null,
        license_expiry: newDriver.license_expiry || null,
        monthly_salary: newDriver.monthly_salary
          ? Number(newDriver.monthly_salary)
          : null,
      });
      setDrivers((prev) => [...prev, created].sort((a, b) => a.name.localeCompare(b.name)));
      setForm((prev) => ({ ...prev, assigned_driver_id: created.id }));
      setNewDriver({
        name: "",
        phone: "",
        license_no: "",
        license_expiry: "",
        monthly_salary: "",
      });
      setShowNewDriver(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create driver");
    } finally {
      setSavingDriver(false);
    }
  }

  if (loading || !user) return null;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Vehicles &amp; Compliance Registry
            </h1>
            <p className="text-sm text-slate-500">
              Manage owned trucks, support vehicles, market vehicles, EMI/KM rates, and
              statutory document expiry dates.
            </p>
          </div>
          {canWrite && (
            <Button onClick={openCreate} className="bg-blue-600 hover:bg-blue-700">
              <Plus className="mr-2 h-4 w-4" />
              Add Vehicle
            </Button>
          )}
        </div>

        {alerts.length > 0 ? (
          <Card className="border-amber-300 bg-amber-50/70">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold text-amber-900">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                Compliance Alerts ({alerts.length} document
                {alerts.length > 1 ? "s" : ""} expired or expiring within 30 days)
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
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
                  {a.vehicle_no} — {a.document_label}: {a.expiry_date} (
                  {a.days_remaining < 0
                    ? `${Math.abs(a.days_remaining)}d overdue`
                    : `${a.days_remaining}d left`}
                  )
                </Badge>
              ))}
            </CardContent>
          </Card>
        ) : (
          <Card className="border-emerald-200 bg-emerald-50/50">
            <CardContent className="flex items-center gap-2 py-3 text-sm text-emerald-800">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              No expired or expiring compliance documents within the next 30 days.
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle className="text-base">Registered Vehicles</CardTitle>
                <CardDescription>
                  {vehicles.length} vehicle{vehicles.length === 1 ? "" : "s"} found
                </CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <div className="relative w-56">
                  <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                  <Input
                    placeholder="Search reg no..."
                    className="pl-8"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
                <Select
                  value={ownershipFilter}
                  onValueChange={(val) => val && setOwnershipFilter(val)}
                >
                  <SelectTrigger className="w-48">
                    <SelectValue placeholder="Ownership type">
                      {
                        (
                          {
                            ALL: "All Types",
                            OWNED_COMMERCIAL: "Owned Commercial",
                            OWNED_SUPPORT: "Owned Support",
                            MARKET: "Market Vehicle",
                          } as Record<string, string>
                        )[ownershipFilter]
                      }
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="ALL">All Types</SelectItem>
                    <SelectItem value="OWNED_COMMERCIAL">Owned Commercial</SelectItem>
                    <SelectItem value="OWNED_SUPPORT">Owned Support</SelectItem>
                    <SelectItem value="MARKET">Market Vehicle</SelectItem>
                  </SelectContent>
                </Select>
                <FilteredExportButtons
                  onExcel={() =>
                    downloadManagerExportApi("vehicles", "excel", {
                      ownership_type: ownershipFilter,
                      search,
                    })
                  }
                  onPdf={() =>
                    downloadManagerExportApi("vehicles", "pdf", {
                      ownership_type: ownershipFilter,
                      search,
                    })
                  }
                />
              </div>
            </div>
          </CardHeader>
          <CardContent>
            {error && (
              <div className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Vehicle No.</TableHead>
                    <TableHead>Type / Operator</TableHead>
                    <TableHead>Assigned Driver</TableHead>
                    <TableHead>Chassis / Engine</TableHead>
                    <TableHead>EMI / KM Rate</TableHead>
                    <TableHead>Insurance</TableHead>
                    <TableHead>Fitness</TableHead>
                    <TableHead>PUCC</TableHead>
                    <TableHead>Permit / Tax</TableHead>
                    <TableHead>Service</TableHead>
                    {canWrite && <TableHead className="text-right">Action</TableHead>}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {fetching ? (
                    <TableRow>
                      <TableCell colSpan={11} className="text-center text-slate-500">
                        Loading vehicles...
                      </TableCell>
                    </TableRow>
                  ) : vehicles.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={11} className="text-center text-slate-500">
                        No vehicles registered yet. Click &ldquo;Add Vehicle&rdquo; to
                        create one.
                      </TableCell>
                    </TableRow>
                  ) : (
                    vehicles.map((v) => (
                      <TableRow key={v.id}>
                        <TableCell className="font-semibold text-slate-900">
                          {v.vehicle_no}
                        </TableCell>
                        <TableCell>
                          <div className="text-xs font-medium">
                            {OWNERSHIP_LABELS[v.ownership_type]}
                          </div>
                          {v.default_operator_name && (
                            <div className="text-xs text-slate-500">
                              Op: {v.default_operator_name}
                            </div>
                          )}
                        </TableCell>
                        <TableCell>
                          {v.assigned_driver_name ? (
                            <div className="space-y-0.5 text-xs">
                              <div className="font-semibold text-slate-900">
                                {v.assigned_driver_name}
                              </div>
                              {v.assigned_driver_phone && (
                                <div className="text-slate-600">
                                  {v.assigned_driver_phone}
                                </div>
                              )}
                              {v.assigned_driver_license_no && (
                                <div className="font-mono text-[10px] text-slate-500">
                                  DL: {v.assigned_driver_license_no}
                                </div>
                              )}
                            </div>
                          ) : v.ownership_type === "OWNED_COMMERCIAL" ? (
                            <button
                              type="button"
                              onClick={() => openEdit(v)}
                              className="text-xs font-medium text-blue-600 hover:underline"
                            >
                              + Assign Driver
                            </button>
                          ) : (
                            <span className="text-xs text-slate-400">—</span>
                          )}
                        </TableCell>
                        <TableCell className="text-xs text-slate-600">
                          <div>Ch: {v.chassis_no || "—"}</div>
                          <div>En: {v.engine_no || "—"}</div>
                        </TableCell>
                        <TableCell className="text-xs text-slate-700">
                          <div>
                            EMI: {v.monthly_emi ? `₹${v.monthly_emi.toLocaleString()}` : "—"}
                          </div>
                          <div>KM: {v.km_rate ? `₹${v.km_rate}/km` : "—"}</div>
                        </TableCell>
                        <TableCell>{dateBadge(v.compliance.insurance_expiry)}</TableCell>
                        <TableCell>{dateBadge(v.compliance.fitness_expiry)}</TableCell>
                        <TableCell>{dateBadge(v.compliance.pucc_expiry)}</TableCell>
                        <TableCell className="space-y-1">
                          <div>{dateBadge(v.compliance.permit_expiry)}</div>
                          <div>{dateBadge(v.compliance.tax_expiry)}</div>
                        </TableCell>
                        <TableCell className="text-xs text-slate-600">
                          <div>
                            {v.service.last_service_km != null
                              ? `${v.service.last_service_km.toLocaleString()} km`
                              : "—"}
                          </div>
                          <div>{v.service.last_service_date || ""}</div>
                        </TableCell>
                        {canWrite && (
                          <TableCell className="text-right">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => openEdit(v)}
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </Button>
                          </TableCell>
                        )}
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>
      </div>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {editing ? `Edit ${editing.vehicle_no}` : "Add New Vehicle"}
            </DialogTitle>
            <DialogDescription>
              Register vehicle specs, EMI/KM rates, and document compliance dates.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSave} className="space-y-4">
            {formError && (
              <div className="rounded-md bg-red-50 p-2.5 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Vehicle No. *</Label>
                <Input
                  value={form.vehicle_no}
                  onChange={(e) => setForm({ ...form, vehicle_no: e.target.value })}
                  placeholder="Enter vehicle number"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label>Ownership Type *</Label>
                <Select
                  value={form.ownership_type}
                  onValueChange={(val) =>
                    setForm({ ...form, ownership_type: val as OwnershipType })
                  }
                >
                  <SelectTrigger>
                    <SelectValue>
                      {
                        (
                          {
                            OWNED_COMMERCIAL: "Owned Commercial",
                            OWNED_SUPPORT: "Owned Support",
                            MARKET: "Market Vehicle",
                          } as Record<string, string>
                        )[form.ownership_type]
                      }
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="OWNED_COMMERCIAL">Owned Commercial</SelectItem>
                    <SelectItem value="OWNED_SUPPORT">Owned Support</SelectItem>
                    <SelectItem value="MARKET">Market Vehicle</SelectItem>
                  </SelectContent>
                </Select>
                <FilteredExportButtons
                  onExcel={() =>
                    downloadManagerExportApi("vehicles", "excel", {
                      ownership_type: ownershipFilter,
                      search,
                    })
                  }
                  onPdf={() =>
                    downloadManagerExportApi("vehicles", "pdf", {
                      ownership_type: ownershipFilter,
                      search,
                    })
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label>Chassis No.</Label>
                <Input
                  value={form.chassis_no}
                  onChange={(e) => setForm({ ...form, chassis_no: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Engine No.</Label>
                <Input
                  value={form.engine_no}
                  onChange={(e) => setForm({ ...form, engine_no: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Monthly EMI (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={form.monthly_emi}
                  onChange={(e) => setForm({ ...form, monthly_emi: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>KM Rate (₹/km)</Label>
                <Input
                  type="number"
                  min={0}
                  step="0.5"
                  value={form.km_rate}
                  onChange={(e) => setForm({ ...form, km_rate: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label>Default Operator (for Market Vehicles)</Label>
                <Select
                  value={form.default_operator_id}
                  onValueChange={(val) =>
                    val && setForm({ ...form, default_operator_id: val })
                  }
                >
                  <SelectTrigger>
                    <SelectValue placeholder="None">
                      {form.default_operator_id === "NONE"
                        ? "None"
                        : operators.find((o) => o.id === form.default_operator_id)
                            ?.name || "None"}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="NONE">None</SelectItem>
                    {operators.map((op) => (
                      <SelectItem key={op.id} value={op.id}>
                        {op.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            {/* Assigned Driver Section (primarily for Owned Commercial Vehicles) */}
            <div className="space-y-3 rounded-lg border border-blue-100 bg-blue-50/40 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-xs font-semibold text-blue-950">
                    Assigned Driver (for Owned Vehicles)
                  </p>
                  <p className="text-[11px] text-slate-600">
                    Track who drives this truck, contact phone, and driving license.
                  </p>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="bg-white text-xs"
                  onClick={() => setShowNewDriver((v) => !v)}
                >
                  <UserPlus className="mr-1.5 h-3.5 w-3.5 text-blue-600" />
                  {showNewDriver ? "Close Quick Add" : "Add New Driver"}
                </Button>
              </div>

              <Select
                value={form.assigned_driver_id}
                onValueChange={(val) =>
                  val && setForm({ ...form, assigned_driver_id: val })
                }
              >
                <SelectTrigger className="w-full bg-white">
                  <SelectValue placeholder="Select assigned driver">
                    {form.assigned_driver_id === "NONE"
                      ? "No Driver Assigned"
                      : drivers.find((d) => d.id === form.assigned_driver_id)?.name ||
                        "No Driver Assigned"}
                  </SelectValue>
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="NONE">No Driver Assigned</SelectItem>
                  {drivers.map((d) => (
                    <SelectItem key={d.id} value={d.id}>
                      {d.name}
                      {d.phone ? ` • ${d.phone}` : ""}
                      {d.license_no ? ` (${d.license_no})` : ""}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              {(() => {
                const selDrv = drivers.find((d) => d.id === form.assigned_driver_id);
                if (!selDrv) return null;
                return (
                  <div className="flex flex-wrap items-center gap-3 rounded-md border border-blue-200 bg-white px-3 py-2 text-xs text-slate-700">
                    <span className="font-semibold text-slate-900">{selDrv.name}</span>
                    {selDrv.phone && (
                      <span className="flex items-center gap-1 text-slate-600">
                        <Phone className="h-3 w-3 text-blue-600" />
                        {selDrv.phone}
                      </span>
                    )}
                    {selDrv.license_no && (
                      <span className="flex items-center gap-1 font-mono text-slate-600">
                        <IdCard className="h-3 w-3 text-emerald-600" />
                        {selDrv.license_no}
                        {selDrv.license_expiry ? ` (Exp: ${selDrv.license_expiry})` : ""}
                      </span>
                    )}
                    {selDrv.monthly_salary != null && (
                      <span className="text-slate-600">
                        Salary: ₹{selDrv.monthly_salary.toLocaleString("en-IN")}
                      </span>
                    )}
                  </div>
                );
              })()}

              {showNewDriver && (
                <div className="grid gap-2.5 rounded-md border border-slate-200 bg-white p-3 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label className="text-xs">Driver Name *</Label>
                    <Input
                      placeholder="e.g. Suresh Yadav"
                      value={newDriver.name}
                      onChange={(e) =>
                        setNewDriver({ ...newDriver, name: e.target.value })
                      }
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Mobile Number</Label>
                    <Input
                      placeholder="98XXXXXXXX"
                      value={newDriver.phone}
                      onChange={(e) =>
                        setNewDriver({ ...newDriver, phone: e.target.value })
                      }
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Driving License No.</Label>
                    <Input
                      placeholder="MH04XXXXXXXXXXX"
                      value={newDriver.license_no}
                      onChange={(e) =>
                        setNewDriver({ ...newDriver, license_no: e.target.value })
                      }
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">License Expiry</Label>
                    <Input
                      type="date"
                      value={newDriver.license_expiry}
                      onChange={(e) =>
                        setNewDriver({ ...newDriver, license_expiry: e.target.value })
                      }
                    />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-xs">Monthly Salary (₹)</Label>
                    <Input
                      type="number"
                      min={0}
                      value={newDriver.monthly_salary}
                      onChange={(e) =>
                        setNewDriver({ ...newDriver, monthly_salary: e.target.value })
                      }
                    />
                  </div>
                  <div className="flex items-end">
                    <Button
                      type="button"
                      size="sm"
                      disabled={savingDriver}
                      onClick={handleQuickAddDriver}
                      className="w-full bg-emerald-600 hover:bg-emerald-700"
                    >
                      {savingDriver ? "Adding..." : "Save & Assign Driver"}
                    </Button>
                  </div>
                </div>
              )}
            </div>

            <div className="border-t pt-3">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Compliance Expiry Dates
              </p>
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1">
                  <Label className="text-xs">Insurance</Label>
                  <Input
                    type="date"
                    value={form.insurance_expiry}
                    onChange={(e) =>
                      setForm({ ...form, insurance_expiry: e.target.value })
                    }
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Fitness</Label>
                  <Input
                    type="date"
                    value={form.fitness_expiry}
                    onChange={(e) =>
                      setForm({ ...form, fitness_expiry: e.target.value })
                    }
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">PUCC</Label>
                  <Input
                    type="date"
                    value={form.pucc_expiry}
                    onChange={(e) => setForm({ ...form, pucc_expiry: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">National Permit (N.P.)</Label>
                  <Input
                    type="date"
                    value={form.national_permit_expiry}
                    onChange={(e) =>
                      setForm({ ...form, national_permit_expiry: e.target.value })
                    }
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Permit</Label>
                  <Input
                    type="date"
                    value={form.permit_expiry}
                    onChange={(e) =>
                      setForm({ ...form, permit_expiry: e.target.value })
                    }
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Road Tax</Label>
                  <Input
                    type="date"
                    value={form.tax_expiry}
                    onChange={(e) => setForm({ ...form, tax_expiry: e.target.value })}
                  />
                </div>
              </div>
            </div>

            <div className="grid gap-3 border-t pt-3 sm:grid-cols-2">
              <div className="space-y-1">
                <Label className="text-xs">Last Service KM</Label>
                <Input
                  type="number"
                  min={0}
                  value={form.last_service_km}
                  onChange={(e) =>
                    setForm({ ...form, last_service_km: e.target.value })
                  }
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Last Service Date</Label>
                <Input
                  type="date"
                  value={form.last_service_date}
                  onChange={(e) =>
                    setForm({ ...form, last_service_date: e.target.value })
                  }
                />
              </div>
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setDialogOpen(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : editing ? "Save Changes" : "Create Vehicle"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
