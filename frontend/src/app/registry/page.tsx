"use client";

import { useEffect, useState } from "react";
import { api, type MCPServer, type MCPListResponse } from "@/lib/api";

export default function RegistryPage() {
  const [mcps, setMcps] = useState<MCPListResponse | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(false);

  const loadMCPs = async () => {
    try {
      const data = await api.listMCPs();
      setMcps(data);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => { loadMCPs(); }, []);

  const handleRegister = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setLoading(true);
    const form = new FormData(e.currentTarget);

    try {
      await api.registerMCP({
        name: form.get("name") as string,
        display_name: form.get("display_name") as string,
        description: form.get("description") as string,
        version: form.get("version") as string,
        endpoint_url: form.get("endpoint_url") as string,
        capabilities: (form.get("capabilities") as string).split(",").map((s) => s.trim()).filter(Boolean),
        capabilities_description: form.get("capabilities_description") as string || undefined,
        trust_score: parseFloat(form.get("trust_score") as string) || 0.5,
        cost_per_call: parseFloat(form.get("cost_per_call") as string) || 0,
        tags: (form.get("tags") as string).split(",").map((s) => s.trim()).filter(Boolean),
      } as any);
      setShowForm(false);
      loadMCPs();
    } catch (e: any) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this MCP server?")) return;
    await api.deleteMCP(id);
    loadMCPs();
  };

  const handleReindex = async () => {
    const result = await api.reindexEmbeddings();
    alert(`Reindexed ${result.reindexed} MCP servers`);
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold text-obsidian-950">MCP Registry</h1>
          <p className="text-obsidian-600 mt-1">
            Manage registered MCP servers and their capability profiles
          </p>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={handleReindex}
            className="px-4 py-2 text-sm border border-obsidian-300 rounded-lg hover:bg-obsidian-50 transition"
          >
            Reindex Embeddings
          </button>
          <button
            onClick={() => setShowForm(!showForm)}
            className="px-4 py-2 text-sm bg-obsidian-600 text-white rounded-lg hover:bg-obsidian-700 transition"
          >
            {showForm ? "Cancel" : "+ Register MCP"}
          </button>
        </div>
      </div>

      {showForm && (
        <form onSubmit={handleRegister} className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-6 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <Input name="name" label="Name (unique slug)" required />
            <Input name="display_name" label="Display Name" required />
            <Input name="description" label="Description" required className="col-span-2" />
            <Input name="version" label="Version" placeholder="1.0.0" required />
            <Input name="endpoint_url" label="Endpoint URL" placeholder="https://..." required />
            <Input name="capabilities" label="Capabilities (comma-separated)" placeholder="code-gen, search" />
            <Input name="capabilities_description" label="Capability Description" />
            <Input name="trust_score" label="Trust Score (0-1)" placeholder="0.5" type="number" />
            <Input name="cost_per_call" label="Cost per Call ($)" placeholder="0.001" type="number" />
            <Input name="tags" label="Tags (comma-separated)" placeholder="ai, coding" />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-2 bg-obsidian-600 text-white rounded-lg hover:bg-obsidian-700 disabled:opacity-50 transition"
          >
            {loading ? "Registering..." : "Register MCP Server"}
          </button>
        </form>
      )}

      {mcps && mcps.items.length > 0 ? (
        <div className="grid gap-4">
          {mcps.items.map((mcp) => (
            <div
              key={mcp.id}
              className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-6"
            >
              <div className="flex justify-between items-start">
                <div>
                  <h3 className="text-lg font-semibold text-obsidian-900">
                    {mcp.display_name}
                  </h3>
                  <p className="text-sm text-obsidian-500">{mcp.name} v{mcp.version}</p>
                  <p className="text-sm text-obsidian-700 mt-2">{mcp.description}</p>
                  <div className="flex flex-wrap gap-2 mt-3">
                    {mcp.capabilities.map((cap) => (
                      <span
                        key={cap}
                        className="px-2 py-0.5 bg-obsidian-100 text-obsidian-700 rounded text-xs"
                      >
                        {cap}
                      </span>
                    ))}
                  </div>
                  {mcp.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {mcp.tags.map((tag) => (
                        <span key={tag} className="text-xs text-obsidian-400">
                          #{tag}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                <div className="text-right space-y-1">
                  <span
                    className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium ${
                      mcp.status === "active"
                        ? "bg-green-100 text-green-800"
                        : "bg-yellow-100 text-yellow-800"
                    }`}
                  >
                    {mcp.status}
                  </span>
                  <p className="text-sm">Trust: {(mcp.trust_score * 100).toFixed(0)}%</p>
                  <p className="text-sm">Cost: ${mcp.cost_per_call.toFixed(4)}</p>
                  <p className="text-xs text-obsidian-500">
                    {mcp.total_calls} calls | {(mcp.success_rate * 100).toFixed(1)}% success
                  </p>
                  <button
                    onClick={() => handleDelete(mcp.id)}
                    className="text-xs text-red-500 hover:text-red-700 mt-2"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-obsidian-100 p-12 text-center text-obsidian-500">
          No MCP servers registered. Click "Register MCP" to add your first server.
        </div>
      )}
    </div>
  );
}

function Input({
  name,
  label,
  className = "",
  ...props
}: {
  name: string;
  label: string;
  className?: string;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div className={className}>
      <label htmlFor={name} className="block text-sm font-medium text-obsidian-700 mb-1">
        {label}
      </label>
      <input
        id={name}
        name={name}
        className="w-full px-3 py-2 border border-obsidian-200 rounded-lg text-sm focus:ring-2 focus:ring-obsidian-400 focus:border-transparent outline-none"
        {...props}
      />
    </div>
  );
}
