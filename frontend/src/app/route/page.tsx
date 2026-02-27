"use client";

import { useState } from "react";
import { api, type RouteResponse } from "@/lib/api";

export default function RoutePage() {
  const [query, setQuery] = useState("");
  const [maxCost, setMaxCost] = useState("");
  const [minTrust, setMinTrust] = useState("");
  const [result, setResult] = useState<RouteResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleRoute = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await api.route({
        query,
        max_cost: maxCost ? parseFloat(maxCost) : undefined,
        min_trust: minTrust ? parseFloat(minTrust) : undefined,
      });
      setResult(response);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-obsidian-950">Route Query</h1>
        <p className="text-obsidian-600 mt-1">
          Submit a natural language query to find the optimal MCP server
        </p>
      </div>

      {/* Query Form */}
      <form onSubmit={handleRoute} className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-6 space-y-4">
        <div>
          <label className="block text-sm font-medium text-obsidian-700 mb-1">
            Query / Task Description
          </label>
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            rows={3}
            className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm focus:ring-2 focus:ring-obsidian-400 focus:border-transparent outline-none resize-none"
            placeholder="Describe what you need... e.g., 'Generate a Python REST API for user management'"
            required
          />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-obsidian-700 mb-1">
              Max Cost ($)
            </label>
            <input
              type="number"
              step="0.0001"
              value={maxCost}
              onChange={(e) => setMaxCost(e.target.value)}
              className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm focus:ring-2 focus:ring-obsidian-400 outline-none"
              placeholder="Optional"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-obsidian-700 mb-1">
              Min Trust Score (0-1)
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              max="1"
              value={minTrust}
              onChange={(e) => setMinTrust(e.target.value)}
              className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm focus:ring-2 focus:ring-obsidian-400 outline-none"
              placeholder="Optional"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="px-6 py-2.5 bg-obsidian-600 text-white rounded-lg hover:bg-obsidian-700 disabled:opacity-50 transition font-medium"
        >
          {loading ? "Routing..." : "Find Best MCP"}
        </button>
      </form>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
          {error}
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="space-y-6">
          {/* Selected MCP */}
          <div className="bg-green-50 border border-green-200 rounded-xl p-6">
            <div className="flex justify-between items-start">
              <div>
                <p className="text-xs font-medium text-green-600 uppercase tracking-wider">Selected MCP</p>
                <h2 className="text-2xl font-bold text-green-900 mt-1">
                  {result.selected_mcp.display_name}
                </h2>
                <p className="text-sm text-green-700">{result.selected_mcp.name}</p>
              </div>
              <div className="text-right">
                <p className="text-3xl font-bold text-green-700">
                  {(result.final_score * 100).toFixed(1)}%
                </p>
                <p className="text-xs text-green-600">confidence</p>
              </div>
            </div>
          </div>

          {/* Decision Trace */}
          <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-6">
            <h3 className="text-lg font-semibold text-obsidian-900 mb-4">
              Decision Trace
            </h3>

            {/* Reasoning Steps */}
            <div className="mb-6">
              <h4 className="text-sm font-medium text-obsidian-600 mb-2">Reasoning</h4>
              <div className="space-y-1">
                {result.trace.reasoning.map((step, i) => (
                  <div key={i} className="flex items-start space-x-2 text-sm">
                    <span className="text-obsidian-400 font-mono text-xs mt-0.5">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <p className="text-obsidian-700">{step}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Scoring */}
            <div className="mb-6">
              <h4 className="text-sm font-medium text-obsidian-600 mb-2">Scoring Weights</h4>
              <div className="grid grid-cols-3 gap-4">
                {Object.entries(result.trace.scoring_weights).map(([key, weight]) => (
                  <div key={key} className="text-center p-3 bg-obsidian-50 rounded-lg">
                    <p className="text-xs text-obsidian-500 capitalize">{key}</p>
                    <p className="text-lg font-bold text-obsidian-800">
                      {((weight as number) * 100).toFixed(0)}%
                    </p>
                  </div>
                ))}
              </div>
            </div>

            {/* Candidates */}
            <div>
              <h4 className="text-sm font-medium text-obsidian-600 mb-2">
                All Candidates ({result.trace.candidates.length})
              </h4>
              <div className="space-y-2">
                {result.trace.candidates.map((c, i) => (
                  <div
                    key={i}
                    className={`flex items-center justify-between p-3 rounded-lg ${
                      c.rejected
                        ? "bg-red-50 border border-red-100"
                        : i === 0
                        ? "bg-green-50 border border-green-100"
                        : "bg-obsidian-50 border border-obsidian-100"
                    }`}
                  >
                    <div>
                      <span className="font-medium text-sm">{c.mcp.display_name}</span>
                      {c.rejected && (
                        <span className="ml-2 text-xs text-red-600">REJECTED</span>
                      )}
                    </div>
                    <div className="flex space-x-4 text-xs font-mono">
                      <span>sim: {c.similarity_score.toFixed(3)}</span>
                      <span>pol: {c.policy_score.toFixed(3)}</span>
                      <span>hist: {c.historical_score.toFixed(3)}</span>
                      <span className="font-bold">= {c.final_score.toFixed(3)}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <p className="text-xs text-obsidian-400 mt-4">
              Execution time: {result.trace.execution_time_ms.toFixed(2)}ms |
              Decision ID: {result.decision_id}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
