export type Value = string | number | null
export type StepUnit = 'month' | 'week'
export const timeLabel = {
  month: { name: 'Mese', plural: 'mesi', adjective: 'mensile', perSecond: 'mesi/s', year: 12 },
  week: { name: 'Settimana', plural: 'settimane', adjective: 'settimanale', perSecond: 'sett./s', year: 52 },
} as const
export type Metrics = Record<string, Value>
export type MetricRow = Metrics & { week: number }
export type EventRow = { week: number; events: string[] }
type Publication = { run_id: string; week: number; state_version: number; step_unit: StepUnit }
type HistoryPage<T> = Publication & { rows: T[] }
type MarketSummary = { market_id: string; week: number; offer_count: number; trade_count: number }
export type Market = {
  market_id: string; week: number; offered_price: string | null; transacted_price: string | null;
  financeable_demand: number; unfinanceable_demand: number; unfilled_demand: number; residual_supply: number;
  offers: { seller_id: number; quantity: number; price: string }[];
  trades: { id: string; buyer_id: number; seller_id: number; quantity: number; price: string; total_cost: string }[];
  failure_reasons: Record<string, number>
}
export type MarketDetail = Publication & { market: Market; offer_count: number; trade_count: number }
export type Snapshot = Publication & {
  status: 'PAUSED' | 'RUNNING' | 'PAUSING' | 'STEPPING' | 'ERROR' | 'TERMINATED';
  sequence_number: number; metrics: Metrics; markets: MarketSummary[]; events: string[];
  inventories: Record<string, number>;
  pending_commands: { command_id: string; type: string; effective_week: number; parameters: Record<string, Value> }[];
  decision_history: CommandResult[];
  central_bank_controls: { reserve_rate: number; policy_rate: number; emergency_rate: number; emergency_lending_enabled: boolean; facility_cap_share: number; ordinary_haircut: number; emergency_haircut: number; weekly_bond_purchase_budget: string };
  runner: { requested_steps_per_second: number; effective_steps_per_second: number; max_speed: boolean; remaining_steps: number; error: string | null }
}
export type Transaction = { id: string; week: number; phase: string; reason: string; postings: unknown[] }
export type Agent = Publication & { agent_id: number; kind: string; columns: Record<string, unknown>; deposit: string | null; reserves: string | null; balance_sheet: unknown; transactions: Transaction[]; total_transactions: number; offset: number; limit: number }
export type CommandResult = { command_id: string; server_sequence: number; effective_week: number | null; status: string; parameters: Record<string, Value>; type: string }

export class ApiError extends Error {
  constructor(readonly status: number, detail: string) { super(detail) }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, headers: { 'Content-Type': 'application/json', ...init?.headers } })
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: string; error?: string }
    throw new ApiError(response.status, body.detail || body.error || `Errore HTTP ${response.status}`)
  }
  return response.json() as Promise<T>
}
const post = <T>(path: string, body: object) => request<T>(path, { method: 'POST', body: JSON.stringify({ schema_version: 1, ...body }) })
export const api = {
  create: (body: { config_path: string; seed: number; initial_population: number; initial_banks: number }) => post<Snapshot>('/api/runs', body),
  snapshot: (id: string, signal?: AbortSignal) => request<Snapshot>(`/api/runs/${id}/snapshot`, { signal }),
  metrics: (id: string, from: number, to: number, signal: AbortSignal) =>
    request<HistoryPage<MetricRow>>(`/api/runs/${id}/metrics?from_week=${from}&to_week=${to}`, { signal }),
  events: (id: string, from: number, to: number, signal: AbortSignal) =>
    request<HistoryPage<EventRow>>(`/api/runs/${id}/event-history?from_week=${from}&to_week=${to}`, { signal }),
  market: (id: string, marketId: string, stateVersion: number, signal: AbortSignal) =>
    request<MarketDetail>(`/api/runs/${id}/markets/${marketId}?state_version=${stateVersion}&trade_limit=12&include_offers=false`, { signal }),
  command: (id: string, body: Record<string, unknown>) => post<CommandResult>(`/api/runs/${id}/commands`, { command_id: crypto.randomUUID(), ...body }),
  save: (id: string, path: string) => post<{ path: string; economic_checksum: string }>(`/api/runs/${id}/checkpoints`, { path }),
  load: (path: string) => post<Snapshot>('/api/runs/import', { path }),
  agent: (id: string, agentId: number, offset: number, signal: AbortSignal) =>
    request<Agent>(`/api/runs/${id}/agents/${agentId}?offset=${offset}&limit=20`, { signal }),
  exportUrl: (id: string) => `/api/runs/${id}/export/metrics.csv`,
  websocket: (id: string) => `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/runs/${id}/events`,
}
