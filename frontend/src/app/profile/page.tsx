"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  CheckCircle2,
  Gauge,
  History,
  Info,
  KeyRound,
  Save,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import {
  EffectiveKmRate,
  getEffectiveKmRateApi,
  getProfileOverviewApi,
  listVehiclesApi,
  ProfileOverview,
  updateMyProfileApi,
  upsertKmRateRuleApi,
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export default function ProfilePage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const isAdmin = Boolean(user && user.role === "admin");

  const [overview, setOverview] = useState<ProfileOverview | null>(null);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);

  // Account Profile form
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);

  // KM Fair Charge form (Admin only)
  const [rateScope, setRateScope] = useState("ALL");
  const [kmRate, setKmRate] = useState("18");
  const [effectiveFrom, setEffectiveFrom] = useState("");
  const [rateNote, setRateNote] = useState("");
  const [savingRate, setSavingRate] = useState(false);

  // Date Lookup Preview
  const [checkVehicle, setCheckVehicle] = useState("ALL");
  const [checkDate, setCheckDate] = useState("");
  const [checkedRate, setCheckedRate] = useState<EffectiveKmRate | null>(null);

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      getProfileOverviewApi(),
      listVehiclesApi({ ownership_type: "OWNED_COMMERCIAL" }),
    ])
      .then(([ov, vList]) => {
        if (!active) return;
        setOverview(ov);
        setVehicles(vList);
        setFullName(ov.user.full_name || "");
        setEmail(ov.user.email || "");
        setKmRate(String(ov.current_global_km_rate ?? 18));
        const todayIso = new Date().toISOString().slice(0, 10);
        setEffectiveFrom((prev) => prev || todayIso);
        setCheckDate((prev) => prev || todayIso);
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(
          err instanceof Error ? err.message : "Failed to load profile"
        );
      });
    return () => {
      active = false;
    };
  }, [user]);

  async function refreshOverview() {
    const ov = await getProfileOverviewApi();
    setOverview(ov);
    setFullName(ov.user.full_name || "");
    setEmail(ov.user.email || "");
  }

  async function handleSaveProfile(e: React.FormEvent) {
    e.preventDefault();
    setSavingProfile(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await updateMyProfileApi({
        full_name: fullName,
        email,
        ...(newPassword
          ? { current_password: currentPassword, new_password: newPassword }
          : {}),
      });
      setCurrentPassword("");
      setNewPassword("");
      await refreshOverview();
      setStatusMsg("Profile details updated.");
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not update profile"
      );
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleSaveKmRate(e: React.FormEvent) {
    e.preventDefault();
    setSavingRate(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const saved = await upsertKmRateRuleApi({
        km_rate: Number(kmRate),
        effective_from: effectiveFrom,
        vehicle_no: rateScope,
        notes: rateNote || null,
      });
      setRateNote("");
      await refreshOverview();
      setStatusMsg(
        `Saved KM Fair Charge ₹${saved.km_rate}/km (${
          saved.vehicle_no === "ALL" ? "All Owned Vehicles" : saved.vehicle_no
        }) effective from ${saved.effective_from}. Historical data before ${saved.effective_from} remains untouched.`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not save KM rate rule"
      );
    } finally {
      setSavingRate(false);
    }
  }

  async function handleCheckRate() {
    setErrorMsg(null);
    try {
      const res = await getEffectiveKmRateApi(checkVehicle, checkDate);
      setCheckedRate(res);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to look up effective rate"
      );
    }
  }

  if (loading || !user) return null;

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
            <UserIcon className="h-6 w-6 text-blue-600" />
            Profile &amp; KM Fair Charge Settings
          </h1>
          <p className="text-sm text-slate-500">
            Manage your account profile and Admin-controlled KM fair rate
            schedule with date-effective preservation.
          </p>
        </div>

        {errorMsg && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {errorMsg}
          </div>
        )}

        {statusMsg && (
          <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
            <span>{statusMsg}</span>
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Account Profile Section */}
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
                Account Profile
              </CardTitle>
              <CardDescription>
                Signed in as{" "}
                <span className="font-semibold text-slate-800">
                  {overview?.user.username || user.username}
                </span>{" "}
                (Role:{" "}
                <Badge variant="outline" className="capitalize">
                  {user.role}
                </Badge>
                )
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSaveProfile} className="space-y-3">
                <div>
                  <Label className="text-xs">Full Name *</Label>
                  <Input
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
                <div>
                  <Label className="text-xs">Email Address</Label>
                  <Input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@beniwallogistics.com"
                  />
                </div>
                <div className="border-t pt-3">
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-600">
                    <KeyRound className="h-3.5 w-3.5" />
                    Change Password (Optional)
                  </p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    <div>
                      <Label className="text-xs">Current Password</Label>
                      <Input
                        type="password"
                        value={currentPassword}
                        onChange={(e) => setCurrentPassword(e.target.value)}
                        placeholder="Required to change"
                      />
                    </div>
                    <div>
                      <Label className="text-xs">New Password</Label>
                      <Input
                        type="password"
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        placeholder="Min 6 characters"
                      />
                    </div>
                  </div>
                </div>
                <Button
                  type="submit"
                  disabled={savingProfile}
                  className="w-full bg-slate-900 hover:bg-slate-800"
                >
                  <Save className="mr-1.5 h-4 w-4" />
                  {savingProfile ? "Saving..." : "Update Account Profile"}
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* KM Fair Charge Profile Section */}
          <Card className="lg:col-span-7">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Gauge className="h-4 w-4 text-blue-600" />
                    KM Fair Charge Configuration (₹ / km)
                  </CardTitle>
                  <CardDescription>
                    Controls Driver Settlement KM* calculation for new &amp;
                    future round-trip cycles.
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <Badge className="bg-blue-600 text-white">
                    Active Today: ₹{overview?.current_global_km_rate ?? 18}/km
                  </Badge>
                  {overview?.next_scheduled_rule && (
                    <Badge variant="outline" className="border-amber-300 bg-amber-50 text-amber-800">
                      Upcoming: ₹{overview.next_scheduled_rule.km_rate}/km from{" "}
                      {overview.next_scheduled_rule.effective_from}
                    </Badge>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-start gap-2.5 rounded-lg border border-blue-200 bg-blue-50/70 p-3 text-xs text-blue-950">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
                <div>
                  <strong>Future-Only Policy:</strong> Any change saved here
                  applies <strong>only from the selected Effective From date</strong>{" "}
                  onward. Past trips and historical round-trip cycles keep their
                  original KM rate and totals untouched.
                </div>
              </div>

              {!isAdmin ? (
                <p className="text-xs text-slate-500">
                  Only Admin users can modify the KM Fair Charge schedule.
                </p>
              ) : (
                <form
                  onSubmit={handleSaveKmRate}
                  className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50/50 p-4 sm:grid-cols-2"
                >
                  <div>
                    <Label className="text-xs">Vehicle Scope *</Label>
                    <Select
                      value={rateScope}
                      onValueChange={(v) => v && setRateScope(v)}
                    >
                      <SelectTrigger className="w-full bg-white">
                        <SelectValue>
                          {rateScope === "ALL"
                            ? "All Owned Commercial Vehicles"
                            : rateScope}
                        </SelectValue>
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="ALL">
                          All Owned Commercial Vehicles
                        </SelectItem>
                        {vehicles.map((v) => (
                          <SelectItem key={v.id} value={v.vehicle_no}>
                            {v.vehicle_no}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label className="text-xs">New KM Fair Charge (₹/km) *</Label>
                    <Input
                      type="number"
                      step="0.5"
                      min="1"
                      value={kmRate}
                      onChange={(e) => setKmRate(e.target.value)}
                      required
                    />
                  </div>
                  <div>
                    <Label className="text-xs">Effective From Date *</Label>
                    <Input
                      type="date"
                      value={effectiveFrom}
                      onChange={(e) => setEffectiveFrom(e.target.value)}
                      required
                    />
                  </div>
                  <div>
                    <Label className="text-xs">Reason / Note</Label>
                    <Input
                      value={rateNote}
                      onChange={(e) => setRateNote(e.target.value)}
                      placeholder="e.g. Diesel rate revision from Jan"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <Button
                      type="submit"
                      disabled={savingRate}
                      className="w-full bg-blue-600 hover:bg-blue-700"
                    >
                      <Save className="mr-1.5 h-4 w-4" />
                      {savingRate
                        ? "Saving Rule..."
                        : "Save Effective KM Fair Charge"}
                    </Button>
                  </div>
                </form>
              )}

              {/* Quick Date Verification Lookup */}
              <div className="flex flex-wrap items-end gap-2 rounded-lg border border-slate-200 p-3">
                <div>
                  <Label className="text-[11px] text-slate-500">
                    Verify Rate for Vehicle
                  </Label>
                  <Select
                    value={checkVehicle}
                    onValueChange={(v) => v && setCheckVehicle(v)}
                  >
                    <SelectTrigger className="h-8 w-44 bg-white text-xs">
                      <SelectValue>
                        {checkVehicle === "ALL" ? "All Vehicles" : checkVehicle}
                      </SelectValue>
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ALL">All Vehicles</SelectItem>
                      {vehicles.map((v) => (
                        <SelectItem key={v.id} value={v.vehicle_no}>
                          {v.vehicle_no}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className="text-[11px] text-slate-500">
                    As of Trip Date
                  </Label>
                  <Input
                    type="date"
                    className="h-8 w-40 text-xs"
                    value={checkDate}
                    onChange={(e) => setCheckDate(e.target.value)}
                  />
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="h-8 text-xs"
                  onClick={handleCheckRate}
                >
                  Check Applicable Rate
                </Button>
                {checkedRate && (
                  <Badge variant="outline" className="h-8 bg-emerald-50 text-emerald-800">
                    {checkedRate.as_of_date}: ₹{checkedRate.km_rate}/km (
                    {checkedRate.rule_scope})
                  </Badge>
                )}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* KM Rate Effective History Table */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <History className="h-4 w-4 text-slate-600" />
              KM Fair Charge Schedule &amp; History
            </CardTitle>
            <CardDescription>
              Audit log showing exactly when each KM rate starts applying.
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Effective From</TableHead>
                  <TableHead>Scope / Vehicle</TableHead>
                  <TableHead className="text-right">KM Rate</TableHead>
                  <TableHead>Note</TableHead>
                  <TableHead>Updated By</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(overview?.rate_rules || []).map((rule) => (
                  <TableRow key={rule.id}>
                    <TableCell className="font-semibold text-slate-900">
                      {rule.effective_from}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">
                        {rule.vehicle_no === "ALL"
                          ? "All Owned Vehicles"
                          : rule.vehicle_no}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right font-bold text-blue-700">
                      ₹{rule.km_rate}/km
                    </TableCell>
                    <TableCell className="text-xs text-slate-600">
                      {rule.notes || "—"}
                    </TableCell>
                    <TableCell className="text-xs text-slate-500">
                      {rule.updated_by_name || "System"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
