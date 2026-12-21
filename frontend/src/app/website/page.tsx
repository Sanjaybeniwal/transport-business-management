"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Globe,
  Save,
  ExternalLink,
  Plus,
  Trash2,
  CheckCircle2,
  Inbox,
  LayoutTemplate,
  Layers,
  Search,
} from "lucide-react";
import { useAuth } from "@/context/auth-context";
import { AppShell } from "@/components/app-shell";
import { FilteredExportButtons } from "@/components/export-buttons";
import {
  deleteAdminInquiryApi,
  downloadManagerExportApi,
  getAdminWebsiteSettingsApi,
  InquiryStatus,
  listAdminInquiriesApi,
  updateAdminInquiryApi,
  updateAdminWebsiteSettingsApi,
  WebsiteInquiry,
  WebsiteSettings,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

const STATUS_LABELS: Record<InquiryStatus, string> = {
  NEW: "New",
  CONTACTED: "Contacted",
  QUOTED: "Quoted",
  CLOSED: "Closed",
};

const STATUS_COLORS: Record<InquiryStatus, string> = {
  NEW: "bg-blue-100 text-blue-800 border-blue-200",
  CONTACTED: "bg-amber-100 text-amber-800 border-amber-200",
  QUOTED: "bg-purple-100 text-purple-800 border-purple-200",
  CLOSED: "bg-emerald-100 text-emerald-800 border-emerald-200",
};

export default function AdminWebsiteManagerPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const isAdmin = Boolean(user && user.role === "admin");

  const [settings, setSettings] = useState<WebsiteSettings | null>(null);
  const [inquiries, setInquiries] = useState<WebsiteInquiry[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [inqSearch, setInqSearch] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user || !isAdmin) return;
    let active = true;
    Promise.all([
      getAdminWebsiteSettingsApi(),
      listAdminInquiriesApi(
        statusFilter === "ALL" ? undefined : (statusFilter as InquiryStatus),
        inqSearch
      ),
    ])
      .then(([cfg, inq]) => {
        if (!active) return;
        setError(null);
        setSettings(cfg);
        setInquiries(inq);
        const map: Record<string, string> = {};
        inq.forEach((item) => {
          map[item.id] = item.admin_notes || "";
        });
        setNotesDraft(map);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load website settings"
        );
      });
    return () => {
      active = false;
    };
  }, [user, isAdmin, statusFilter, inqSearch]);

  async function handleSaveSettings(e?: React.FormEvent) {
    if (e) e.preventDefault();
    if (!settings) return;
    setSaving(true);
    setError(null);
    setSaveMessage(null);
    try {
      const { updated_at: _unused, ...payload } = settings;
      void _unused;
      const saved = await updateAdminWebsiteSettingsApi(payload);
      setSettings(saved);
      setSaveMessage(
        "Website details saved! Your public site at beniwallogistics.com (/) now reflects these updates."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save website details");
    } finally {
      setSaving(false);
    }
  }

  async function handleInquiryStatusChange(id: string, nextStatus: InquiryStatus) {
    try {
      const updated = await updateAdminInquiryApi(id, {
        status: nextStatus,
        admin_notes: notesDraft[id] ?? null,
      });
      setInquiries((prev) => prev.map((it) => (it.id === id ? updated : it)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update inquiry");
    }
  }

  async function handleSaveInquiryNote(id: string) {
    try {
      const updated = await updateAdminInquiryApi(id, {
        admin_notes: notesDraft[id] ?? "",
      });
      setInquiries((prev) => prev.map((it) => (it.id === id ? updated : it)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save inquiry note");
    }
  }

  async function handleDeleteInquiry(id: string) {
    try {
      await deleteAdminInquiryApi(id);
      setInquiries((prev) => prev.filter((it) => it.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete inquiry");
    }
  }

  if (loading || !user) return null;

  if (!isAdmin) {
    return (
      <AppShell>
        <Card>
          <CardHeader>
            <CardTitle>Admin Access Required</CardTitle>
            <CardDescription>
              Only Admin users can edit the public website content and manage visitor
              quote inquiries.
            </CardDescription>
          </CardHeader>
        </Card>
      </AppShell>
    );
  }

  const newInquiryCount = inquiries.filter((i) => i.status === "NEW").length;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
              <Globe className="h-6 w-6 text-blue-600" />
              Public Website CMS &amp; Quote Inquiries
            </h1>
            <p className="text-sm text-slate-500">
              Manage all content, services, fleet cards, contact details, and quote
              requests shown on <span className="font-semibold">beniwallogistics.com</span>{" "}
              (<span className="font-mono text-xs">/</span>). No login button is shown on
              the public site.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href="/"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <ExternalLink className="h-3.5 w-3.5 text-blue-600" />
              Preview Public Site (/)
            </a>
            <Button
              onClick={() => handleSaveSettings()}
              disabled={saving || !settings}
              className="bg-blue-600 hover:bg-blue-700"
            >
              <Save className="mr-1.5 h-4 w-4" />
              {saving ? "Saving..." : "Save Website Details"}
            </Button>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {saveMessage && (
          <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
            <span>{saveMessage}</span>
          </div>
        )}

        {settings && (
          <Tabs defaultValue="general" className="space-y-4">
            <TabsList className="bg-white">
              <TabsTrigger value="general" className="gap-1.5">
                <LayoutTemplate className="h-3.5 w-3.5" />
                Brand, Hero &amp; Contact
              </TabsTrigger>
              <TabsTrigger value="sections" className="gap-1.5">
                <Layers className="h-3.5 w-3.5" />
                Stats, Services, Fleet &amp; Corridors
              </TabsTrigger>
              <TabsTrigger value="inquiries" className="gap-1.5">
                <Inbox className="h-3.5 w-3.5" />
                Quote Inquiries ({inquiries.length})
                {newInquiryCount > 0 && (
                  <Badge className="ml-1 bg-blue-600 text-white">{newInquiryCount}</Badge>
                )}
              </TabsTrigger>
            </TabsList>

            {/* Tab 1: General Brand, Hero, Contact & Section Toggles */}
            <TabsContent value="general">
              <form onSubmit={handleSaveSettings} className="grid gap-6 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Company Identity &amp; Hero</CardTitle>
                    <CardDescription>
                      Shown at the top of the public homepage.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="grid gap-3 sm:grid-cols-3">
                      <div className="sm:col-span-2">
                        <Label className="text-xs">Company Name *</Label>
                        <Input
                          value={settings.company_name}
                          onChange={(e) =>
                            setSettings({ ...settings, company_name: e.target.value })
                          }
                          required
                        />
                      </div>
                      <div>
                        <Label className="text-xs">Short Code *</Label>
                        <Input
                          value={settings.short_name}
                          onChange={(e) =>
                            setSettings({ ...settings, short_name: e.target.value })
                          }
                          required
                        />
                      </div>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <Label className="text-xs">Public Domain *</Label>
                        <Input
                          value={settings.domain}
                          onChange={(e) =>
                            setSettings({ ...settings, domain: e.target.value })
                          }
                          required
                        />
                      </div>
                      <div>
                        <Label className="text-xs">Hero Top Badge</Label>
                        <Input
                          value={settings.hero_badge}
                          onChange={(e) =>
                            setSettings({ ...settings, hero_badge: e.target.value })
                          }
                        />
                      </div>
                    </div>
                    <div>
                      <Label className="text-xs">Tagline *</Label>
                      <Input
                        value={settings.tagline}
                        onChange={(e) =>
                          setSettings({ ...settings, tagline: e.target.value })
                        }
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Hero Headline *</Label>
                      <Input
                        value={settings.hero_title}
                        onChange={(e) =>
                          setSettings({ ...settings, hero_title: e.target.value })
                        }
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-xs">Hero Subtitle *</Label>
                      <textarea
                        rows={3}
                        className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                        value={settings.hero_subtitle}
                        onChange={(e) =>
                          setSettings({ ...settings, hero_subtitle: e.target.value })
                        }
                        required
                      />
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <Label className="text-xs">Primary Button Label</Label>
                        <Input
                          value={settings.primary_cta_label}
                          onChange={(e) =>
                            setSettings({
                              ...settings,
                              primary_cta_label: e.target.value,
                            })
                          }
                        />
                      </div>
                      <div>
                        <Label className="text-xs">Secondary Call Button</Label>
                        <Input
                          value={settings.secondary_cta_label}
                          onChange={(e) =>
                            setSettings({
                              ...settings,
                              secondary_cta_label: e.target.value,
                            })
                          }
                        />
                      </div>
                    </div>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">
                      Contact Details, About &amp; Section Visibility
                    </CardTitle>
                    <CardDescription>
                      Phone, WhatsApp, offices, About section, and toggle controls.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="grid gap-3 sm:grid-cols-3">
                      <div>
                        <Label className="text-xs">Dispatch Phone *</Label>
                        <Input
                          value={settings.phone}
                          onChange={(e) =>
                            setSettings({ ...settings, phone: e.target.value })
                          }
                          required
                        />
                      </div>
                      <div>
                        <Label className="text-xs">WhatsApp Number</Label>
                        <Input
                          value={settings.whatsapp}
                          onChange={(e) =>
                            setSettings({ ...settings, whatsapp: e.target.value })
                          }
                        />
                      </div>
                      <div>
                        <Label className="text-xs">Public Email *</Label>
                        <Input
                          type="email"
                          value={settings.email}
                          onChange={(e) =>
                            setSettings({ ...settings, email: e.target.value })
                          }
                          required
                        />
                      </div>
                    </div>
                    <div>
                      <Label className="text-xs">Head Office / Port Hub *</Label>
                      <Input
                        value={settings.head_office}
                        onChange={(e) =>
                          setSettings({ ...settings, head_office: e.target.value })
                        }
                        required
                      />
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <Label className="text-xs">Branch / North Desk</Label>
                        <Input
                          value={settings.branch_office}
                          onChange={(e) =>
                            setSettings({ ...settings, branch_office: e.target.value })
                          }
                        />
                      </div>
                      <div>
                        <Label className="text-xs">Working Hours</Label>
                        <Input
                          value={settings.working_hours}
                          onChange={(e) =>
                            setSettings({ ...settings, working_hours: e.target.value })
                          }
                        />
                      </div>
                    </div>
                    <div>
                      <Label className="text-xs">About Section Title *</Label>
                      <Input
                        value={settings.about_title}
                        onChange={(e) =>
                          setSettings({ ...settings, about_title: e.target.value })
                        }
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-xs">About Description *</Label>
                      <textarea
                        rows={3}
                        className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                        value={settings.about_description}
                        onChange={(e) =>
                          setSettings({
                            ...settings,
                            about_description: e.target.value,
                          })
                        }
                        required
                      />
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <Label className="text-xs">GST / Compliance Badge</Label>
                        <Input
                          value={settings.gst_note}
                          onChange={(e) =>
                            setSettings({ ...settings, gst_note: e.target.value })
                          }
                        />
                      </div>
                      <div>
                        <Label className="text-xs">Footer Copyright Text</Label>
                        <Input
                          value={settings.footer_note}
                          onChange={(e) =>
                            setSettings({ ...settings, footer_note: e.target.value })
                          }
                        />
                      </div>
                    </div>

                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                      <p className="mb-2 text-xs font-semibold text-slate-700">
                        Visible Sections on Public Website
                      </p>
                      <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
                        {(
                          [
                            ["show_stats", "Stats Strip"],
                            ["show_services", "Services"],
                            ["show_fleet", "Fleet Showcase"],
                            ["show_corridors", "Corridors"],
                            ["show_about", "About Us"],
                            ["show_contact_form", "Quote Form"],
                          ] as const
                        ).map(([key, label]) => (
                          <label key={key} className="flex items-center gap-2 font-medium">
                            <input
                              type="checkbox"
                              checked={Boolean(settings[key])}
                              onChange={(e) =>
                                setSettings({ ...settings, [key]: e.target.checked })
                              }
                            />
                            {label}
                          </label>
                        ))}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </form>
            </TabsContent>

            {/* Tab 2: Stats, Services, Fleet & Corridors */}
            <TabsContent value="sections" className="space-y-6">
              {/* Stats */}
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <div>
                    <CardTitle className="text-base">Highlight Metrics (Stats Bar)</CardTitle>
                    <CardDescription>Displayed directly below the hero banner.</CardDescription>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      setSettings({
                        ...settings,
                        stats: [...settings.stats, { label: "New Stat", value: "100%" }],
                      })
                    }
                  >
                    <Plus className="mr-1 h-3.5 w-3.5" /> Add Stat
                  </Button>
                </CardHeader>
                <CardContent className="grid gap-3 sm:grid-cols-2">
                  {settings.stats.map((st, idx) => (
                    <div key={idx} className="flex items-center gap-2 rounded-lg border p-2.5">
                      <Input
                        value={st.value}
                        placeholder="Value (e.g. 98.5%)"
                        onChange={(e) => {
                          const next = [...settings.stats];
                          next[idx] = { ...next[idx], value: e.target.value };
                          setSettings({ ...settings, stats: next });
                        }}
                      />
                      <Input
                        value={st.label}
                        placeholder="Label"
                        onChange={(e) => {
                          const next = [...settings.stats];
                          next[idx] = { ...next[idx], label: e.target.value };
                          setSettings({ ...settings, stats: next });
                        }}
                      />
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        onClick={() =>
                          setSettings({
                            ...settings,
                            stats: settings.stats.filter((_, i) => i !== idx),
                          })
                        }
                      >
                        <Trash2 className="h-4 w-4 text-red-500" />
                      </Button>
                    </div>
                  ))}
                </CardContent>
              </Card>

              {/* Services */}
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <div>
                    <CardTitle className="text-base">Service Cards</CardTitle>
                    <CardDescription>Core freight &amp; logistics capabilities.</CardDescription>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      setSettings({
                        ...settings,
                        services: [
                          ...settings.services,
                          {
                            title: "New Freight Service",
                            description: "Describe lane coverage and service guarantees.",
                            icon: "truck",
                          },
                        ],
                      })
                    }
                  >
                    <Plus className="mr-1 h-3.5 w-3.5" /> Add Service
                  </Button>
                </CardHeader>
                <CardContent className="grid gap-3 md:grid-cols-2">
                  {settings.services.map((srv, idx) => (
                    <div key={idx} className="space-y-2 rounded-lg border p-3">
                      <div className="flex items-center gap-2">
                        <Input
                          value={srv.title}
                          placeholder="Service title"
                          onChange={(e) => {
                            const next = [...settings.services];
                            next[idx] = { ...next[idx], title: e.target.value };
                            setSettings({ ...settings, services: next });
                          }}
                        />
                        <Select
                          value={srv.icon}
                          onValueChange={(v) => {
                            if (!v) return;
                            const next = [...settings.services];
                            next[idx] = { ...next[idx], icon: v };
                            setSettings({ ...settings, services: next });
                          }}
                        >
                          <SelectTrigger className="w-28">
                            <SelectValue>{srv.icon}</SelectValue>
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="truck">truck</SelectItem>
                            <SelectItem value="anchor">anchor</SelectItem>
                            <SelectItem value="shield">shield</SelectItem>
                            <SelectItem value="clock">clock</SelectItem>
                          </SelectContent>
                        </Select>
                        <Button
                          type="button"
                          size="icon"
                          variant="ghost"
                          onClick={() =>
                            setSettings({
                              ...settings,
                              services: settings.services.filter((_, i) => i !== idx),
                            })
                          }
                        >
                          <Trash2 className="h-4 w-4 text-red-500" />
                        </Button>
                      </div>
                      <Input
                        value={srv.description}
                        placeholder="Service description"
                        onChange={(e) => {
                          const next = [...settings.services];
                          next[idx] = { ...next[idx], description: e.target.value };
                          setSettings({ ...settings, services: next });
                        }}
                      />
                    </div>
                  ))}
                </CardContent>
              </Card>

              {/* Fleet Showcase */}
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <div>
                    <CardTitle className="text-base">Fleet Showcase Cards</CardTitle>
                    <CardDescription>Commercial vehicle classes featured on `/`.</CardDescription>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      setSettings({
                        ...settings,
                        fleet: [
                          ...settings.fleet,
                          {
                            title: "32ft MXL Container",
                            capacity: "18 MT",
                            route_focus: "Mumbai • NCR",
                            highlights: "GPS tracked closed container.",
                          },
                        ],
                      })
                    }
                  >
                    <Plus className="mr-1 h-3.5 w-3.5" /> Add Fleet Type
                  </Button>
                </CardHeader>
                <CardContent className="space-y-3">
                  {settings.fleet.map((fl, idx) => (
                    <div key={idx} className="grid gap-2 rounded-lg border p-3 sm:grid-cols-12">
                      <Input
                        className="sm:col-span-3"
                        value={fl.title}
                        placeholder="Title"
                        onChange={(e) => {
                          const next = [...settings.fleet];
                          next[idx] = { ...next[idx], title: e.target.value };
                          setSettings({ ...settings, fleet: next });
                        }}
                      />
                      <Input
                        className="sm:col-span-2"
                        value={fl.capacity}
                        placeholder="Capacity"
                        onChange={(e) => {
                          const next = [...settings.fleet];
                          next[idx] = { ...next[idx], capacity: e.target.value };
                          setSettings({ ...settings, fleet: next });
                        }}
                      />
                      <Input
                        className="sm:col-span-3"
                        value={fl.route_focus}
                        placeholder="Key Routes"
                        onChange={(e) => {
                          const next = [...settings.fleet];
                          next[idx] = { ...next[idx], route_focus: e.target.value };
                          setSettings({ ...settings, fleet: next });
                        }}
                      />
                      <Input
                        className="sm:col-span-3"
                        value={fl.highlights}
                        placeholder="Highlights"
                        onChange={(e) => {
                          const next = [...settings.fleet];
                          next[idx] = { ...next[idx], highlights: e.target.value };
                          setSettings({ ...settings, fleet: next });
                        }}
                      />
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        className="sm:col-span-1"
                        onClick={() =>
                          setSettings({
                            ...settings,
                            fleet: settings.fleet.filter((_, i) => i !== idx),
                          })
                        }
                      >
                        <Trash2 className="h-4 w-4 text-red-500" />
                      </Button>
                    </div>
                  ))}
                </CardContent>
              </Card>

              {/* Corridors */}
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <div>
                    <CardTitle className="text-base">Primary Freight Corridors</CardTitle>
                    <CardDescription>Routes displayed on the public network map.</CardDescription>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      setSettings({
                        ...settings,
                        corridors: [
                          ...settings.corridors,
                          {
                            origin: "Origin City",
                            destination: "Destination City",
                            transit_note: "Daily scheduled dispatch",
                          },
                        ],
                      })
                    }
                  >
                    <Plus className="mr-1 h-3.5 w-3.5" /> Add Corridor
                  </Button>
                </CardHeader>
                <CardContent className="grid gap-3 md:grid-cols-2">
                  {settings.corridors.map((c, idx) => (
                    <div key={idx} className="grid gap-2 rounded-lg border p-2.5 sm:grid-cols-12">
                      <Input
                        className="sm:col-span-4"
                        value={c.origin}
                        placeholder="Origin"
                        onChange={(e) => {
                          const next = [...settings.corridors];
                          next[idx] = { ...next[idx], origin: e.target.value };
                          setSettings({ ...settings, corridors: next });
                        }}
                      />
                      <Input
                        className="sm:col-span-4"
                        value={c.destination}
                        placeholder="Destination"
                        onChange={(e) => {
                          const next = [...settings.corridors];
                          next[idx] = { ...next[idx], destination: e.target.value };
                          setSettings({ ...settings, corridors: next });
                        }}
                      />
                      <Input
                        className="sm:col-span-3"
                        value={c.transit_note}
                        placeholder="Note"
                        onChange={(e) => {
                          const next = [...settings.corridors];
                          next[idx] = { ...next[idx], transit_note: e.target.value };
                          setSettings({ ...settings, corridors: next });
                        }}
                      />
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        className="sm:col-span-1"
                        onClick={() =>
                          setSettings({
                            ...settings,
                            corridors: settings.corridors.filter((_, i) => i !== idx),
                          })
                        }
                      >
                        <Trash2 className="h-4 w-4 text-red-500" />
                      </Button>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </TabsContent>

            {/* Tab 3: Quote Inquiries Inbox */}
            <TabsContent value="inquiries">
              <Card>
                <CardHeader className="flex flex-wrap flex-row items-center justify-between gap-3">
                  <div>
                    <CardTitle className="text-base">Visitor Freight Quote Requests</CardTitle>
                    <CardDescription>
                      Submitted from the public form on beniwallogistics.com (newest first).
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="relative w-52">
                      <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                      <Input
                        placeholder="Search name, phone, route..."
                        className="pl-8"
                        value={inqSearch}
                        onChange={(e) => setInqSearch(e.target.value)}
                      />
                    </div>
                    <Select
                      value={statusFilter}
                      onValueChange={(v) => v && setStatusFilter(v)}
                    >
                      <SelectTrigger className="w-40">
                        <SelectValue>
                          {statusFilter === "ALL"
                            ? "All Inquiries"
                            : STATUS_LABELS[statusFilter as InquiryStatus]}
                        </SelectValue>
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="ALL">All Inquiries</SelectItem>
                        <SelectItem value="NEW">New</SelectItem>
                        <SelectItem value="CONTACTED">Contacted</SelectItem>
                        <SelectItem value="QUOTED">Quoted</SelectItem>
                        <SelectItem value="CLOSED">Closed</SelectItem>
                      </SelectContent>
                    </Select>
                    <FilteredExportButtons
                      onExcel={() =>
                        downloadManagerExportApi("inquiries", "excel", {
                          status_filter: statusFilter,
                          search: inqSearch,
                        })
                      }
                      onPdf={() =>
                        downloadManagerExportApi("inquiries", "pdf", {
                          status_filter: statusFilter,
                          search: inqSearch,
                        })
                      }
                    />
                  </div>
                </CardHeader>
                <CardContent>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Contact</TableHead>
                        <TableHead>Route &amp; Load</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Admin Notes</TableHead>
                        <TableHead className="text-right">Action</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {inquiries.map((inq) => (
                        <TableRow key={inq.id}>
                          <TableCell className="align-top">
                            <div className="font-semibold text-slate-900">{inq.name}</div>
                            {inq.company && (
                              <div className="text-xs text-slate-500">{inq.company}</div>
                            )}
                            <div className="mt-1 text-xs font-medium text-blue-700">
                              {inq.phone}
                            </div>
                            {inq.email && (
                              <div className="text-xs text-slate-500">{inq.email}</div>
                            )}
                            {inq.created_at && (
                              <div className="mt-1 text-[11px] text-slate-400">
                                {new Date(inq.created_at).toLocaleString()}
                              </div>
                            )}
                          </TableCell>
                          <TableCell className="align-top">
                            <div className="font-medium text-slate-900">
                              {inq.from_location} → {inq.to_location}
                            </div>
                            {(inq.vehicle_type || inq.weight_or_load) && (
                              <div className="text-xs text-slate-600">
                                {[inq.vehicle_type, inq.weight_or_load]
                                  .filter(Boolean)
                                  .join(" • ")}
                              </div>
                            )}
                            {inq.message && (
                              <p className="mt-1 max-w-xs text-xs text-slate-500">
                                {inq.message}
                              </p>
                            )}
                          </TableCell>
                          <TableCell className="align-top">
                            <Select
                              value={inq.status}
                              onValueChange={(v) =>
                                v && handleInquiryStatusChange(inq.id, v as InquiryStatus)
                              }
                            >
                              <SelectTrigger className="w-32">
                                <SelectValue>
                                  <Badge className={STATUS_COLORS[inq.status]}>
                                    {STATUS_LABELS[inq.status]}
                                  </Badge>
                                </SelectValue>
                              </SelectTrigger>
                              <SelectContent>
                                <SelectItem value="NEW">New</SelectItem>
                                <SelectItem value="CONTACTED">Contacted</SelectItem>
                                <SelectItem value="QUOTED">Quoted</SelectItem>
                                <SelectItem value="CLOSED">Closed</SelectItem>
                              </SelectContent>
                            </Select>
                          </TableCell>
                          <TableCell className="align-top">
                            <div className="flex items-center gap-1.5">
                              <Input
                                className="h-8 min-w-44 text-xs"
                                placeholder="Dispatch quote / call note..."
                                value={notesDraft[inq.id] ?? ""}
                                onChange={(e) =>
                                  setNotesDraft({ ...notesDraft, [inq.id]: e.target.value })
                                }
                              />
                              <Button
                                type="button"
                                size="sm"
                                variant="outline"
                                className="h-8 text-xs"
                                onClick={() => handleSaveInquiryNote(inq.id)}
                              >
                                Save
                              </Button>
                            </div>
                          </TableCell>
                          <TableCell className="align-top text-right">
                            <Button
                              type="button"
                              size="icon"
                              variant="ghost"
                              onClick={() => handleDeleteInquiry(inq.id)}
                            >
                              <Trash2 className="h-4 w-4 text-red-500" />
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))}
                      {inquiries.length === 0 && (
                        <TableRow>
                          <TableCell
                            colSpan={5}
                            className="py-8 text-center text-sm text-slate-500"
                          >
                            No quote inquiries received yet.
                          </TableCell>
                        </TableRow>
                      )}
                    </TableBody>
                  </Table>
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        )}
      </div>
    </AppShell>
  );
}
