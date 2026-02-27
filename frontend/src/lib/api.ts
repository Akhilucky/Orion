/**
 * Obsidian API client — typed fetch wrapper for the backend.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `API error: ${res.status}`);
  }
  if (res.status === 204) return {} as T;
  return res.json();
}

// ── Types ────────────────────────────────────────────────────────

export interface MCPServer {
  id: string;
  name: string;
  display_name: string;
  description: string;
  version: string;
  endpoint_url: string;
  status: string;
  capabilities: string[];
  capabilities_description: string | null;
  tools: Record<string, unknown>;
  data_classification: string;
  trust_score: number;
  cost_per_call: number;
  avg_latency_ms: number;
  allowed_regions: string[];
  tags: string[];
  enabled: boolean;
  total_calls: number;
  success_count: number;
  failure_count: number;
  success_rate: number;
  created_at: string;
  updated_at: string;
}

export interface MCPListResponse {
  items: MCPServer[];
  total: number;
  page: number;
  page_size: number;
}

export interface RouteRequest {
  query: string;
  context?: Record<string, unknown>;
  max_cost?: number;
  min_trust?: number;
  required_tags?: string[];
}

export interface RoutingCandidate {
  mcp: { id: string; name: string; display_name: string; capabilities: string[]; trust_score: number; cost_per_call: number };
  similarity_score: number;
  policy_score: number;
  historical_score: number;
  final_score: number;
  policy_violations: string[];
  rejected: boolean;
  rejection_reason: string | null;
}

export interface DecisionTrace {
  decision_id: string;
  query: string;
  selected_mcp: MCPServer;
  candidates: RoutingCandidate[];
  reasoning: string[];
  risk_assessment: Record<string, unknown>;
  policy_checks: Record<string, unknown>[];
  scoring_weights: Record<string, number>;
  execution_time_ms: number;
  timestamp: string;
}

export interface RouteResponse {
  decision_id: string;
  selected_mcp: { id: string; name: string; display_name: string };
  final_score: number;
  trace: DecisionTrace;
  alternatives: RoutingCandidate[];
}

export interface Policy {
  id: string;
  name: string;
  description: string | null;
  policy_type: string;
  priority: string;
  enabled: boolean;
  enforce: boolean;
  max_cost: number | null;
  min_trust_score: number | null;
  allowed_regions: string[];
  created_at: string;
}

export interface HealthResponse {
  status: string;
  version: string;
  environment: string;
  database: string;
}

// ── API Functions ────────────────────────────────────────────────

export const api = {
  // Health
  health: () => apiFetch<HealthResponse>("/health"),
  info: () => apiFetch<Record<string, unknown>>("/info"),

  // MCP Registry
  listMCPs: (page = 1, pageSize = 20) =>
    apiFetch<MCPListResponse>(`/mcps/?page=${page}&page_size=${pageSize}`),

  getMCP: (id: string) => apiFetch<MCPServer>(`/mcps/${id}`),

  registerMCP: (data: Partial<MCPServer>) =>
    apiFetch<MCPServer>("/mcps/", { method: "POST", body: JSON.stringify(data) }),

  deleteMCP: (id: string) => apiFetch<void>(`/mcps/${id}`, { method: "DELETE" }),

  reindexEmbeddings: () =>
    apiFetch<{ reindexed: number }>("/mcps/reindex", { method: "POST" }),

  // Routing
  route: (request: RouteRequest) =>
    apiFetch<RouteResponse>("/route/", { method: "POST", body: JSON.stringify(request) }),

  getDecisions: (limit = 20) =>
    apiFetch<Record<string, unknown>[]>(`/route/decisions?limit=${limit}`),

  getDecisionTrace: (id: string) => apiFetch<DecisionTrace>(`/route/decisions/${id}`),

  submitFeedback: (data: { decision_id: string; outcome: string; latency_ms?: number }) =>
    apiFetch<{ status: string }>("/route/feedback", { method: "POST", body: JSON.stringify(data) }),

  // Policies
  listPolicies: () => apiFetch<{ items: Policy[]; total: number }>("/policies/"),

  createPolicy: (data: Partial<Policy>) =>
    apiFetch<Policy>("/policies/", { method: "POST", body: JSON.stringify(data) }),

  deletePolicy: (id: string) => apiFetch<void>(`/policies/${id}`, { method: "DELETE" }),

  // ── Capabilities ───────────────────────────────────────────
  discoverCapabilities: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/capabilities/${mcpId}/discover`, { method: "POST" }),

  getCapabilities: (mcpId: string) =>
    apiFetch<Record<string, unknown>[]>(`/capabilities/${mcpId}`),

  checkDrift: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/capabilities/${mcpId}/drift`, { method: "POST" }),

  // ── Trust & Risk ───────────────────────────────────────────
  getTrustScore: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/trust/${mcpId}/score`),

  getRiskAssessment: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/trust/${mcpId}/risk`),

  getTrustHistory: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/trust/${mcpId}/history`),

  // ── Context Router ─────────────────────────────────────────
  optimizeContext: (data: { query: string; context: string; classification?: string; max_tokens?: number }) =>
    apiFetch<Record<string, unknown>>("/context/optimize", { method: "POST", body: JSON.stringify(data) }),

  redactContext: (data: { text: string; classification?: string }) =>
    apiFetch<Record<string, unknown>>("/context/redact", { method: "POST", body: JSON.stringify(data) }),

  // ── Observability ──────────────────────────────────────────
  getDashboard: (hours?: number) =>
    apiFetch<Record<string, unknown>>(`/observability/dashboard${hours ? `?hours=${hours}` : ""}`),

  getCostAnalytics: (hours?: number) =>
    apiFetch<Record<string, unknown>>(`/observability/cost${hours ? `?hours=${hours}` : ""}`),

  getTokenUsage: (hours?: number) =>
    apiFetch<Record<string, unknown>>(`/observability/tokens${hours ? `?hours=${hours}` : ""}`),

  getFailureHeatmap: (hours?: number) =>
    apiFetch<Record<string, unknown>>(`/observability/failures${hours ? `?hours=${hours}` : ""}`),

  getLatencyDistribution: (hours?: number) =>
    apiFetch<Record<string, unknown>>(`/observability/latency${hours ? `?hours=${hours}` : ""}`),

  // ── Feedback ───────────────────────────────────────────────
  recordFeedback: (data: { routing_decision_id: string; mcp_server_id: string; signal: string; source?: string; rating?: number; query?: string }) =>
    apiFetch<Record<string, unknown>>("/feedback/", { method: "POST", body: JSON.stringify(data) }),

  recordOverride: (data: { routing_decision_id: string; original_mcp_id: string; correct_mcp_id: string; reason?: string; query?: string }) =>
    apiFetch<Record<string, unknown>>("/feedback/override", { method: "POST", body: JSON.stringify(data) }),

  getMCPRankings: () =>
    apiFetch<Record<string, unknown>>("/feedback/rankings"),

  getSpecializations: () =>
    apiFetch<Record<string, unknown>>("/feedback/specializations"),

  // ── Simulation ─────────────────────────────────────────────
  dryRun: (data: { mcp_id: string; query: string; context?: string; simulate_failures?: boolean }) =>
    apiFetch<Record<string, unknown>>("/simulation/dry-run", { method: "POST", body: JSON.stringify(data) }),

  compareMCPs: (data: { mcp_ids: string[]; query: string; context?: string }) =>
    apiFetch<Record<string, unknown>>("/simulation/compare", { method: "POST", body: JSON.stringify(data) }),

  riskPreview: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/simulation/risk-preview/${mcpId}`),

  estimateCost: (data: { mcp_id: string; input_tokens: number; expected_calls?: number }) =>
    apiFetch<Record<string, unknown>>("/simulation/cost-estimate", { method: "POST", body: JSON.stringify(data) }),

  // ── Ontology ───────────────────────────────────────────────
  createOntologyNode: (data: Record<string, unknown>) =>
    apiFetch<Record<string, unknown>>("/ontology/nodes", { method: "POST", body: JSON.stringify(data) }),

  getOntologyNode: (nodeId: string) =>
    apiFetch<Record<string, unknown>>(`/ontology/nodes/${nodeId}`),

  getOntologyNeighbors: (nodeId: string, hops?: number) =>
    apiFetch<Record<string, unknown>>(`/ontology/nodes/${nodeId}/neighbors${hops ? `?hops=${hops}` : ""}`),

  createOntologyEdge: (data: Record<string, unknown>) =>
    apiFetch<Record<string, unknown>>("/ontology/edges", { method: "POST", body: JSON.stringify(data) }),

  findToolsForDomain: (domain: string) =>
    apiFetch<Record<string, unknown>>(`/ontology/domain/${domain}/tools`),

  getOntologyStats: () =>
    apiFetch<Record<string, unknown>>("/ontology/stats"),

  autoMapMCP: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/ontology/auto-map/${mcpId}`, { method: "POST" }),

  // ── Gateway ────────────────────────────────────────────────
  registerModel: (data: Record<string, unknown>) =>
    apiFetch<Record<string, unknown>>("/gateway/models", { method: "POST", body: JSON.stringify(data) }),

  listModels: (provider?: string, enabledOnly?: boolean) =>
    apiFetch<Record<string, unknown>[]>(`/gateway/models?${provider ? `provider=${provider}&` : ""}${enabledOnly !== undefined ? `enabled_only=${enabledOnly}` : ""}`),

  getModel: (name: string) =>
    apiFetch<Record<string, unknown>>(`/gateway/models/${name}`),

  selectBestModel: (data: { task?: string; max_cost_per_token?: number; min_quality?: number; require_streaming?: boolean; require_vision?: boolean }) =>
    apiFetch<Record<string, unknown>>("/gateway/select", { method: "POST", body: JSON.stringify(data) }),

  getFallbackChain: (modelName: string) =>
    apiFetch<Record<string, unknown>>(`/gateway/models/${modelName}/fallback-chain`),

  getBenchmarkReport: () =>
    apiFetch<Record<string, unknown>>("/gateway/benchmark"),

  // ── Guardrails ─────────────────────────────────────────────
  createGuardrail: (data: Record<string, unknown>) =>
    apiFetch<Record<string, unknown>>("/guardrails/", { method: "POST", body: JSON.stringify(data) }),

  listGuardrails: (activeOnly?: boolean) =>
    apiFetch<Record<string, unknown>[]>(`/guardrails/?active_only=${activeOnly ?? true}`),

  updateGuardrail: (id: string, data: Record<string, unknown>) =>
    apiFetch<Record<string, unknown>>(`/guardrails/${id}`, { method: "PATCH", body: JSON.stringify(data) }),

  deleteGuardrail: (id: string) =>
    apiFetch<void>(`/guardrails/${id}`, { method: "DELETE" }),

  checkGuardrails: (data: { mcp_id: string; requester?: string; requested_tokens?: number }) =>
    apiFetch<Record<string, unknown>>("/guardrails/check", { method: "POST", body: JSON.stringify(data) }),

  activateKillSwitch: (data: { mcp_id: string; reason: string }) =>
    apiFetch<Record<string, unknown>>("/guardrails/kill-switch", { method: "POST", body: JSON.stringify(data) }),

  deactivateKillSwitch: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/guardrails/kill-switch/${mcpId}`, { method: "DELETE" }),

  getViolations: (limit?: number) =>
    apiFetch<Record<string, unknown>[]>(`/guardrails/violations?limit=${limit ?? 50}`),

  // ── Developer Experience ───────────────────────────────────
  exportConfig: () =>
    apiFetch<Record<string, unknown>>("/dx/config/export"),

  importConfig: (data: { config: Record<string, unknown>; dry_run?: boolean }) =>
    apiFetch<Record<string, unknown>>("/dx/config/import", { method: "POST", body: JSON.stringify(data) }),

  runTestHarness: (data: { mcp_id: string; queries: string[] }) =>
    apiFetch<Record<string, unknown>>("/dx/test-harness", { method: "POST", body: JSON.stringify(data) }),

  provisionSandbox: (mcpId: string) =>
    apiFetch<Record<string, unknown>>("/dx/sandbox", { method: "POST", body: JSON.stringify({ mcp_id: mcpId }) }),

  deprovisionSandbox: (mcpId: string) =>
    apiFetch<Record<string, unknown>>(`/dx/sandbox/${mcpId}`, { method: "DELETE" }),

  getDiagnostics: () =>
    apiFetch<Record<string, unknown>>("/dx/diagnostics"),

  getQuickStart: () =>
    apiFetch<Record<string, unknown>>("/dx/quick-start"),

  playground: (data: { query: string; context?: string; mcp_id?: string; dry_run?: boolean }) =>
    apiFetch<Record<string, unknown>>("/dx/playground", { method: "POST", body: JSON.stringify(data) }),
};
