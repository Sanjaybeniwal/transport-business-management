export type UserRole = "admin" | "operations" | "accounts" | "viewer";
export type OwnershipType = "OWNED_COMMERCIAL" | "OWNED_SUPPORT" | "MARKET";
export type PartyType = "TRANSPORTER" | "OPERATOR" | "BOTH";
export type PodStatus = "Pending" | "Submitted";
export type AdvanceMode = "BANK" | "CASH" | "UPI" | "DIESEL_PUMP" | "OTHER";
export type SettlementSide = "PARTY_RECEIVABLE" | "OPERATOR_PAYABLE";
export type ExpenseCategory =
  | "EMI"
  | "INSURANCE"
  | "GPS"
  | "SERVICE"
  | "REPAIR"
  | "PERMIT_TAX"
  | "OTHER";

export interface User {
  id: string;
  username: string;
  full_name: string;
  email?: string | null;
  role: UserRole;
  is_active: boolean;
  created_at?: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  database: string;
}

export interface ComplianceInfo {
  insurance_expiry?: string | null;
  fitness_expiry?: string | null;
  pucc_expiry?: string | null;
  national_permit_expiry?: string | null;
  permit_expiry?: string | null;
  tax_expiry?: string | null;
}

export interface ServiceInfo {
  last_service_km?: number | null;
  last_service_date?: string | null;
}

export interface Vehicle {
  id: string;
  vehicle_no: string;
  ownership_type: OwnershipType;
  chassis_no?: string | null;
  engine_no?: string | null;
  default_operator_id?: string | null;
  default_operator_name?: string | null;
  assigned_driver_id?: string | null;
  assigned_driver_name?: string | null;
  assigned_driver_phone?: string | null;
  assigned_driver_license_no?: string | null;
  monthly_emi?: number | null;
  km_rate?: number | null;
  compliance: ComplianceInfo;
  service: ServiceInfo;
  notes?: string | null;
  is_active: boolean;
}

export interface ComplianceAlertItem {
  vehicle_id: string;
  vehicle_no: string;
  ownership_type: OwnershipType;
  document_type: string;
  document_label: string;
  expiry_date: string;
  days_remaining: number;
  severity: "EXPIRED" | "EXPIRING_SOON";
}

export interface Driver {
  id: string;
  name: string;
  phone?: string | null;
  license_no?: string | null;
  license_expiry?: string | null;
  emergency_contact?: string | null;
  monthly_salary?: number | null;
  notes?: string | null;
  is_active: boolean;
}

export interface Party {
  id: string;
  name: string;
  party_type: PartyType;
  city?: string | null;
  phone?: string | null;
  default_mamul?: number | null;
  notes?: string | null;
  is_active: boolean;
}

export interface RouteItem {
  id: string;
  origin: string;
  destination: string;
  origin_aliases: string[];
  destination_aliases: string[];
  reference_party_fair?: number | null;
  reference_operator_fair?: number | null;
  default_hammali?: number | null;
  is_active: boolean;
}

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

const ACCESS_KEY = "tbms_access_token";
const REFRESH_KEY = "tbms_refresh_token";

export function getStoredTokens() {
  if (typeof window === "undefined") return { access: null, refresh: null };
  return {
    access: localStorage.getItem(ACCESS_KEY),
    refresh: localStorage.getItem(REFRESH_KEY),
  };
}

