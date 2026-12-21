"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Plus, Pencil, Search, Phone, IdCard } from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { FilteredExportButtons } from "@/components/export-buttons";
import {
  createDriverApi,
  createPartyApi,
  createRouteApi,
  downloadManagerExportApi,
  Driver,
  listDriversApi,
  listPartiesApi,
  listRoutesApi,
  listVehiclesApi,
  Party,
  PartyType,
  RouteItem,
  updateDriverApi,
  updatePartyApi,
  updateRouteApi,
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

export default function MastersPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const canWrite = user && user.role !== "viewer";

  const [parties, setParties] = useState<Party[]>([]);
  const [partyFilter, setPartyFilter] = useState("ALL");
  const [partySearch, setPartySearch] = useState("");

  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [routeSearch, setRouteSearch] = useState("");

  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [driverSearch, setDriverSearch] = useState("");
  const [driverDialog, setDriverDialog] = useState(false);
  const [editingDriver, setEditingDriver] = useState<Driver | null>(null);
  const [driverForm, setDriverForm] = useState({
    name: "",
    phone: "",
    license_no: "",
    license_expiry: "",
    emergency_contact: "",
    monthly_salary: "",
    notes: "",
  });

  const [partyDialog, setPartyDialog] = useState(false);
  const [editingParty, setEditingParty] = useState<Party | null>(null);
  const [partyForm, setPartyForm] = useState({
    name: "",
    party_type: "TRANSPORTER" as PartyType,
    city: "",
    phone: "",
    default_mamul: "",
    notes: "",
  });

  const [routeDialog, setRouteDialog] = useState(false);
  const [editingRoute, setEditingRoute] = useState<RouteItem | null>(null);
  const [routeForm, setRouteForm] = useState({
    origin: "",
    destination: "",
    reference_party_fair: "",
    reference_operator_fair: "",
    default_hammali: "",
  });

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  const refreshParties = useCallback(async () => {
    if (!user) return;
    const list = await listPartiesApi({
      party_type: partyFilter,
      search: partySearch,
    });
    setParties(list);
  }, [user, partyFilter, partySearch]);

  const refreshRoutes = useCallback(async () => {
    if (!user) return;
    const list = await listRoutesApi(routeSearch);
    setRoutes(list);
  }, [user, routeSearch]);

  const refreshDrivers = useCallback(async () => {
    if (!user) return;
    const [dList, vList] = await Promise.all([
      listDriversApi(driverSearch),
      listVehiclesApi(),
    ]);
    setDrivers(dList);
    setVehicles(vList);
  }, [user, driverSearch]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    listPartiesApi({ party_type: partyFilter, search: partySearch })
      .then((list) => {
        if (active) setParties(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, partyFilter, partySearch]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    listRoutesApi(routeSearch)
      .then((list) => {
        if (active) setRoutes(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, routeSearch]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([listDriversApi(driverSearch), listVehiclesApi()])
      .then(([dList, vList]) => {
        if (!active) return;
        setDrivers(dList);
        setVehicles(vList);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, driverSearch]);

  function openNewParty() {
    setEditingParty(null);
    setPartyForm({
      name: "",
      party_type: "TRANSPORTER",
      city: "",
      phone: "",
      default_mamul: "",
      notes: "",
    });
    setFormError(null);
    setPartyDialog(true);
  }

  function openEditParty(p: Party) {
    setEditingParty(p);
    setPartyForm({
      name: p.name,
      party_type: p.party_type,
      city: p.city || "",
      phone: p.phone || "",
      default_mamul: p.default_mamul != null ? String(p.default_mamul) : "",
      notes: p.notes || "",
    });
    setFormError(null);
    setPartyDialog(true);
  }

  async function saveParty(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const payload = {
        name: partyForm.name,
        party_type: partyForm.party_type,
        city: partyForm.city || null,
        phone: partyForm.phone || null,
        default_mamul: partyForm.default_mamul
          ? Number(partyForm.default_mamul)
          : null,
        notes: partyForm.notes || null,
      };
      if (editingParty) {
        await updatePartyApi(editingParty.id, payload);
      } else {
        await createPartyApi(payload);
      }
      setPartyDialog(false);
      await refreshParties();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save party");
    } finally {
      setSaving(false);
    }
  }

  function openNewRoute() {
    setEditingRoute(null);
    setRouteForm({
      origin: "",
      destination: "",
      reference_party_fair: "",
      reference_operator_fair: "",
      default_hammali: "",
    });
    setFormError(null);
    setRouteDialog(true);
  }

  function openEditRoute(r: RouteItem) {
    setEditingRoute(r);
    setRouteForm({
      origin: r.origin,
      destination: r.destination,
      reference_party_fair:
        r.reference_party_fair != null ? String(r.reference_party_fair) : "",
      reference_operator_fair:
        r.reference_operator_fair != null ? String(r.reference_operator_fair) : "",
      default_hammali: r.default_hammali != null ? String(r.default_hammali) : "",
    });
    setFormError(null);
    setRouteDialog(true);
  }

  async function saveRoute(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const payload = {
        origin: routeForm.origin,
        destination: routeForm.destination,
        origin_aliases: [],
        destination_aliases: [],
        reference_party_fair: routeForm.reference_party_fair
          ? Number(routeForm.reference_party_fair)
          : null,
        reference_operator_fair: routeForm.reference_operator_fair
          ? Number(routeForm.reference_operator_fair)
          : null,
        default_hammali: routeForm.default_hammali
          ? Number(routeForm.default_hammali)
          : null,
      };
      if (editingRoute) {
        await updateRouteApi(editingRoute.id, payload);
      } else {
        await createRouteApi(payload);
      }
      setRouteDialog(false);
      await refreshRoutes();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save route");
    } finally {
      setSaving(false);
    }
  }

  function openNewDriver() {
    setEditingDriver(null);
    setDriverForm({
      name: "",
      phone: "",
      license_no: "",
      license_expiry: "",
      emergency_contact: "",
      monthly_salary: "",
      notes: "",
    });
    setFormError(null);
    setDriverDialog(true);
  }

  function openEditDriver(d: Driver) {
    setEditingDriver(d);
    setDriverForm({
      name: d.name,
      phone: d.phone || "",
      license_no: d.license_no || "",
      license_expiry: d.license_expiry || "",
      emergency_contact: d.emergency_contact || "",
      monthly_salary: d.monthly_salary != null ? String(d.monthly_salary) : "",
      notes: d.notes || "",
    });
    setFormError(null);
    setDriverDialog(true);
  }

  async function saveDriver(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      const payload = {
        name: driverForm.name,
        phone: driverForm.phone || null,
        license_no: driverForm.license_no || null,
        license_expiry: driverForm.license_expiry || null,
        emergency_contact: driverForm.emergency_contact || null,
        monthly_salary: driverForm.monthly_salary
          ? Number(driverForm.monthly_salary)
          : null,
        notes: driverForm.notes || null,
      };
      if (editingDriver) {
        await updateDriverApi(editingDriver.id, payload);
      } else {
        await createDriverApi(payload);
      }
      setDriverDialog(false);
      await refreshDrivers();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to save driver");
    } finally {
      setSaving(false);
    }
  }

  if (loading || !user) return null;

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Parties, Drivers &amp; Routes Master
          </h1>
          <p className="text-sm text-slate-500">
            Standardized Transporters, Fleet Operators, Owned Truck Drivers, and
            Origin-Destination corridors.
          </p>
        </div>

        <Tabs defaultValue="parties" className="space-y-4">
          <TabsList>
            <TabsTrigger value="parties">Parties ({parties.length})</TabsTrigger>
            <TabsTrigger value="drivers">Drivers ({drivers.length})</TabsTrigger>
            <TabsTrigger value="routes">Routes ({routes.length})</TabsTrigger>
          </TabsList>

          <TabsContent value="parties">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle className="text-base">
                      Transporters &amp; Operators
                    </CardTitle>
                    <CardDescription>
                      Manage default mamul rates and contact details.
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="relative w-52">
                      <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                      <Input
                        placeholder="Search party..."
                        className="pl-8"
                        value={partySearch}
                        onChange={(e) => setPartySearch(e.target.value)}
                      />
                    </div>
                    <Select
                      value={partyFilter}
                      onValueChange={(val) => val && setPartyFilter(val)}
                    >
                      <SelectTrigger className="w-40">
                        <SelectValue>
                          {
                            (
                              {
                                ALL: "All Roles",
                                TRANSPORTER: "Transporters",
                                OPERATOR: "Operators",
                                BOTH: "Both",
                              } as Record<string, string>
                            )[partyFilter]
                          }
                        </SelectValue>
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="ALL">All Roles</SelectItem>
                        <SelectItem value="TRANSPORTER">Transporters</SelectItem>
                        <SelectItem value="OPERATOR">Operators</SelectItem>
                        <SelectItem value="BOTH">Both</SelectItem>
                      </SelectContent>
                    </Select>
                    <FilteredExportButtons
                      onExcel={() =>
                        downloadManagerExportApi("parties", "excel", {
                          party_type: partyFilter,
                          search: partySearch,
                        })
                      }
                      onPdf={() =>
                        downloadManagerExportApi("parties", "pdf", {
                          party_type: partyFilter,
                          search: partySearch,
                        })
                      }
                    />
                    {canWrite && (
                      <Button
                        onClick={openNewParty}
                        className="bg-blue-600 hover:bg-blue-700"
                      >
                        <Plus className="mr-1.5 h-4 w-4" />
                        Add Party
                      </Button>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Name</TableHead>
                      <TableHead>Role</TableHead>
                      <TableHead>City</TableHead>
                      <TableHead>Phone</TableHead>
                      <TableHead>Default Mamul</TableHead>
                      {canWrite && <TableHead className="text-right">Action</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {parties.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={6} className="text-center text-slate-500">
                          No parties found.
                        </TableCell>
                      </TableRow>
                    ) : (
                      parties.map((p) => (
                        <TableRow key={p.id}>
                          <TableCell className="font-medium">{p.name}</TableCell>
                          <TableCell>
                            <Badge variant="outline">{p.party_type}</Badge>
                          </TableCell>
                          <TableCell className="text-sm text-slate-600">
                            {p.city || "—"}
                          </TableCell>
                          <TableCell className="text-sm text-slate-600">
                            {p.phone || "—"}
                          </TableCell>
                          <TableCell className="text-sm text-slate-700">
                            {p.default_mamul != null ? `₹${p.default_mamul}` : "—"}
                          </TableCell>
                          {canWrite && (
                            <TableCell className="text-right">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => openEditParty(p)}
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
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="drivers">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle className="text-base">Fleet Drivers</CardTitle>
                    <CardDescription>
                      Manage drivers for owned trucks with license &amp; contact details.
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="relative w-52">
                      <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                      <Input
                        placeholder="Search driver, phone, DL..."
                        className="pl-8"
                        value={driverSearch}
                        onChange={(e) => setDriverSearch(e.target.value)}
                      />
                    </div>
                    <FilteredExportButtons
                      onExcel={() =>
                        downloadManagerExportApi("drivers", "excel", {
                          search: driverSearch,
                        })
                      }
                      onPdf={() =>
                        downloadManagerExportApi("drivers", "pdf", {
                          search: driverSearch,
                        })
                      }
                    />
                    {canWrite && (
                      <Button
                        onClick={openNewDriver}
                        className="bg-blue-600 hover:bg-blue-700"
                      >
                        <Plus className="mr-1.5 h-4 w-4" />
                        Add Driver
                      </Button>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Driver Name</TableHead>
                      <TableHead>Phone</TableHead>
                      <TableHead>License No. / Expiry</TableHead>
                      <TableHead>Assigned Vehicle</TableHead>
                      <TableHead>Monthly Salary</TableHead>
                      {canWrite && <TableHead className="text-right">Action</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {drivers.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={6} className="text-center text-slate-500">
                          No drivers added yet. Click &ldquo;Add Driver&rdquo; or assign
                          one inside Vehicles Registry.
                        </TableCell>
                      </TableRow>
                    ) : (
                      drivers.map((d) => {
                        const assigned = vehicles.filter(
                          (v) => v.assigned_driver_id === d.id
                        );
                        return (
                          <TableRow key={d.id}>
                            <TableCell className="font-semibold text-slate-900">
                              {d.name}
                            </TableCell>
                            <TableCell className="text-xs text-slate-700">
                              {d.phone ? (
                                <span className="inline-flex items-center gap-1">
                                  <Phone className="h-3 w-3 text-blue-600" />
                                  {d.phone}
                                </span>
                              ) : (
                                "—"
                              )}
                            </TableCell>
                            <TableCell className="text-xs text-slate-600">
                              {d.license_no ? (
                                <span className="inline-flex items-center gap-1 font-mono">
                                  <IdCard className="h-3 w-3 text-emerald-600" />
                                  {d.license_no}
                                  {d.license_expiry ? ` (${d.license_expiry})` : ""}
                                </span>
                              ) : (
                                "—"
                              )}
                            </TableCell>
                            <TableCell>
                              {assigned.length > 0 ? (
                                <div className="flex flex-wrap gap-1">
                                  {assigned.map((v) => (
                                    <Badge
                                      key={v.id}
                                      variant="outline"
                                      className="border-emerald-200 bg-emerald-50 text-emerald-800"
                                    >
                                      {v.vehicle_no}
                                    </Badge>
                                  ))}
                                </div>
                              ) : (
                                <span className="text-xs text-slate-400">
                                  Unassigned
                                </span>
                              )}
                            </TableCell>
                            <TableCell className="text-xs tabular-nums">
                              {d.monthly_salary != null
                                ? `₹${d.monthly_salary.toLocaleString("en-IN")}`
                                : "—"}
                            </TableCell>
                            {canWrite && (
                              <TableCell className="text-right">
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => openEditDriver(d)}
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

          <TabsContent value="routes">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle className="text-base">Standard Routes</CardTitle>
                    <CardDescription>
                      Reference freight and default Hammali by corridor.
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="relative w-52">
                      <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                      <Input
                        placeholder="Search origin/dest..."
                        className="pl-8"
                        value={routeSearch}
                        onChange={(e) => setRouteSearch(e.target.value)}
                      />
                    </div>
                    <FilteredExportButtons
                      onExcel={() =>
                        downloadManagerExportApi("routes", "excel", {
                          search: routeSearch,
                        })
                      }
                      onPdf={() =>
                        downloadManagerExportApi("routes", "pdf", {
                          search: routeSearch,
                        })
                      }
                    />
                    {canWrite && (
                      <Button
                        onClick={openNewRoute}
                        className="bg-blue-600 hover:bg-blue-700"
                      >
                        <Plus className="mr-1.5 h-4 w-4" />
                        Add Route
                      </Button>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Origin</TableHead>
                      <TableHead>Destination</TableHead>
                      <TableHead>Ref Party Fair</TableHead>
                      <TableHead>Ref Operator Fair</TableHead>
                      <TableHead>Default Hammali</TableHead>
                      {canWrite && <TableHead className="text-right">Action</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {routes.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={6} className="text-center text-slate-500">
                          No routes found.
                        </TableCell>
                      </TableRow>
                    ) : (
                      routes.map((r) => (
                        <TableRow key={r.id}>
                          <TableCell className="font-medium">{r.origin}</TableCell>
                          <TableCell className="font-medium">{r.destination}</TableCell>
                          <TableCell>
                            {r.reference_party_fair != null
                              ? `₹${r.reference_party_fair.toLocaleString()}`
                              : "—"}
                          </TableCell>
                          <TableCell>
                            {r.reference_operator_fair != null
                              ? `₹${r.reference_operator_fair.toLocaleString()}`
                              : "—"}
                          </TableCell>
                          <TableCell>
                            {r.default_hammali != null
                              ? `₹${r.default_hammali.toLocaleString()}`
                              : "—"}
                          </TableCell>
                          {canWrite && (
                            <TableCell className="text-right">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => openEditRoute(r)}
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
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* Party Dialog */}
      <Dialog open={partyDialog} onOpenChange={setPartyDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editingParty ? "Edit Party" : "Add Party"}</DialogTitle>
            <DialogDescription>
              Add a Transporter (client) or Fleet Operator.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={saveParty} className="space-y-4">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="space-y-1.5">
              <Label>Name *</Label>
              <Input
                value={partyForm.name}
                onChange={(e) => setPartyForm({ ...partyForm, name: e.target.value })}
                placeholder="Enter party name"
                required
              />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Party Role *</Label>
                <Select
                  value={partyForm.party_type}
                  onValueChange={(v) =>
                    setPartyForm({ ...partyForm, party_type: v as PartyType })
                  }
                >
                  <SelectTrigger>
                    <SelectValue>
                      {
                        (
                          {
                            TRANSPORTER: "Transporter",
                            OPERATOR: "Operator",
                            BOTH: "Both",
                          } as Record<string, string>
                        )[partyForm.party_type]
                      }
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="TRANSPORTER">Transporter</SelectItem>
                    <SelectItem value="OPERATOR">Operator</SelectItem>
                    <SelectItem value="BOTH">Both</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label>Default Mamul (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={partyForm.default_mamul}
                  onChange={(e) =>
                    setPartyForm({ ...partyForm, default_mamul: e.target.value })
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label>City</Label>
                <Input
                  value={partyForm.city}
                  onChange={(e) => setPartyForm({ ...partyForm, city: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Phone</Label>
                <Input
                  value={partyForm.phone}
                  onChange={(e) => setPartyForm({ ...partyForm, phone: e.target.value })}
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setPartyDialog(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Save Party"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Driver Dialog */}
      <Dialog open={driverDialog} onOpenChange={setDriverDialog}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>{editingDriver ? "Edit Driver" : "Add Driver"}</DialogTitle>
            <DialogDescription>
              Store driver contact, driving license details, and salary info.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={saveDriver} className="space-y-4">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Driver Name *</Label>
                <Input
                  value={driverForm.name}
                  onChange={(e) =>
                    setDriverForm({ ...driverForm, name: e.target.value })
                  }
                  placeholder="e.g. Suresh Yadav"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label>Mobile Number</Label>
                <Input
                  value={driverForm.phone}
                  onChange={(e) =>
                    setDriverForm({ ...driverForm, phone: e.target.value })
                  }
                  placeholder="98XXXXXXXX"
                />
              </div>
              <div className="space-y-1.5">
                <Label>Driving License No.</Label>
                <Input
                  value={driverForm.license_no}
                  onChange={(e) =>
                    setDriverForm({ ...driverForm, license_no: e.target.value })
                  }
                  placeholder="MH04XXXXXXXXXXX"
                />
              </div>
              <div className="space-y-1.5">
                <Label>License Expiry</Label>
                <Input
                  type="date"
                  value={driverForm.license_expiry}
                  onChange={(e) =>
                    setDriverForm({ ...driverForm, license_expiry: e.target.value })
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label>Emergency Contact</Label>
                <Input
                  value={driverForm.emergency_contact}
                  onChange={(e) =>
                    setDriverForm({
                      ...driverForm,
                      emergency_contact: e.target.value,
                    })
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label>Monthly Salary (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={driverForm.monthly_salary}
                  onChange={(e) =>
                    setDriverForm({ ...driverForm, monthly_salary: e.target.value })
                  }
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label>Notes / Address</Label>
                <Input
                  value={driverForm.notes}
                  onChange={(e) =>
                    setDriverForm({ ...driverForm, notes: e.target.value })
                  }
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setDriverDialog(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Save Driver"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Route Dialog */}
      <Dialog open={routeDialog} onOpenChange={setRouteDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editingRoute ? "Edit Route" : "Add Route"}</DialogTitle>
            <DialogDescription>
              Standardize origin, destination, and reference freight rates.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={saveRoute} className="space-y-4">
            {formError && (
              <div className="rounded bg-red-50 p-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Origin *</Label>
                <Input
                  value={routeForm.origin}
                  onChange={(e) =>
                    setRouteForm({ ...routeForm, origin: e.target.value })
                  }
                  placeholder="Sohna"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label>Destination *</Label>
                <Input
                  value={routeForm.destination}
                  onChange={(e) =>
                    setRouteForm({ ...routeForm, destination: e.target.value })
                  }
                  placeholder="Kandiwali"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label>Ref Party Fair (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={routeForm.reference_party_fair}
                  onChange={(e) =>
                    setRouteForm({
                      ...routeForm,
                      reference_party_fair: e.target.value,
                    })
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label>Ref Operator Fair (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={routeForm.reference_operator_fair}
                  onChange={(e) =>
                    setRouteForm({
                      ...routeForm,
                      reference_operator_fair: e.target.value,
                    })
                  }
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label>Default Hammali (₹)</Label>
                <Input
                  type="number"
                  min={0}
                  value={routeForm.default_hammali}
                  onChange={(e) =>
                    setRouteForm({ ...routeForm, default_hammali: e.target.value })
                  }
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setRouteDialog(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving}
                className="bg-blue-600 hover:bg-blue-700"
              >
                {saving ? "Saving..." : "Save Route"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
