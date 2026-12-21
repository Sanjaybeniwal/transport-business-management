"use client";

import React from "react";
import Link from "next/link";
import { IdCard, Phone, Truck, UserCheck, UserPlus } from "lucide-react";
import { Party, Vehicle } from "@/lib/api";
import { SuggestionOption } from "@/components/suggestion-input";

const OWNERSHIP_SHORT: Record<string, string> = {
  OWNED_COMMERCIAL: "Owned",
  OWNED_SUPPORT: "Support",
  MARKET: "Market",
};

export function toVehicleOptions(vehicles: Vehicle[]): SuggestionOption<Vehicle>[] {
  return vehicles.map((v) => ({
    id: v.id,
    label: v.vehicle_no,
    sublabel: v.assigned_driver_name
      ? `Driver: ${v.assigned_driver_name}${
          v.assigned_driver_phone ? ` (${v.assigned_driver_phone})` : ""
        }`
      : v.default_operator_name
      ? `Operator: ${v.default_operator_name}`
      : v.chassis_no
      ? `Chassis: ${v.chassis_no}`
      : undefined,
    badge: OWNERSHIP_SHORT[v.ownership_type] || v.ownership_type,
    raw: v,
  }));
}

export function toPartyOptions(parties: Party[]): SuggestionOption<Party>[] {
  return parties.map((p) => {
    const bits: string[] = [];
    if (p.city) bits.push(p.city);
    if (p.phone) bits.push(p.phone);
    if (p.default_mamul != null && p.default_mamul > 0) {
      bits.push(`Mamul ₹${p.default_mamul}`);
    }
    return {
      id: p.id,
      label: p.name,
      sublabel: bits.length > 0 ? bits.join(" · ") : undefined,
      badge:
        p.party_type === "TRANSPORTER"
          ? "Transporter"
          : p.party_type === "OPERATOR"
          ? "Operator"
          : "Both",
      raw: p,
    };
  });
}

export function VehicleAutoInfo({ vehicle }: { vehicle?: Vehicle }) {
  if (!vehicle) return null;
  const parts: string[] = [
    OWNERSHIP_SHORT[vehicle.ownership_type] || vehicle.ownership_type,
  ];
  if (vehicle.assigned_driver_name) {
    parts.push(
      `Driver: ${vehicle.assigned_driver_name}${
        vehicle.assigned_driver_phone ? ` (${vehicle.assigned_driver_phone})` : ""
      }`
    );
  }
  if (vehicle.default_operator_name) {
    parts.push(`Op: ${vehicle.default_operator_name}`);
  }
  if (vehicle.chassis_no) {
    parts.push(`Chassis: ${vehicle.chassis_no}`);
  }
  if (vehicle.compliance?.insurance_expiry) {
    parts.push(`Ins: ${vehicle.compliance.insurance_expiry}`);
  }
  return (
    <div className="mt-1 flex items-center gap-1.5 rounded bg-slate-100 px-2 py-1 text-[11px] text-slate-700">
      <Truck className="h-3 w-3 shrink-0 text-blue-600" />
      <span className="truncate">{parts.join(" · ")}</span>
    </div>
  );
}

export function PartyAutoInfo({
  party,
  labelPrefix,
}: {
  party?: Party;
  labelPrefix?: string;
}) {
  if (!party) return null;
  const parts: string[] = [];
  if (labelPrefix) parts.push(labelPrefix);
  if (party.city) parts.push(party.city);
  if (party.phone) parts.push(party.phone);
  if (party.default_mamul != null && party.default_mamul > 0) {
    parts.push(`Default Mamul: ₹${party.default_mamul}`);
  }
  if (parts.length === 0) {
    parts.push(`Saved ${party.party_type.toLowerCase()}`);
  }
  return (
    <div className="mt-1 flex items-center gap-1.5 rounded bg-slate-100 px-2 py-1 text-[11px] text-slate-700">
      <UserCheck className="h-3 w-3 shrink-0 text-emerald-600" />
      <span className="truncate">{parts.join(" · ")}</span>
    </div>
  );
}

/**
 * Prominent banner for Owned Commercial vehicles displaying their assigned driver
 * details and direct link to assign/update the driver in Vehicles Registry.
 */
export function AssignedDriverBanner({ vehicle }: { vehicle?: Vehicle }) {
  if (!vehicle) return null;
  const hasDriver = Boolean(vehicle.assigned_driver_name);
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-2.5 text-xs shadow-xs">
      <div className="flex flex-wrap items-center gap-3">
        <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
          <UserCheck
            className={`h-4 w-4 ${hasDriver ? "text-emerald-600" : "text-slate-400"}`}
          />
          {vehicle.vehicle_no} Driver:
        </span>
        {hasDriver ? (
          <>
            <span className="rounded bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-800 border border-emerald-200">
              {vehicle.assigned_driver_name}
            </span>
            {vehicle.assigned_driver_phone && (
              <span className="inline-flex items-center gap-1 text-slate-600">
                <Phone className="h-3.5 w-3.5 text-blue-600" />
                {vehicle.assigned_driver_phone}
              </span>
            )}
            {vehicle.assigned_driver_license_no && (
              <span className="inline-flex items-center gap-1 font-mono text-slate-600">
                <IdCard className="h-3.5 w-3.5 text-slate-500" />
                DL: {vehicle.assigned_driver_license_no}
              </span>
            )}
          </>
        ) : (
          <span className="text-slate-500">
            No driver assigned yet for this truck.
          </span>
        )}
      </div>
      <Link
        href="/vehicles"
        className="inline-flex items-center gap-1 font-medium text-blue-600 hover:underline"
      >
        <UserPlus className="h-3.5 w-3.5" />
        {hasDriver ? "Change / Edit Driver" : "Assign or Add Driver"}
      </Link>
    </div>
  );
}
