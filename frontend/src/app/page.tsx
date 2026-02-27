"use client";

import { useEffect, useState } from "react";
import { api, type HealthResponse, type MCPListResponse } from "@/lib/api";

export default function DashboardPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [mcps, setMcps] = useState<MCPListResponse | null>(null);
  const [decisions, setDecisions] = useState<Record<string, unknown>[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.allSettled([api.health(), api.listMCPs(), api.getDecisions(5)])
      .then(([h, m, d]) => {
        if (h.status === "fulfilled") setHealth(h.value);
        if (m.status === "fulfilled") setMcps(m.value);
        if (d.status === "fulfilled") setDecisions(d.value);
      })
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-obsidian-950">Dashboard</h1>
        <p className="text-obsidian-600 mt-1">
          Obsidian AI Control Plane — system overview
        </p>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
          {error}
        </div>
      )}

      {/* Status Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <StatusCard
          label="System Status"
          value={health?.status || "—"}
          color={health?.status === "healthy" ? "green" : "yellow"}
        />
        <StatusCard
          label="Database"
          value={health?.database || "—"}
          color={health?.database === "connected" ? "green" : "red"}
        />
        <StatusCard
          label="Registered MCPs"
          value={mcps?.total?.toString() || "0"}
          color="blue"
        />
        <StatusCard
          label="Recent Decisions"
          value={decisions.length.toString()}
          color="purple"
        />
      </div>

      {/* Recent MCPs */}
      <section>
        <h2 className="text-xl font-semibold text-obsidian-900 mb-4">
          Registered MCP Servers
        </h2>
        {mcps && mcps.items.length > 0 ? (
          <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 overflow-hidden">
            <table className="min-w-full divide-y divide-obsidian-100">
              <thead className="bg-obsidian-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                    Name
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                    Status
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                    Trust
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                    Cost
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                    Calls
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                    Success Rate
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-obsidian-50">
                {mcps.items.map((mcp) => (
                  <tr key={mcp.id} className="hover:bg-obsidian-50/50 transition">
                    <td className="px-6 py-4">
                      <div className="font-medium text-obsidian-900">
                        {mcp.display_name}
                      </div>
                      <div className="text-xs text-obsidian-500">{mcp.name}</div>
                    </td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                          mcp.status === "active"
                            ? "bg-green-100 text-green-800"
                            : "bg-yellow-100 text-yellow-800"
                        }`}
                      >
                        {mcp.status}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center space-x-2">
                        <div className="w-16 bg-obsidian-100 rounded-full h-2">
                          <div
                            className="score-bar bg-obsidian-500"
                            style={{ width: `${mcp.trust_score * 100}%` }}
                          />
                        </div>
                        <span className="text-sm">{(mcp.trust_score * 100).toFixed(0)}%</span>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm">
                      ${mcp.cost_per_call.toFixed(4)}
                    </td>
                    <td className="px-6 py-4 text-sm">{mcp.total_calls}</td>
                    <td className="px-6 py-4 text-sm">
                      {(mcp.success_rate * 100).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-8 text-center text-obsidian-500">
            No MCP servers registered yet. Use the API to register your first MCP.
          </div>
        )}
      </section>

      {/* Recent Decisions */}
      <section>
        <h2 className="text-xl font-semibold text-obsidian-900 mb-4">
          Recent Routing Decisions
        </h2>
        {decisions.length > 0 ? (
          <div className="space-y-3">
            {decisions.map((d: any) => (
              <div
                key={d.id}
                className="bg-white rounded-lg shadow-sm border border-obsidian-100 p-4 flex items-center justify-between"
              >
                <div>
                  <p className="font-medium text-obsidian-900 truncate max-w-lg">
                    {d.query}
                  </p>
                  <p className="text-xs text-obsidian-500 mt-1">
                    {d.created_at}
                  </p>
                </div>
                <div className="flex items-center space-x-4">
                  <span className="text-sm font-mono">
                    Score: {d.final_score?.toFixed(3)}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded text-xs font-medium ${
                      d.outcome === "success"
                        ? "bg-green-100 text-green-800"
                        : d.outcome === "pending"
                        ? "bg-yellow-100 text-yellow-800"
                        : "bg-red-100 text-red-800"
                    }`}
                  >
                    {d.outcome}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-8 text-center text-obsidian-500">
            No routing decisions yet.
          </div>
        )}
      </section>
    </div>
  );
}

function StatusCard({
  label,
  value,
  color,
}: {
  label: string;
  value: string;
  color: string;
}) {
  const colorMap: Record<string, string> = {
    green: "border-green-200 bg-green-50",
    yellow: "border-yellow-200 bg-yellow-50",
    red: "border-red-200 bg-red-50",
    blue: "border-blue-200 bg-blue-50",
    purple: "border-purple-200 bg-purple-50",
  };

  return (
    <div
      className={`rounded-xl border p-5 ${colorMap[color] || "border-obsidian-100 bg-white"}`}
    >
      <p className="text-sm text-obsidian-600">{label}</p>
      <p className="text-2xl font-bold mt-1 capitalize">{value}</p>
    </div>
  );
}