export function setStoredTokens(access: string, refresh: string) {
  if (typeof window === "undefined") return;
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearStoredTokens() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

async function tryRefreshToken(): Promise<string | null> {
  const { refresh } = getStoredTokens();
  if (!refresh) return null;
  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) {
    clearStoredTokens();
    return null;
  }
  const data: TokenResponse = await res.json();
  setStoredTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  retryOnAuth = true
): Promise<T> {
  const { access } = getStoredTokens();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (access) {
    headers.set("Authorization", `Bearer ${access}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401 && retryOnAuth) {
    const newAccess = await tryRefreshToken();
    if (newAccess) {
      headers.set("Authorization", `Bearer ${newAccess}`);
      const retryRes = await fetch(`${API_BASE}${path}`, { ...options, headers });
      if (!retryRes.ok) {
        const err = await retryRes.json().catch(() => ({}));
        throw new Error(err.detail || `Request failed (${retryRes.status})`);
      }
      return retryRes.status === 204 ? (undefined as T) : retryRes.json();
    }
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export async function loginApi(
  username: string,
  password: string
): Promise<TokenResponse> {
  const data = await apiFetch<TokenResponse>(
    "/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ username, password }),
    },
    false
  );
  setStoredTokens(data.access_token, data.refresh_token);
  return data;
}

export async function fetchMeApi(): Promise<User> {
  return apiFetch<User>("/auth/me");
}

export async function fetchHealthApi(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health", {}, false);
}

// Vehicles & Compliance
export async function listVehiclesApi(params?: {
  ownership_type?: string;
  search?: string;
}): Promise<Vehicle[]> {
  const qs = new URLSearchParams();
  if (params?.ownership_type && params.ownership_type !== "ALL") {
    qs.set("ownership_type", params.ownership_type);
  }
  if (params?.search) qs.set("search", params.search);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<Vehicle[]>(`/vehicles${query}`);
}

export async function createVehicleApi(
  payload: Omit<
    Vehicle,
    | "id"
    | "is_active"
    | "default_operator_name"
    | "assigned_driver_name"
    | "assigned_driver_phone"
    | "assigned_driver_license_no"
  >
): Promise<Vehicle> {
  return apiFetch<Vehicle>("/vehicles", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateVehicleApi(
  id: string,
  payload: Partial<Vehicle>
): Promise<Vehicle> {
  return apiFetch<Vehicle>(`/vehicles/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function listComplianceAlertsApi(
  days = 30
): Promise<ComplianceAlertItem[]> {
  return apiFetch<ComplianceAlertItem[]>(
    `/vehicles/compliance-alerts?days=${days}`
  );
}

// Drivers
export async function listDriversApi(search?: string): Promise<Driver[]> {
  const query = search ? `?search=${encodeURIComponent(search)}` : "";
  return apiFetch<Driver[]>(`/drivers${query}`);
}

export async function createDriverApi(
  payload: Omit<Driver, "id" | "is_active">
): Promise<Driver> {
  return apiFetch<Driver>("/drivers", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateDriverApi(
  id: string,
  payload: Partial<Driver>
): Promise<Driver> {
  return apiFetch<Driver>(`/drivers/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteDriverApi(id: string): Promise<void> {
  return apiFetch<void>(`/drivers/${id}`, { method: "DELETE" });
}

// Parties (Transporters & Operators)
export async function listPartiesApi(params?: {
  party_type?: string;
  search?: string;
}): Promise<Party[]> {
  const qs = new URLSearchParams();
  if (params?.party_type && params.party_type !== "ALL") {
    qs.set("party_type", params.party_type);
  }
  if (params?.search) qs.set("search", params.search);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<Party[]>(`/parties${query}`);
}

export async function createPartyApi(
  payload: Omit<Party, "id" | "is_active">
): Promise<Party> {
  return apiFetch<Party>("/parties", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updatePartyApi(
  id: string,
  payload: Partial<Party>
): Promise<Party> {
  return apiFetch<Party>(`/parties/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

// Routes
export async function listRoutesApi(search?: string): Promise<RouteItem[]> {
  const query = search ? `?search=${encodeURIComponent(search)}` : "";
  return apiFetch<RouteItem[]>(`/routes${query}`);
}

export async function createRouteApi(
  payload: Omit<RouteItem, "id" | "is_active">
): Promise<RouteItem> {
  return apiFetch<RouteItem>("/routes", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateRouteApi(
  id: string,
  payload: Partial<RouteItem>
): Promise<RouteItem> {
  return apiFetch<RouteItem>(`/routes/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

// Brokerage (#OP & $SP) & Settlements
export interface AdvanceTranche {
  amount: number;
  pay_date?: string | null;
  mode: AdvanceMode;
  pump_tx_id?: string | null;
  reference?: string | null;
  notes?: string | null;
}

export interface LedgerSideOut {
  fair: number;
  mamul: number;
  advance_tranches: AdvanceTranche[];
  advance_total: number;
  adv_pay_date?: string | null;
  balance: number;
  hammali_tds: number;
  net_amount: number;
  pod_status: PodStatus;
  pod_date?: string | null;
  bal_pay: number;
  bal_pay_date?: string | null;
  settlement_batch_id?: string | null;
  gap: number;
  remarks?: string | null;
  difference_note?: string | null;
}

export interface LedgerSideInput {
  fair: number;
  mamul: number;
  advance_tranches: AdvanceTranche[];
  adv_pay_date?: string | null;
  hammali_tds: number;
  pod_status: PodStatus;
  pod_date?: string | null;
  bal_pay: number;
  bal_pay_date?: string | null;
  remarks?: string | null;
  difference_note?: string | null;
}

export interface BrokerageTrip {
  id: string;
  s_no: number;
  financial_year: string;
  trip_date: string;
  vehicle_no: string;
  from_location: string;
  to_location: string;
  transporter_id?: string | null;
  transporter_name: string;
  operator_id?: string | null;
  operator_name: string;
  party_billing: LedgerSideOut;
  operator_payable: LedgerSideOut;
  margin: {
    freight_diff: number;
    mamul_diff: number;
    gross_margin: number;
  };
}

export interface SideAggregateTotals {
  fair: number;
  mamul: number;
  advance: number;
  balance: number;
  hammali_tds: number;
  net_amount: number;
  bal_pay: number;
  gap: number;
  pod_pending_count: number;
  pod_submitted_count: number;
}

export interface BrokerageSummaryTotals {
  trip_count: number;
  party: SideAggregateTotals;
  operator: SideAggregateTotals;
  freight_diff: number;
  mamul_diff: number;
  gross_margin: number;
}

export interface BrokerageListResponse {
  items: BrokerageTrip[];
  summary: BrokerageSummaryTotals;
}

export interface BrokerageTripPayload {
  financial_year: string;
  trip_date: string;
  vehicle_no: string;
  from_location: string;
  to_location: string;
  transporter_id?: string | null;
  transporter_name?: string | null;
  operator_id?: string | null;
  operator_name?: string | null;
  party_billing: LedgerSideInput;
  operator_payable: LedgerSideInput;
}

export interface SettlementBatch {
  id: string;
  side: SettlementSide;
  party_name?: string | null;
  settlement_date: string;
  total_expected: number;
  total_paid_received: number;
  gap: number;
  trip_allocations: {
    trip_id: string;
    s_no: number;
    vehicle_no: string;
    expected_amount: number;
    allocated_amount: number;
    remaining_gap: number;
  }[];
  notes?: string | null;
}

export async function listBrokerageTripsApi(params?: {
  financial_year?: string;
  search?: string;
  party_pod_status?: string;
  operator_pod_status?: string;
  party_pending_only?: boolean;
  operator_pending_only?: boolean;
}): Promise<BrokerageListResponse> {
  const qs = new URLSearchParams();
  if (params?.financial_year) qs.set("financial_year", params.financial_year);
  if (params?.search) qs.set("search", params.search);
  if (params?.party_pod_status && params.party_pod_status !== "ALL") {
    qs.set("party_pod_status", params.party_pod_status);
  }
  if (params?.operator_pod_status && params.operator_pod_status !== "ALL") {
    qs.set("operator_pod_status", params.operator_pod_status);
  }
  if (params?.party_pending_only) qs.set("party_pending_only", "true");
  if (params?.operator_pending_only) qs.set("operator_pending_only", "true");
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<BrokerageListResponse>(`/brokerage-trips${query}`);
}

export async function createBrokerageTripApi(
  payload: BrokerageTripPayload
): Promise<BrokerageTrip> {
  return apiFetch<BrokerageTrip>("/brokerage-trips", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateBrokerageTripApi(
  id: string,
  payload: Partial<BrokerageTripPayload>
): Promise<BrokerageTrip> {
  return apiFetch<BrokerageTrip>(`/brokerage-trips/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function addAdvanceTrancheApi(
  tripId: string,
  payload: {
    side: "PARTY" | "OPERATOR";
    amount: number;
    pay_date?: string | null;
    mode: AdvanceMode;
    reference?: string | null;
    notes?: string | null;
  }
): Promise<BrokerageTrip> {
  return apiFetch<BrokerageTrip>(`/brokerage-trips/${tripId}/advances`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updatePodApi(
  tripId: string,
  payload: {
    side: "PARTY" | "OPERATOR";
    pod_status: PodStatus;
    pod_date?: string | null;
  }
): Promise<BrokerageTrip> {
  return apiFetch<BrokerageTrip>(`/brokerage-trips/${tripId}/pod`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function listSettlementBatchesApi(): Promise<SettlementBatch[]> {
  return apiFetch<SettlementBatch[]>("/settlement-batches");
}

export async function createSettlementBatchApi(payload: {
  side: SettlementSide;
  settlement_date: string;
  total_paid_received: number;
  trip_ids: string[];
  remarks?: string | null;
  notes?: string | null;
}): Promise<SettlementBatch> {
  return apiFetch<SettlementBatch>("/settlement-batches", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Own Fleet & Vehicle P&L
export interface DrAdvanceTranche {
  amount: number;
  pay_date?: string | null;
  notes?: string | null;
}

export interface OwnTrip {
  id: string;
  vehicle_no: string;
  financial_year: string;
  s_no: number;
  trip_date: string;
  from_location: string;
  to_location: string;
  transporter_name: string;
  fair: number;
  comi_ext: number;
  advance: number;
  balance: number;
  adv_pay_date?: string | null;
  dr_advance_tranches: DrAdvanceTranche[];
  dr_advance_total: number;
  uria: number;
  toll_ext: number;
  trip_profit_loss: number;
  round_trip_cycle_id?: string | null;
  cycle_label?: string | null;
}

export interface RoundTripCycle {
  id: string;
  vehicle_no: string;
  financial_year: string;
  cycle_label: string;
  trip_ids: string[];
  trip_s_nos: number[];
  start_km: number;
  end_km: number;
  total_km: number;
  km_rate: number;
  km_amount: number;
  diesel_deduction: number;
  adjustment_amount: number;
  driver_settlement_amount: number;
  settlement_note?: string | null;
  paid_amount?: number | null;
  paid_date?: string | null;
}

export interface VehicleExpense {
  id: string;
  vehicle_no: string;
  financial_year: string;
  expense_date: string;
  category: ExpenseCategory;
  description: string;
  amount: number;
}

export interface PnLSummaryBlock {
  label: string;
  trip_count: number;
  fair_total: number;
  comi_ext_total: number;
  advance_total: number;
  balance_total: number;
  dr_advance_total: number;
  uria_total: number;
  toll_ext_total: number;
  trip_profit_loss_total: number;
  emi_total: number;
  emi_count: number;
  driver_plus_minus_total: number;
  overheads_total: number;
  net_profit_loss: number;
}

export interface VehiclePnLResponse {
  vehicle_no: string;
  monthly_emi?: number | null;
  km_rate: number;
  selected_fy: PnLSummaryBlock;
  till_today: PnLSummaryBlock;
  by_fy: PnLSummaryBlock[];
  expense_breakdown: Record<string, number>;
}

export async function listOwnTripsApi(
  vehicleNo?: string,
  financialYear = "2026-27",
  search?: string
): Promise<OwnTrip[]> {
  const qs = new URLSearchParams();
  if (vehicleNo) qs.set("vehicle_no", vehicleNo);
  if (financialYear) qs.set("financial_year", financialYear);
  if (search && search.trim()) qs.set("search", search.trim());
  return apiFetch<OwnTrip[]>(`/own-fleet/trips?${qs.toString()}`);
}

export async function createOwnTripApi(payload: {
  vehicle_no: string;
  financial_year: string;
  trip_date: string;
  from_location: string;
  to_location: string;
  transporter_name: string;
  fair: number;
  comi_ext: number;
  advance: number;
  adv_pay_date?: string | null;
  dr_advance_tranches: DrAdvanceTranche[];
  uria: number;
  toll_ext: number;
}): Promise<OwnTrip> {
  return apiFetch<OwnTrip>("/own-fleet/trips", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateOwnTripApi(
  id: string,
  payload: Record<string, unknown>
): Promise<OwnTrip> {
  return apiFetch<OwnTrip>(`/own-fleet/trips/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function addDrAdvanceApi(
  tripId: string,
  payload: { amount: number; pay_date?: string | null; notes?: string | null }
): Promise<OwnTrip> {
  return apiFetch<OwnTrip>(`/own-fleet/trips/${tripId}/dr-advances`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listCyclesApi(
  vehicleNo?: string,
  financialYear = "2026-27",
  search?: string
): Promise<RoundTripCycle[]> {
  const qs = new URLSearchParams();
  if (vehicleNo) qs.set("vehicle_no", vehicleNo);
  if (financialYear) qs.set("financial_year", financialYear);
  if (search && search.trim()) qs.set("search", search.trim());
  return apiFetch<RoundTripCycle[]>(`/own-fleet/cycles?${qs.toString()}`);
}

export async function createCycleApi(payload: {
  vehicle_no: string;
  financial_year: string;
  cycle_label: string;
  trip_ids: string[];
  start_km: number;
  end_km: number;
  km_rate?: number | null;
  diesel_deduction: number;
  adjustment_amount: number;
  settlement_note?: string | null;
}): Promise<RoundTripCycle> {
  return apiFetch<RoundTripCycle>("/own-fleet/cycles", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listExpensesApi(
  vehicleNo?: string,
  financialYear = "2026-27",
  search?: string
): Promise<VehicleExpense[]> {
  const qs = new URLSearchParams();
  if (vehicleNo) qs.set("vehicle_no", vehicleNo);
  if (financialYear) qs.set("financial_year", financialYear);
  if (search && search.trim()) qs.set("search", search.trim());
  return apiFetch<VehicleExpense[]>(`/own-fleet/expenses?${qs.toString()}`);
}

export async function createExpenseApi(payload: {
  vehicle_no: string;
  financial_year: string;
  expense_date: string;
  category: ExpenseCategory;
  description: string;
  amount: number;
}): Promise<VehicleExpense> {
  return apiFetch<VehicleExpense>("/own-fleet/expenses", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function deleteExpenseApi(id: string): Promise<void> {
  return apiFetch<void>(`/own-fleet/expenses/${id}`, { method: "DELETE" });
}

export async function getVehiclePnLApi(
  vehicleNo: string,
  financialYear = "2026-27"
): Promise<VehiclePnLResponse> {
  const qs = new URLSearchParams({
    vehicle_no: vehicleNo,
    financial_year: financialYear,
  });
  return apiFetch<VehiclePnLResponse>(`/own-fleet/pnl?${qs.toString()}`);
}

export async function upsertBaselineApi(payload: {
  vehicle_no: string;
  financial_year: string;
  fair_total: number;
  comi_ext_total: number;
  advance_total: number;
  balance_total: number;
  dr_advance_total: number;
  uria_total: number;
  toll_ext_total: number;
  emi_total: number;
  emi_count: number;
  driver_plus_minus_total: number;
  overheads_total: number;
}) {
  return apiFetch("/own-fleet/baselines", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

// Fuel Pumps & Diesel Ledger
export type FuelTxType = "CREDIT_PAYMENT" | "DIESEL_FILL";

export interface FuelPump {
  id: string;
  name: string;
  opening_balance: number;
  qr_image_urls: string[];
  notes?: string | null;
  is_active: boolean;
}

export interface FuelTx {
  id: string;
  pump_id: string;
  tx_date: string;
  tx_type: FuelTxType;
  description: string;
  vehicle_no?: string | null;
  quantity_liters: number;
  credit_amount: number;
  diesel_amount: number;
  running_balance: number;
  linked_brokerage_trip_id?: string | null;
}

export interface FuelLedgerResponse {
  pump: FuelPump;
  items: FuelTx[];
  summary: {
    opening_balance: number;
    total_liters: number;
    total_credit: number;
    total_diesel: number;
    closing_balance: number;
  };
}

export function getApiOrigin() {
  return API_BASE.replace(/\/api\/v1\/?$/, "");
}

export async function listPumpsApi(): Promise<FuelPump[]> {
  return apiFetch<FuelPump[]>("/fuel-pumps");
}

export async function createPumpApi(payload: {
  name: string;
  opening_balance: number;
  notes?: string | null;
}): Promise<FuelPump> {
  return apiFetch<FuelPump>("/fuel-pumps", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updatePumpApi(
  pumpId: string,
  payload: { name?: string; opening_balance?: number }
): Promise<FuelPump> {
  return apiFetch<FuelPump>(`/fuel-pumps/${pumpId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function uploadPumpQrApi(
  pumpId: string,
  file: File
): Promise<FuelPump> {
  const { access } = getStoredTokens();
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`${API_BASE}/fuel-pumps/${pumpId}/qr`, {
    method: "POST",
    headers: access ? { Authorization: `Bearer ${access}` } : {},
    body: fd,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "QR upload failed");
  }
  return res.json();
}

export async function listPumpTxsApi(
  pumpId: string,
  params?: { search?: string; tx_type?: string }
): Promise<FuelLedgerResponse> {
  const qs = new URLSearchParams();
  if (params?.search && params.search.trim()) qs.set("search", params.search.trim());
  if (params?.tx_type && params.tx_type !== "ALL") qs.set("tx_type", params.tx_type);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<FuelLedgerResponse>(`/fuel-pumps/${pumpId}/transactions${suffix}`);
}

export async function createPumpTxApi(
  pumpId: string,
  payload: {
    tx_date: string;
    tx_type: FuelTxType;
    vehicle_no?: string | null;
    description?: string | null;
    quantity_liters: number;
    credit_amount: number;
    diesel_amount: number;
    linked_brokerage_trip_id?: string | null;
  }
): Promise<FuelTx> {
  return apiFetch<FuelTx>(`/fuel-pumps/${pumpId}/transactions`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function deletePumpTxApi(txId: string): Promise<void> {
  return apiFetch<void>(`/fuel-pumps/transactions/${txId}`, {
    method: "DELETE",
  });
}

// Self Vehicle Balance
export interface SelfBalanceRecord {
  id: string;
  s_no: number;
  trip_date: string;
  vehicle_no: string;
  from_location: string;
  to_location: string;
  transporter_name: string;
  fair: number;
  comi_ext: number;
  advance: number;
  balance: number;
  adv_pay_date?: string | null;
  balance_rcd: number;
  receipt_date?: string | null;
  difference: number;
  remarks?: string | null;
  is_settled: boolean;
}

export interface SelfBalanceListResponse {
  items: SelfBalanceRecord[];
  summary: {
    total_count: number;
    open_count: number;
    settled_count: number;
    total_fair: number;
    total_balance: number;
    total_received: number;
    total_difference: number;
    open_difference: number;
  };
}

export async function listSelfBalancesApi(
  statusFilter = "ALL",
  search = ""
): Promise<SelfBalanceListResponse> {
  const qs = new URLSearchParams({ status_filter: statusFilter });
  if (search) qs.set("search", search);
  return apiFetch<SelfBalanceListResponse>(`/self-balances?${qs.toString()}`);
}

export async function createSelfBalanceApi(payload: {
  trip_date: string;
  vehicle_no: string;
  from_location: string;
  to_location: string;
  transporter_name: string;
  fair: number;
  comi_ext: number;
  advance: number;
  adv_pay_date?: string | null;
  remarks?: string | null;
}): Promise<SelfBalanceRecord> {
  return apiFetch<SelfBalanceRecord>("/self-balances", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function receiveSelfBalanceApi(
  id: string,
  payload: {
    amount_received: number;
    receipt_date: string;
    remarks?: string | null;
    mark_settled?: boolean;
  }
): Promise<SelfBalanceRecord> {
  return apiFetch<SelfBalanceRecord>(`/self-balances/${id}/receive`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Excel Import / Export & ReportLab PDF Downloads
export interface ExcelImportResult {
  counts: Record<string, number>;
  warnings: string[];
}

export interface DatabaseResetResult {
  status: string;
  deleted_counts: Record<string, number>;
  total_deleted: number;
}

export async function resetDatabaseDataApi(payload: {
  confirm_text: string;
  include_credit_cards?: boolean;
  include_km_rules?: boolean;
}): Promise<DatabaseResetResult> {
  return apiFetch<DatabaseResetResult>("/reports/reset-data", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function importExcelApi(
  file: File,
  financialYear = "2026-27"
): Promise<ExcelImportResult> {
  const { access } = getStoredTokens();
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(
    `${API_BASE}/reports/import-excel?financial_year=${encodeURIComponent(
      financialYear
    )}`,
    {
      method: "POST",
      headers: access ? { Authorization: `Bearer ${access}` } : {},
      body: fd,
    }
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Excel import failed");
  }
  return res.json();
}

export async function downloadProtectedFile(
  path: string,
  fallbackFilename: string
): Promise<void> {
  const { access } = getStoredTokens();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: access ? { Authorization: `Bearer ${access}` } : {},
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fallbackFilename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export async function openProtectedPdf(
  path: string,
  title = "PDF Preview"
): Promise<void> {
  // Open tab synchronously during user click so popup blockers allow it
  const previewWin = window.open("", "_blank");
  if (previewWin && previewWin.document) {
    previewWin.document.title = title;
    previewWin.document.body.innerHTML =
      '<div style="font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;color:#475569;font-size:14px;">Opening PDF preview...</div>';
  }
  const { access } = getStoredTokens();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: access ? { Authorization: `Bearer ${access}` } : {},
  });
  if (!res.ok) {
    if (previewWin && !previewWin.closed) previewWin.close();
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to open PDF (${res.status})`);
  }
  const rawBlob = await res.blob();
  const pdfBlob = new Blob([rawBlob], { type: "application/pdf" });
  const blobUrl = URL.createObjectURL(pdfBlob);
  if (previewWin && !previewWin.closed) {
    previewWin.location.replace(blobUrl);
  } else {
    const a = document.createElement("a");
    a.href = blobUrl;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    document.body.appendChild(a);
    a.click();
    a.remove();
  }
  setTimeout(() => URL.revokeObjectURL(blobUrl), 60_000);
}

// Public Website CMS (beniwallogistics.com) & Quote Inquiries
export interface WebsiteStatItem {
  label: string;
  value: string;
}

export interface WebsiteServiceItem {
  title: string;
  description: string;
  icon: string;
}

export interface WebsiteFleetItem {
  title: string;
  capacity: string;
  route_focus: string;
  highlights: string;
}

export interface WebsiteCorridorItem {
  origin: string;
  destination: string;
  transit_note: string;
}

export interface WebsiteSettings {
  company_name: string;
  short_name: string;
  domain: string;
  tagline: string;
  hero_badge: string;
  hero_title: string;
  hero_subtitle: string;
  primary_cta_label: string;
  secondary_cta_label: string;
  about_title: string;
  about_description: string;
  phone: string;
  whatsapp: string;
  email: string;
  head_office: string;
  branch_office: string;
  working_hours: string;
  gst_note: string;
  footer_note: string;
  show_stats: boolean;
  show_services: boolean;
  show_fleet: boolean;
  show_corridors: boolean;
  show_about: boolean;
  show_contact_form: boolean;
  stats: WebsiteStatItem[];
  services: WebsiteServiceItem[];
  fleet: WebsiteFleetItem[];
  corridors: WebsiteCorridorItem[];
  updated_at?: string | null;
  form_token?: string;
}

export type InquiryStatus = "NEW" | "CONTACTED" | "QUOTED" | "CLOSED";

export interface WebsiteInquiry {
  id: string;
  name: string;
  company?: string | null;
  phone: string;
  email?: string | null;
  from_location: string;
  to_location: string;
  vehicle_type?: string | null;
  weight_or_load?: string | null;
  message?: string | null;
  status: InquiryStatus;
  admin_notes?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export async function getPublicWebsiteSettingsApi(): Promise<WebsiteSettings> {
  const res = await fetch(`${API_BASE}/website/public`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to load website details (${res.status})`);
  }
  return res.json();
}

export async function submitPublicInquiryApi(payload: {
  name: string;
  company?: string;
  phone: string;
  email?: string;
  from_location: string;
  to_location: string;
  vehicle_type?: string;
  weight_or_load?: string;
  message?: string;
  company_website?: string;
  form_token?: string;
}): Promise<WebsiteInquiry> {
  const res = await fetch(`${API_BASE}/website/inquiries`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to submit inquiry (${res.status})`);
  }
  return res.json();
}

export async function getAdminWebsiteSettingsApi(): Promise<WebsiteSettings> {
  return apiFetch<WebsiteSettings>("/website/admin/settings");
}

export async function updateAdminWebsiteSettingsApi(
  payload: Omit<WebsiteSettings, "updated_at">
): Promise<WebsiteSettings> {
  return apiFetch<WebsiteSettings>("/website/admin/settings", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function listAdminInquiriesApi(
  statusFilter?: InquiryStatus,
  search?: string
): Promise<WebsiteInquiry[]> {
  const qs = new URLSearchParams();
  if (statusFilter) qs.set("status_filter", statusFilter);
  if (search && search.trim()) qs.set("search", search.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<WebsiteInquiry[]>(`/website/admin/inquiries${suffix}`);
}

export async function updateAdminInquiryApi(
  id: string,
  payload: { status?: InquiryStatus; admin_notes?: string | null }
): Promise<WebsiteInquiry> {
  return apiFetch<WebsiteInquiry>(`/website/admin/inquiries/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteAdminInquiryApi(id: string): Promise<void> {
  return apiFetch<void>(`/website/admin/inquiries/${id}`, {
    method: "DELETE",
  });
}

// Monthly & Trip-Based Driver Reports
export interface DriverReportSummary {
  trip_count: number;
  cycle_count: number;
  months_count: number;
  total_km: number;
  km_amount: number;
  dr_advance_total: number;
  uria_total: number;
  toll_ext_total: number;
  diesel_deduction_total: number;
  adjustment_total: number;
  driver_settlement_total: number;
  paid_amount_total: number;
  pending_settlement_total: number;
  monthly_salary_total: number;
}

export interface DriverMonthlyRow {
  month: string;
  month_label: string;
  vehicle_no: string;
  driver_id?: string | null;
  driver_name: string;
  driver_phone?: string | null;
  monthly_salary: number;
  trip_count: number;
  cycle_count: number;
  total_km: number;
  km_amount: number;
  dr_advance_total: number;
  uria_total: number;
  toll_ext_total: number;
  diesel_deduction: number;
  adjustment_amount: number;
  driver_settlement_amount: number;
  paid_amount: number;
  pending_amount: number;
}

export interface DriverTripRow {
  trip_id: string;
  s_no: number;
  trip_date: string;
  month: string;
  vehicle_no: string;
  driver_id?: string | null;
  driver_name: string;
  from_location: string;
  to_location: string;
  transporter_name: string;
  fair: number;
  dr_advance_total: number;
  dr_advance_tranches: DrAdvanceTranche[];
  uria: number;
  toll_ext: number;
  cycle_id?: string | null;
  cycle_label?: string | null;
  is_cycle_closing_trip: boolean;
  cycle_total_km: number;
  cycle_km_amount: number;
  cycle_diesel_deduction: number;
  cycle_adjustment_amount: number;
  cycle_driver_settlement?: number | null;
  settlement_note?: string | null;
  paid_amount?: number | null;
  paid_date?: string | null;
}

export interface DriverReportResponse {
  financial_year: string;
  available_months: string[];
  summary: DriverReportSummary;
  monthly_rows: DriverMonthlyRow[];
  trip_rows: DriverTripRow[];
}

export async function getDriverReportApi(params?: {
  financial_year?: string;
  vehicle_no?: string;
  driver_id?: string;
  month?: string;
  search?: string;
}): Promise<DriverReportResponse> {
  const qs = new URLSearchParams();
  if (params?.financial_year) qs.set("financial_year", params.financial_year);
  if (params?.vehicle_no && params.vehicle_no !== "ALL")
    qs.set("vehicle_no", params.vehicle_no);
  if (params?.driver_id && params.driver_id !== "ALL")
    qs.set("driver_id", params.driver_id);
  if (params?.month && params.month !== "ALL") qs.set("month", params.month);
  if (params?.search && params.search.trim()) qs.set("search", params.search.trim());
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<DriverReportResponse>(`/own-fleet/driver-report${query}`);
}

export function downloadManagerExportApi(
  module:
    | "brokerage"
    | "own_trips"
    | "own_cycles"
    | "own_expenses"
    | "pump"
    | "self_balance"
    | "vehicles"
    | "parties"
    | "drivers"
    | "routes"
    | "inquiries"
    | "credit_cards",
  format: "excel" | "pdf",
  filters?: Record<string, string | boolean | undefined>
): Promise<void> {
  const qs = new URLSearchParams({ module, format });
  if (filters) {
    Object.entries(filters).forEach(([k, v]) => {
      if (v === undefined || v === "" || v === "ALL") return;
      qs.set(k, String(v));
    });
  }
  if (format === "pdf") {
    return openProtectedPdf(
      `/reports/manager-export?${qs.toString()}`,
      `${module}_filtered.pdf`
    );
  }
  return downloadProtectedFile(
    `/reports/manager-export?${qs.toString()}`,
    `${module}_filtered.xlsx`
  );
}

// Profile & Effective-Dated KM Fair Charge
export interface KmRateRule {
  id: string;
  km_rate: number;
  effective_from: string;
  vehicle_no: string;
  notes?: string | null;
  updated_by_name?: string | null;
  created_at?: string | null;
}

export interface EffectiveKmRate {
  vehicle_no: string;
  as_of_date: string;
  km_rate: number;
  effective_from?: string | null;
  rule_scope: string;
}

export interface ProfileOverview {
  user: User;
  current_global_km_rate: number;
  next_scheduled_rule?: KmRateRule | null;
  rate_rules: KmRateRule[];
}

export async function getProfileOverviewApi(): Promise<ProfileOverview> {
  return apiFetch<ProfileOverview>("/profile");
}

export async function updateMyProfileApi(payload: {
  full_name?: string;
  email?: string;
  current_password?: string;
  new_password?: string;
}): Promise<User> {
  return apiFetch<User>("/profile/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function upsertKmRateRuleApi(payload: {
  km_rate: number;
  effective_from: string;
  vehicle_no: string;
  notes?: string | null;
}): Promise<KmRateRule> {
  return apiFetch<KmRateRule>("/profile/km-rate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getEffectiveKmRateApi(
  vehicleNo: string,
  asOfDate?: string
): Promise<EffectiveKmRate> {
  const qs = new URLSearchParams({ vehicle_no: vehicleNo });
  if (asOfDate) qs.set("as_of_date", asOfDate);
  return apiFetch<EffectiveKmRate>(`/profile/km-rate/effective?${qs.toString()}`);
}

// Credit Card Manager
export type CreditCardStatusFilter =
  | "ALL"
  | "PAID"
  | "UNPAID"
  | "ALERT_2D"
  | "FLAGGED"
  | "ACTIVE"
  | "INACTIVE";

export type CreditCardTxType = "USE" | "PAYMENT" | "BILL_ADJUST";

export interface CreditCardItem {
  id: string;
  card_label: string;
  bank_name: string;
  last4: string;
  holder_name: string;
  cycle_tag?: string | null;
  bill_day: number;
  pay_day: number;
  cycle_code: string;
  credit_limit: number;
  default_swap_limit: number;
  is_flagged: boolean;
  is_active: boolean;
  display_order: number;
  notes?: string | null;
  billing_month: string;
  month_label: string;
  bill_amount: number;
  paid_amount: number;
  balance_due: number;
  use_value: number;
  is_paid: boolean;
  bill_status: "UNBILLED" | "PENDING" | "PARTIAL" | "PAID";
  paid_date?: string | null;
  remarks?: string | null;
  next_bill_date: string;
  days_to_bill: number;
  next_pay_date: string;
  days_to_pay: number;
  bill_alert_soon: boolean;
  pay_alert_soon: boolean;
  is_overdue: boolean;
}

export interface CreditCardBoardResponse {
  billing_month: string;
  month_label: string;
  available_months: string[];
  as_of_date: string;
  summary: {
    card_count: number;
    active_count: number;
    flagged_count: number;
    paid_count: number;
    unpaid_count: number;
    total_bill_amount: number;
    total_paid_amount: number;
    total_balance_due: number;
    total_use_value: number;
    alert_2d_count: number;
  };
  items: CreditCardItem[];
}

export interface CreditCardAlertItem {
  card_id: string;
  card_label: string;
  bank_name: string;
  holder_name: string;
  cycle_code: string;
  alert_type: "PAY_DATE" | "BILL_DATE" | "OVERDUE_PAY";
  severity: "OVERDUE" | "DUE_TODAY" | "ALERT_SOON";
  target_date: string;
  days_remaining: number;
  billing_month: string;
  bill_amount: number;
  balance_due: number;
  use_value: number;
  is_paid: boolean;
  message: string;
}

export interface CreditCardTx {
  id: string;
  card_id: string;
  card_label: string;
  billing_month: string;
  tx_date: string;
  tx_type: CreditCardTxType;
  amount: number;
  use_units: number;
  description?: string | null;
  reference?: string | null;
  created_by?: string | null;
  created_at?: string | null;
}

export async function listCreditCardsApi(params?: {
  billing_month?: string;
  search?: string;
  status_filter?: CreditCardStatusFilter;
  as_of_date?: string;
}): Promise<CreditCardBoardResponse> {
  const qs = new URLSearchParams();
  if (params?.billing_month) qs.set("billing_month", params.billing_month);
  if (params?.search && params.search.trim()) qs.set("search", params.search.trim());
  if (params?.status_filter && params.status_filter !== "ALL")
    qs.set("status_filter", params.status_filter);
  if (params?.as_of_date) qs.set("as_of_date", params.as_of_date);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<CreditCardBoardResponse>(`/credit-cards${suffix}`);
}

export async function listCreditCardAlertsApi(
  days = 2,
  asOfDate?: string
): Promise<CreditCardAlertItem[]> {
  const qs = new URLSearchParams({ days: String(days) });
  if (asOfDate) qs.set("as_of_date", asOfDate);
  return apiFetch<CreditCardAlertItem[]>(`/credit-cards/alerts?${qs.toString()}`);
}

export async function createCreditCardApi(
  payload: {
    card_label: string;
    bank_name: string;
    last4: string;
    holder_name: string;
    cycle_tag?: string | null;
    bill_day: number;
    pay_day: number;
    credit_limit?: number;
    default_swap_limit?: number;
    is_flagged?: boolean;
    is_active?: boolean;
    display_order?: number;
    notes?: string | null;
  },
  billingMonth?: string,
  initialBillAmount = 0,
  initialUseValue = 0
): Promise<CreditCardItem> {
  const qs = new URLSearchParams();
  if (billingMonth) qs.set("billing_month", billingMonth);
  if (initialBillAmount) qs.set("initial_bill_amount", String(initialBillAmount));
  if (initialUseValue) qs.set("initial_use_value", String(initialUseValue));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<CreditCardItem>(`/credit-cards${suffix}`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateCreditCardApi(
  cardId: string,
  payload: Partial<{
    card_label: string;
    bank_name: string;
    last4: string;
    holder_name: string;
    cycle_tag: string | null;
    bill_day: number;
    pay_day: number;
    credit_limit: number;
    default_swap_limit: number;
    is_flagged: boolean;
    is_active: boolean;
    display_order: number;
    notes: string | null;
  }>,
  billingMonth?: string
): Promise<CreditCardItem> {
  const suffix = billingMonth ? `?billing_month=${encodeURIComponent(billingMonth)}` : "";
  return apiFetch<CreditCardItem>(`/credit-cards/${cardId}${suffix}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function upsertCreditCardMonthApi(
  cardId: string,
  payload: {
    billing_month: string;
    bill_amount?: number;
    paid_amount?: number;
    use_value?: number;
    is_paid?: boolean;
    paid_date?: string | null;
    remarks?: string | null;
  }
): Promise<CreditCardItem> {
  return apiFetch<CreditCardItem>(`/credit-cards/${cardId}/month`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function listCreditCardTxsApi(
  cardId: string,
  billingMonth?: string
): Promise<CreditCardTx[]> {
  const suffix = billingMonth ? `?billing_month=${encodeURIComponent(billingMonth)}` : "";
  return apiFetch<CreditCardTx[]>(`/credit-cards/${cardId}/transactions${suffix}`);
}

export async function addCreditCardTxApi(
  cardId: string,
  payload: {
    billing_month: string;
    tx_date: string;
    tx_type: CreditCardTxType;
    amount: number;
    use_units: number;
    description?: string | null;
    reference?: string | null;
  }
): Promise<CreditCardTx> {
  return apiFetch<CreditCardTx>(`/credit-cards/${cardId}/transactions`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function deleteCreditCardTxApi(txId: string): Promise<void> {
  return apiFetch<void>(`/credit-cards/transactions/${txId}`, {
    method: "DELETE",
  });
}

export async function deleteCreditCardApi(cardId: string): Promise<void> {
  return apiFetch<void>(`/credit-cards/${cardId}`, {
    method: "DELETE",
  });
}
