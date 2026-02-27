"use client";

import { useEffect, useState } from "react";
import { api, type Policy } from "@/lib/api";

export default function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(false);

  const loadPolicies = async () => {
    try {
      const data = await api.listPolicies();
      setPolicies(data.items);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => { loadPolicies(); }, []);

  const handleCreate = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setLoading(true);
    const form = new FormData(e.currentTarget);

    try {
      await api.createPolicy({
        name: form.get("name") as string,
        description: form.get("description") as string,
        policy_type: form.get("policy_type") as string,
        priority: form.get("priority") as string,
        max_cost: form.get("max_cost") ? parseFloat(form.get("max_cost") as string) : undefined,
        min_trust_score: form.get("min_trust_score") ? parseFloat(form.get("min_trust_score") as string) : undefined,
        allowed_regions: (form.get("allowed_regions") as string || "").split(",").map(s => s.trim()).filter(Boolean),
        enforce: true,
        enabled: true,
      } as any);
      setShowForm(false);
      loadPolicies();
    } catch (e: any) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this policy?")) return;
    await api.deletePolicy(id);
    loadPolicies();
  };

  const priorityColor: Record<string, string> = {
    critical: "bg-red-100 text-red-800",
    high: "bg-orange-100 text-orange-800",
    medium: "bg-yellow-100 text-yellow-800",
    low: "bg-blue-100 text-blue-800",
  };

  const typeIcon: Record<string, string> = {
    region_lock: "🌍",
    cost_ceiling: "💰",
    trust_gate: "🛡️",
    data_isolation: "🔒",
    rate_limit: "⏱️",
    custom: "⚙️",
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold text-obsidian-950">Policies</h1>
          <p className="text-obsidian-600 mt-1">
            Define routing constraints, cost ceilings, trust gates, and region locks
          </p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="px-4 py-2 text-sm bg-obsidian-600 text-white rounded-lg hover:bg-obsidian-700 transition"
        >
          {showForm ? "Cancel" : "+ New Policy"}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-6 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-obsidian-700 mb-1">Name</label>
              <input name="name" required className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-obsidian-700 mb-1">Type</label>
              <select name="policy_type" className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm outline-none">
                <option value="region_lock">Region Lock</option>
                <option value="cost_ceiling">Cost Ceiling</option>
                <option value="trust_gate">Trust Gate</option>
                <option value="data_isolation">Data Isolation</option>
                <option value="rate_limit">Rate Limit</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-obsidian-700 mb-1">Priority</label>
              <select name="priority" className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm outline-none">
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium" selected>Medium</option>
                <option value="low">Low</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-obsidian-700 mb-1">Description</label>
              <input name="description" className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-obsidian-700 mb-1">Max Cost ($)</label>
              <input name="max_cost" type="number" step="0.001" className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-obsidian-700 mb-1">Min Trust Score</label>
              <input name="min_trust_score" type="number" step="0.01" min="0" max="1" className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm outline-none" />
            </div>
            <div className="col-span-2">
              <label className="block text-sm font-medium text-obsidian-700 mb-1">Allowed Regions (comma-separated)</label>
              <input name="allowed_regions" placeholder="us-east-1, eu-west-1" className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm outline-none" />
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-2 bg-obsidian-600 text-white rounded-lg hover:bg-obsidian-700 disabled:opacity-50 transition"
          >
            {loading ? "Creating..." : "Create Policy"}
          </button>
        </form>
      )}

      {policies.length > 0 ? (
        <div className="grid gap-4">
          {policies.map((p) => (
            <div
              key={p.id}
              className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-5 flex items-center justify-between"
            >
              <div className="flex items-center space-x-4">
                <span className="text-2xl">{typeIcon[p.policy_type] || "📋"}</span>
                <div>
                  <h3 className="font-semibold text-obsidian-900">{p.name}</h3>
                  {p.description && (
                    <p className="text-sm text-obsidian-500">{p.description}</p>
                  )}
                  <div className="flex items-center space-x-2 mt-1">
                    <span className={`px-2 py-0.5 rounded text-xs font-medium ${priorityColor[p.priority] || ""}`}>
                      {p.priority}
                    </span>
                    <span className="text-xs text-obsidian-400">{p.policy_type}</span>
                    {p.max_cost && <span className="text-xs">Max: ${p.max_cost}</span>}
                    {p.min_trust_score && <span className="text-xs">Trust &ge; {p.min_trust_score}</span>}
                    {p.allowed_regions.length > 0 && (
                      <span className="text-xs">Regions: {p.allowed_regions.join(", ")}</span>
                    )}
                  </div>
                </div>
              </div>
              <div className="flex items-center space-x-3">
                <span
                  className={`px-2 py-0.5 rounded text-xs ${
                    p.enabled ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-600"
                  }`}
                >
                  {p.enabled ? "Active" : "Disabled"}
                </span>
                <button
                  onClick={() => handleDelete(p.id)}
                  className="text-xs text-red-500 hover:text-red-700"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-12 text-center text-obsidian-500">
          No policies defined. Create your first routing policy above.
        </div>
      )}
    </div>
  );
}
