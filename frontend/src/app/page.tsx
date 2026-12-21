"use client";

import React, { useEffect, useState } from "react";
import {
  Truck,
  Anchor,
  ShieldCheck,
  Clock,
  MapPin,
  Phone,
  Mail,
  ArrowRight,
  CheckCircle2,
  Building2,
  MessageSquare,
  Navigation,
  Menu,
  X,
} from "lucide-react";
import {
  getPublicWebsiteSettingsApi,
  submitPublicInquiryApi,
  WebsiteSettings,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const FALLBACK_SETTINGS: WebsiteSettings = {
  company_name: "Beniwal Logistics",
  short_name: "BUTS",
  domain: "beniwallogistics.com",
  tagline: "Pan-India Full Truckload, Port Container & Dedicated Fleet Solutions",
  hero_badge: "beniwallogistics.com • Western Ports ↔ North India",
  hero_title: "Dependable Heavy Freight Across India’s Busiest Industrial Corridors",
  hero_subtitle:
    "Beniwal Logistics operates dedicated owned commercial trailers and a trusted attached fleet across Mumbai, JNPT, Bhiwandi, Vapi, Delhi NCR, Haridwar, Punjab, and Himachal Pradesh with transparent POD tracking.",
  primary_cta_label: "Request Freight Quote",
  secondary_cta_label: "Call Dispatch",
  about_title: "Direct Accountability from Loading Point to Unloading POD",
  about_description:
    "Operating under BUTS (Beniwal United Transport Service), our dispatch desks in Bhiwandi/Mumbai and Delhi NCR coordinate daily commercial placements for factories, freight forwarders, and distributors.",
  phone: "+91 98200 00000",
  whatsapp: "+91 98200 00000",
  email: "dispatch@beniwallogistics.com",
  head_office: "Bhiwandi & Navi Mumbai / JNPT Logistics Corridor, Maharashtra",
  branch_office: "Sohna / Gurgaon — Delhi NCR Dispatch Desk, Haryana",
  working_hours: "Mon – Sat: 8:00 AM – 9:00 PM IST • 24×7 En-Route Support",
  gst_note: "GST & E-Way Bill Compliant Freight Carrier",
  footer_note: "© Beniwal Logistics • beniwallogistics.com",
  show_stats: true,
  show_services: true,
  show_fleet: true,
  show_corridors: true,
  show_about: true,
  show_contact_form: true,
  stats: [
    { label: "Active Freight Corridors", value: "12+ States" },
    { label: "On-Schedule POD Delivery", value: "98.5%" },
    { label: "Port & Industrial Hubs", value: "JNPT • NCR • Baddi" },
    { label: "Dedicated Fleet Tracking", value: "24×7 GPS" },
  ],
  services: [
    {
      title: "Full Truckload (FTL) Pan-India",
      description:
        "Direct factory-to-warehouse multi-axle movement across Maharashtra, NCR, Punjab, Uttarakhand, Haryana, and Gujarat.",
      icon: "truck",
    },
    {
      title: "JNPT & Port-to-Inland Movement",
      description:
        "Priority import/export cargo clearance and linehaul connecting JNPT, Nhava Sheva, and Mundra ports to inland plants.",
      icon: "anchor",
    },
    {
      title: "Dedicated Contract Fleet",
      description:
        "GPS-monitored owned commercial trucks assigned on recurring weekly lanes with fixed transit SLAs and verified drivers.",
      icon: "shield",
    },
    {
      title: "Vetted Market Vehicle Placement",
      description:
        "Fast spot-market vehicle sourcing through screened fleet operators for peak seasonal dispatches and urgent loads.",
      icon: "clock",
    },
  ],
  fleet: [
    {
      title: "Owned Commercial Heavy Fleet",
      capacity: "20 ft – 32 ft MXL / Trailers",
      route_focus: "Mumbai • Haridwar • Ludhiana • Jammu",
      highlights:
        "24×7 GPS telemetry, timely preventive servicing, experienced highway drivers.",
    },
    {
      title: "32 ft Single & Multi-Axle Closed Containers",
      capacity: "7 MT – 18 MT",
      route_focus: "Bhiwandi • Sohna • Faridabad • Vapi",
      highlights:
        "Weather-proof palletized FMCG, auto-component, and pharma cargo handling.",
    },
    {
      title: "Open Body & Industrial Trailers",
      capacity: "21 MT – 35 MT",
      route_focus: "JNPT • Baddi • Chandigarh • Ahmedabad",
      highlights:
        "Heavy machinery, steel coils, packaging rolls, and project consignments.",
    },
  ],
  corridors: [
    {
      origin: "Bhiwandi / JNPT Mumbai",
      destination: "Delhi NCR / Sohna / Faridabad",
      transit_note: "Daily scheduled dispatch • Express FTL",
    },
    {
      origin: "Mumbai / Khopoli",
      destination: "Ludhiana / Jalandhar / Amritsar",
      transit_note: "Punjab industrial & export belt",
    },
    {
      origin: "Haridwar / Bhagwanpur / Roorkee",
      destination: "JNPT / Bhiwandi / Kandivali",
      transit_note: "Uttarakhand FMCG & industrial return lane",
    },
    {
      origin: "Vapi / Baroda / Gandhidham",
      destination: "Zirakpur / Baddi / Jammu",
      transit_note: "Gujarat–North pharma & chemical corridor",
    },
    {
      origin: "Bhiwandi / Vasai",
      destination: "Ambala / Kurukshetra / Patiala",
      transit_note: "Reliable round-trip fleet availability",
    },
    {
      origin: "Gurgaon / Manesar",
      destination: "Pune / Chakan / Vapi",
      transit_note: "Auto & manufacturing component linehaul",
    },
  ],
};

function ServiceIcon({ name }: { name: string }) {
  const cls = "h-5 w-5 text-blue-600";
  switch (name.toLowerCase()) {
    case "anchor":
      return <Anchor className={cls} />;
    case "shield":
      return <ShieldCheck className={cls} />;
    case "clock":
      return <Clock className={cls} />;
    default:
      return <Truck className={cls} />;
  }
}

export default function PublicWebsiteHomePage() {
  const [site, setSite] = useState<WebsiteSettings>(FALLBACK_SETTINGS);
  const [mobileMenu, setMobileMenu] = useState(false);

  const [quoteForm, setQuoteForm] = useState({
    name: "",
    company: "",
    phone: "",
    email: "",
    from_location: "",
    to_location: "",
    vehicle_type: "",
    weight_or_load: "",
    message: "",
    company_website: "",
  });
  const [formToken, setFormToken] = useState<string>("");
  const [submitting, setSubmitting] = useState(false);
  const [submittedId, setSubmittedId] = useState<string | null>(null);
  const [quoteError, setQuoteError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getPublicWebsiteSettingsApi()
      .then((data) => {
        if (active && data) {
          setSite(data);
          if (data.form_token) setFormToken(data.form_token);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const telHref = `tel:${site.phone.replace(/[^+\d]/g, "")}`;
  const waNumber = (site.whatsapp || site.phone).replace(/[^\d]/g, "");
  const waHref = waNumber ? `https://wa.me/${waNumber}` : "#quote-form";

  async function handleQuoteSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setQuoteError(null);
    setSubmittedId(null);
    try {
      const saved = await submitPublicInquiryApi({
        ...quoteForm,
        form_token: formToken || site.form_token || "",
      });
      setSubmittedId(saved.id);
      setQuoteForm({
        name: "",
        company: "",
        phone: "",
        email: "",
        from_location: "",
        to_location: "",
        vehicle_type: "",
        weight_or_load: "",
        message: "",
        company_website: "",
      });
      getPublicWebsiteSettingsApi()
        .then((fresh) => {
          if (fresh?.form_token) setFormToken(fresh.form_token);
        })
        .catch(() => {});
    } catch (err) {
      setQuoteError(
        err instanceof Error ? err.message : "Could not send quote request."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Public Top Navigation Bar — ZERO Login or Admin Buttons */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <a href="#" className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-950 text-white shadow-sm">
              <Truck className="h-5 w-5 text-amber-400" />
            </div>
            <div>
              <span className="block text-base font-bold tracking-tight text-slate-950">
                {site.company_name}
              </span>
              <p className="hidden text-[11px] text-slate-500 md:block">
                {site.short_name} Freight Network
              </p>
            </div>
          </a>

          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex">
            {site.show_services && (
              <a href="#services" className="transition hover:text-slate-950">
                Services
              </a>
            )}
            {site.show_fleet && (
              <a href="#fleet" className="transition hover:text-slate-950">
                Our Fleet
              </a>
            )}
            {site.show_corridors && (
              <a href="#corridors" className="transition hover:text-slate-950">
                Corridors
              </a>
            )}
            {site.show_about && (
              <a href="#about" className="transition hover:text-slate-950">
                About
              </a>
            )}
            <a href="#contact" className="transition hover:text-slate-950">
              Contact
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <a
              href={telHref}
              className="hidden items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 lg:inline-flex"
            >
              <Phone className="h-3.5 w-3.5 text-blue-600" />
              {site.phone}
            </a>
            <a
              href="#quote-form"
              className="hidden rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-blue-700 sm:inline-flex"
            >
              {site.primary_cta_label}
            </a>
            <button
              type="button"
              onClick={() => setMobileMenu((v) => !v)}
              aria-label="Toggle navigation"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-700 md:hidden"
            >
              {mobileMenu ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {mobileMenu && (
          <div className="border-t border-slate-200 bg-white px-4 py-3 md:hidden">
            <div className="flex flex-col space-y-2.5 text-sm font-medium text-slate-700">
              {site.show_services && (
                <a href="#services" onClick={() => setMobileMenu(false)}>
                  Services
                </a>
              )}
              {site.show_fleet && (
                <a href="#fleet" onClick={() => setMobileMenu(false)}>
                  Our Fleet
                </a>
              )}
              {site.show_corridors && (
                <a href="#corridors" onClick={() => setMobileMenu(false)}>
                  Corridors
                </a>
              )}
              {site.show_about && (
                <a href="#about" onClick={() => setMobileMenu(false)}>
                  About Us
                </a>
              )}
              <a href="#contact" onClick={() => setMobileMenu(false)}>
                Contact &amp; Quote
              </a>
            </div>
          </div>
        )}
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-slate-950 text-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 20%, #2563eb 0%, transparent 45%), radial-gradient(circle at 80% 70%, #f59e0b 0%, transparent 40%)",
          }}
        />
        <div className="relative mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:py-24">
          <div className="space-y-6 lg:col-span-7">
            {site.hero_badge && (
              <div className="inline-flex items-center gap-2 rounded-full border border-slate-700/80 bg-slate-900/80 px-3.5 py-1 text-xs font-medium text-amber-300">
                <span className="h-2 w-2 rounded-full bg-emerald-400" />
                {site.hero_badge}
              </div>
            )}
            <h1 className="text-3xl font-bold leading-tight tracking-tight text-white sm:text-5xl">
              {site.hero_title}
            </h1>
            <p className="max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
              {site.hero_subtitle}
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <a
                href="#quote-form"
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-950/50 transition hover:bg-blue-500"
              >
                {site.primary_cta_label}
                <ArrowRight className="h-4 w-4" />
              </a>
              <a
                href={telHref}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/70 px-5 py-3 text-sm font-semibold text-slate-100 transition hover:bg-slate-800"
              >
                <Phone className="h-4 w-4 text-amber-400" />
                {site.secondary_cta_label}: {site.phone}
              </a>
            </div>
            <p className="text-xs text-slate-400">{site.tagline}</p>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/85 p-6 shadow-2xl backdrop-blur">
              <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-amber-400">
                    Dispatch Network
                  </p>
                  <p className="text-lg font-bold text-white">{site.company_name}</p>
                </div>
                <div className="rounded-lg bg-slate-800 px-2.5 py-1 text-xs font-semibold text-slate-200">
                  {site.short_name}
                </div>
              </div>
              <div className="space-y-4 text-sm">
                <div className="flex items-start gap-3">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-blue-400" />
                  <div>
                    <p className="text-xs text-slate-400">West / Port Hub</p>
                    <p className="font-medium text-slate-100">{site.head_office}</p>
                  </div>
                </div>
                {site.branch_office && (
                  <div className="flex items-start gap-3">
                    <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                    <div>
                      <p className="text-xs text-slate-400">North Dispatch Desk</p>
                      <p className="font-medium text-slate-100">{site.branch_office}</p>
                    </div>
                  </div>
                )}
                <div className="flex items-start gap-3">
                  <Clock className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <div>
                    <p className="text-xs text-slate-400">Operating Hours</p>
                    <p className="font-medium text-slate-100">{site.working_hours}</p>
                  </div>
                </div>
              </div>
              {site.gst_note && (
                <div className="mt-5 rounded-xl border border-emerald-500/20 bg-emerald-950/40 px-3.5 py-2.5 text-xs font-medium text-emerald-300">
                  <ShieldCheck className="mr-1.5 inline h-3.5 w-3.5" />
                  {site.gst_note}
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Stats Strip */}
      {site.show_stats && site.stats.length > 0 && (
        <section className="border-b border-slate-200 bg-slate-50">
          <div className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-4 py-8 sm:px-6 lg:grid-cols-4">
            {site.stats.map((st, idx) => (
              <div key={`${st.label}-${idx}`} className="space-y-1">
                <div className="text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">
                  {st.value}
                </div>
                <div className="text-xs font-medium text-slate-500">{st.label}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Services Section */}
      {site.show_services && site.services.length > 0 && (
        <section id="services" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <div className="mb-10 max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              Our Services
            </p>
            <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">
              End-to-End Commercial Road Freight Solutions
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Built for industrial manufacturers, clearing agents, and enterprise
              distribution across India.
            </p>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {site.services.map((srv, idx) => (
              <div
                key={`${srv.title}-${idx}`}
                className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs transition hover:border-blue-200 hover:shadow-md"
              >
                <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50">
                  <ServiceIcon name={srv.icon} />
                </div>
                <h3 className="text-base font-semibold text-slate-950">{srv.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {srv.description}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Fleet Section */}
      {site.show_fleet && site.fleet.length > 0 && (
        <section id="fleet" className="border-y border-slate-200 bg-slate-50">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
              <div className="max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
                  Commercial Fleet
                </p>
                <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">
                  Owned Heavy Vehicles &amp; Vetted Container Capacity
                </h2>
              </div>
              <a
                href="#quote-form"
                className="text-sm font-semibold text-blue-600 hover:text-blue-700"
              >
                Check vehicle availability →
              </a>
            </div>
            <div className="grid gap-6 md:grid-cols-3">
              {site.fleet.map((fl, idx) => (
                <div
                  key={`${fl.title}-${idx}`}
                  className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
                >
                  <div>
                    <div className="mb-3 inline-flex rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
                      {fl.capacity}
                    </div>
                    <h3 className="text-lg font-semibold text-slate-950">{fl.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-600">
                      {fl.highlights}
                    </p>
                  </div>
                  <div className="mt-5 border-t border-slate-100 pt-3 text-xs font-medium text-slate-500">
                    <Navigation className="mr-1.5 inline h-3.5 w-3.5 text-blue-600" />
                    {fl.route_focus}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Corridors Section */}
      {site.show_corridors && site.corridors.length > 0 && (
        <section id="corridors" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <div className="mb-10 max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              Network Coverage
            </p>
            <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">
              Primary Freight Corridors
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              High-frequency round-trip movements between Western ports/industrial belts
              and Northern manufacturing clusters.
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {site.corridors.map((c, idx) => (
              <div
                key={`${c.origin}-${c.destination}-${idx}`}
                className="rounded-xl border border-slate-200 bg-white p-4 transition hover:border-slate-300"
              >
                <div className="flex items-center justify-between gap-2 font-semibold text-slate-900">
                  <span>{c.origin}</span>
                  <ArrowRight className="h-4 w-4 shrink-0 text-blue-600" />
                  <span className="text-right">{c.destination}</span>
                </div>
                {c.transit_note && (
                  <p className="mt-2 text-xs text-slate-500">{c.transit_note}</p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* About & Contact + Quote Request Form */}
      {(site.show_about || site.show_contact_form) && (
        <section id="contact" className="border-t border-slate-200 bg-slate-950 text-white">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12">
            <div id="about" className="space-y-6 lg:col-span-5">
              {site.show_about && (
                <div className="space-y-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-amber-400">
                    About {site.company_name}
                  </p>
                  <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                    {site.about_title}
                  </h2>
                  <p className="text-sm leading-relaxed text-slate-300">
                    {site.about_description}
                  </p>
                </div>
              )}

              <div className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-5 text-sm">
                <a
                  href={telHref}
                  className="flex items-center gap-3 text-slate-200 hover:text-white"
                >
                  <Phone className="h-4 w-4 shrink-0 text-blue-400" />
                  <span>{site.phone}</span>
                </a>
                {site.whatsapp && (
                  <a
                    href={waHref}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-3 text-slate-200 hover:text-white"
                  >
                    <MessageSquare className="h-4 w-4 shrink-0 text-emerald-400" />
                    <span>WhatsApp Dispatch: {site.whatsapp}</span>
                  </a>
                )}
                <a
                  href={`mailto:${site.email}`}
                  className="flex items-center gap-3 text-slate-200 hover:text-white"
                >
                  <Mail className="h-4 w-4 shrink-0 text-amber-400" />
                  <span>{site.email}</span>
                </a>
                <div className="flex items-start gap-3 text-slate-300">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                  <div>
                    <p className="font-medium text-white">{site.head_office}</p>
                    {site.branch_office && (
                      <p className="mt-1 text-xs text-slate-400">{site.branch_office}</p>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {site.show_contact_form && (
              <div id="quote-form" className="lg:col-span-7">
                <div className="rounded-2xl border border-slate-800 bg-white p-6 text-slate-900 shadow-2xl sm:p-8">
                  <h3 className="text-xl font-bold text-slate-950">
                    Request a Freight Rate or Vehicle Placement
                  </h3>
                  <p className="mt-1 text-xs text-slate-500">
                    Share your route details and our dispatch team will respond promptly.
                  </p>

                  {submittedId && (
                    <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-900">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                      <div>
                        <p className="font-semibold">
                          Inquiry received by {site.company_name}.
                        </p>
                        <p className="text-xs text-emerald-800">
                          Reference ID: <span className="font-mono">{submittedId}</span> —
                          Our dispatch desk will call you shortly.
                        </p>
                      </div>
                    </div>
                  )}

                  {quoteError && (
                    <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                      {quoteError}
                    </div>
                  )}

                  <form onSubmit={handleQuoteSubmit} className="mt-5 grid gap-4 sm:grid-cols-2">
                    {/* Off-screen honeypot trap for automated spam bots */}
                    <div
                      aria-hidden="true"
                      className="pointer-events-none fixed -left-[9999px] top-0 h-0 w-0 overflow-hidden opacity-0"
                    >
                      <label htmlFor="company_website">Company Website</label>
                      <input
                        id="company_website"
                        name="company_website"
                        type="text"
                        tabIndex={-1}
                        autoComplete="off"
                        value={quoteForm.company_website}
                        onChange={(e) =>
                          setQuoteForm({
                            ...quoteForm,
                            company_website: e.target.value,
                          })
                        }
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Your Name *</Label>
                      <Input
                        value={quoteForm.name}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, name: e.target.value })
                        }
                        placeholder="e.g. Rajesh Sharma"
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Company / Firm Name</Label>
                      <Input
                        value={quoteForm.company}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, company: e.target.value })
                        }
                        placeholder="Optional"
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Mobile / WhatsApp Number *</Label>
                      <Input
                        value={quoteForm.phone}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, phone: e.target.value })
                        }
                        placeholder="+91 98..."
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Email</Label>
                      <Input
                        type="email"
                        value={quoteForm.email}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, email: e.target.value })
                        }
                        placeholder="name@company.com"
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Loading City / Hub *</Label>
                      <Input
                        value={quoteForm.from_location}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, from_location: e.target.value })
                        }
                        placeholder="e.g. JNPT / Bhiwandi"
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Unloading City / Destination *</Label>
                      <Input
                        value={quoteForm.to_location}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, to_location: e.target.value })
                        }
                        placeholder="e.g. Gurgaon / Ludhiana"
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Vehicle / Container Type</Label>
                      <Input
                        value={quoteForm.vehicle_type}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, vehicle_type: e.target.value })
                        }
                        placeholder="e.g. 32ft MXL / Open Trailer"
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Approx Weight / Cargo</Label>
                      <Input
                        value={quoteForm.weight_or_load}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, weight_or_load: e.target.value })
                        }
                        placeholder="e.g. 16 MT FMCG Boxes"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <Label className="text-xs">Schedule or Additional Notes</Label>
                      <Input
                        value={quoteForm.message}
                        onChange={(e) =>
                          setQuoteForm({ ...quoteForm, message: e.target.value })
                        }
                        placeholder="Expected loading date or special instructions"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <Button
                        type="submit"
                        disabled={submitting}
                        className="w-full bg-blue-600 py-5 text-sm font-semibold hover:bg-blue-700"
                      >
                        {submitting ? "Sending Request..." : site.primary_cta_label}
                      </Button>
                    </div>
                  </form>
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Clean Public Footer — ZERO Login / Admin links */}
      <footer className="border-t border-slate-900 bg-slate-950 py-8 text-xs text-slate-400">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6">
          <div>
            <p className="font-semibold text-slate-200">{site.footer_note}</p>
            {site.gst_note && <p className="mt-0.5 text-slate-500">{site.gst_note}</p>}
          </div>
          <div className="flex flex-wrap items-center gap-5">
            {site.show_services && (
              <a href="#services" className="hover:text-white">
                Services
              </a>
            )}
            {site.show_fleet && (
              <a href="#fleet" className="hover:text-white">
                Fleet
              </a>
            )}
            {site.show_corridors && (
              <a href="#corridors" className="hover:text-white">
                Corridors
              </a>
            )}
            <a href="#contact" className="hover:text-white">
              Contact
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
