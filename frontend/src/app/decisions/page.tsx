"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

interface Decision {
  id: string;
  query: string;
  mcp_server_id: string;
  final_score: number;
  outcome: string;
  created_at: string;
}

export default function DecisionsPage() {
  const [decisions, setDecisions] = useState<Decision[]>([]);

  useEffect(() => {
    api.getDecisions(50).then((data) => setDecisions(data as Decision[])).catch(console.error);
  }, []);

  const outcomeStyle: Record<string, string> = {
    success: "bg-green-100 text-green-800",
    failure: "bg-red-100 text-red-800",
    pending: "bg-yellow-100 text-yellow-800",
    timeout: "bg-orange-100 text-orange-800",
    rejected: "bg-red-100 text-red-700",
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-obsidian-950">Routing Decisions</h1>
        <p className="text-obsidian-600 mt-1">
          History of all routing decisions with outcomes and traces
        </p>
      </div>

      {decisions.length > 0 ? (
        <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 overflow-hidden">
          <table className="min-w-full divide-y divide-obsidian-100">
            <thead className="bg-obsidian-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                  Query
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                  Score
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                  Outcome
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                  Timestamp
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-obsidian-600 uppercase">
                  ID
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-obsidian-50">
              {decisions.map((d) => (
                <tr key={d.id} className="hover:bg-obsidian-50/50 transition">
                  <td className="px-6 py-4">
                    <p className="text-sm text-obsidian-900 truncate max-w-md">
                      {d.query}
                    </p>
                  </td>
                  <td className="px-6 py-4 text-sm font-mono">
                    {d.final_score?.toFixed(3)}
                  </td>
                  <td className="px-6 py-4">
                    <span
                      className={`px-2 py-0.5 rounded text-xs font-medium ${
                        outcomeStyle[d.outcome] || "bg-gray-100"
                      }`}
                    >
                      {d.outcome}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-xs text-obsidian-500">
                    {d.created_at ? new Date(d.created_at).toLocaleString() : "—"}
                  </td>
                  <td className="px-6 py-4 text-xs font-mono text-obsidian-400">
                    {d.id.slice(0, 8)}...
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-12 text-center text-obsidian-500">
          No routing decisions recorded yet.
        </div>
      )}
    </div>
  );
}
