"use client";

import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Plus,
  RefreshCw,
  Trash2,
  Globe,
  Tag,
  Zap,
  ChevronDown,
  ChevronUp,
  Server,
  ExternalLink,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { api, type MCPServer, type MCPListResponse } from "@/lib/api";

const stagger = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.07 } },
};
const fadeUp = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35 } },
};

export default function RegistryPage() {
  const [mcps, setMcps] = useState<MCPListResponse | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const loadMCPs = async () => {
    try {
      const data = await api.listMCPs();
      setMcps(data);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadMCPs();
  }, []);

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
        capabilities_description: (form.get("capabilities_description") as string) || undefined,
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
    <motion.div variants={stagger} initial="hidden" animate="show" className="space-y-6">
      {/* Actions */}
      <motion.div variants={fadeUp} className="flex items-center gap-3">
        <Button variant="outline" size="sm" onClick={handleReindex} className="gap-2">
          <RefreshCw className="w-3.5 h-3.5" /> Reindex Embeddings
        </Button>
        <Button size="sm" onClick={() => setShowForm(!showForm)} className="gap-2">
          <Plus className="w-3.5 h-3.5" /> {showForm ? "Cancel" : "Register MCP"}
        </Button>
      </motion.div>

      {/* Register form */}
      <AnimatePresence>
        {showForm && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <Card className="glass">
              <CardHeader>
                <CardTitle className="text-base">Register New MCP Server</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleRegister} className="space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <FormField name="name" label="Name (unique slug)" required />
                    <FormField name="display_name" label="Display Name" required />
                    <div className="md:col-span-2">
                      <FormField name="description" label="Description" required />
                    </div>
                    <FormField name="version" label="Version" placeholder="1.0.0" required />
                    <FormField name="endpoint_url" label="Endpoint URL" placeholder="https://..." required />
                    <FormField name="capabilities" label="Capabilities (comma-sep)" placeholder="code-gen, search" />
                    <FormField name="capabilities_description" label="Capability Description" />
                    <FormField name="trust_score" label="Trust Score (0-1)" placeholder="0.5" type="number" />
                    <FormField name="cost_per_call" label="Cost per Call ($)" placeholder="0.001" type="number" />
                    <FormField name="tags" label="Tags (comma-sep)" placeholder="ai, coding" />
                  </div>
                  <Button type="submit" disabled={loading}>
                    {loading ? "Registering..." : "Register Server"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Counts bar */}
      {mcps && (
        <motion.div variants={fadeUp} className="flex items-center gap-4 text-sm text-muted-foreground">
          <span>{mcps.total} servers registered</span>
          <span className="w-px h-4 bg-border" />
          <span>{mcps.items.filter((m) => m.status === "active").length} active</span>
        </motion.div>
      )}

      {/* Server cards */}
      {mcps && mcps.items.length > 0 ? (
        <motion.div variants={stagger} className="grid gap-4">
          {mcps.items.map((mcp, i) => {
            const isExpanded = expandedId === mcp.id;
            return (
              <motion.div key={mcp.id} variants={fadeUp}>
                <Card className="glass glass-hover group">
                  <CardContent className="p-5">
                    <div className="flex items-start justify-between">
                      <div className="flex items-start gap-4 flex-1 min-w-0">
                        {/* Status dot */}
                        <div className="mt-1.5 flex-shrink-0">
                          <div className={`w-2.5 h-2.5 rounded-full ${mcp.status === "active" ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.5)]" : "bg-amber-400"}`} />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <h3 className="text-sm font-semibold text-foreground truncate">{mcp.display_name}</h3>
                            <Badge variant="outline" className="text-[10px]">v{mcp.version}</Badge>
                            <Badge variant={mcp.status === "active" ? "success" : "warning"} className="text-[10px]">
                              {mcp.status}
                            </Badge>
                          </div>
                          <p className="text-xs text-muted-foreground mt-0.5 font-mono">{mcp.name}</p>
                          <p className="text-sm text-muted-foreground mt-1.5 line-clamp-1">{mcp.description}</p>
                          {/* Capabilities */}
                          <div className="flex flex-wrap gap-1.5 mt-3">
                            {mcp.capabilities.map((cap) => (
                              <Badge key={cap} variant="secondary" className="text-[10px] font-mono">
                                <Zap className="w-2.5 h-2.5 mr-1" />{cap}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      </div>
                      {/* Right side stats */}
                      <div className="flex items-center gap-6 ml-4 flex-shrink-0">
                        <div className="text-right space-y-1.5">
                          <div className="flex items-center gap-2 justify-end">
                            <span className="text-xs text-muted-foreground">Trust</span>
                            <Progress value={mcp.trust_score * 100} className="w-16 h-1.5" />
                            <span className="text-xs font-mono text-foreground w-8">{(mcp.trust_score * 100).toFixed(0)}%</span>
                          </div>
                          <p className="text-xs text-muted-foreground">
                            ${mcp.cost_per_call.toFixed(4)}/call · {mcp.total_calls} calls · {(mcp.success_rate * 100).toFixed(1)}%
                          </p>
                        </div>
                        <div className="flex items-center gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7"
                            onClick={() => setExpandedId(isExpanded ? null : mcp.id)}
                          >
                            {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7 text-destructive hover:text-destructive"
                            onClick={() => handleDelete(mcp.id)}
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </Button>
                        </div>
                      </div>
                    </div>

                    {/* Expandable details */}
                    <AnimatePresence>
                      {isExpanded && (
                        <motion.div
                          initial={{ opacity: 0, height: 0 }}
                          animate={{ opacity: 1, height: "auto" }}
                          exit={{ opacity: 0, height: 0 }}
                          className="overflow-hidden"
                        >
                          <div className="mt-4 pt-4 border-t border-border/50 grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                            <div>
                              <span className="text-muted-foreground">Endpoint</span>
                              <p className="font-mono text-foreground mt-0.5 flex items-center gap-1">
                                <Globe className="w-3 h-3" />
                                <span className="truncate">{mcp.endpoint_url}</span>
                              </p>
                            </div>
                            <div>
                              <span className="text-muted-foreground">Avg Latency</span>
                              <p className="font-mono text-foreground mt-0.5">{mcp.avg_latency_ms}ms</p>
                            </div>
                            <div>
                              <span className="text-muted-foreground">Success Rate</span>
                              <p className="font-mono text-foreground mt-0.5">{(mcp.success_rate * 100).toFixed(2)}%</p>
                            </div>
                            <div>
                              <span className="text-muted-foreground">Tags</span>
                              <div className="flex flex-wrap gap-1 mt-0.5">
                                {mcp.tags.length > 0 ? mcp.tags.map((t) => (
                                  <span key={t} className="text-primary"># {t}</span>
                                )) : <span className="text-muted-foreground italic">none</span>}
                              </div>
                            </div>
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </CardContent>
                </Card>
              </motion.div>
            );
          })}
        </motion.div>
      ) : (
        <motion.div variants={fadeUp}>
          <Card className="glass">
            <CardContent className="flex flex-col items-center justify-center py-16">
              <div className="w-12 h-12 rounded-full bg-secondary/50 flex items-center justify-center mb-4">
                <Server className="w-5 h-5 text-muted-foreground" />
              </div>
              <p className="text-sm text-muted-foreground">No MCP servers registered yet</p>
              <Button size="sm" className="mt-4 gap-2" onClick={() => setShowForm(true)}>
                <Plus className="w-3.5 h-3.5" /> Register Your First MCP
              </Button>
            </CardContent>
          </Card>
        </motion.div>
      )}
    </motion.div>
  );
}

function FormField({
  name,
  label,
  ...props
}: {
  name: string;
  label: string;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div>
      <label htmlFor={name} className="block text-xs font-medium text-muted-foreground mb-1.5">
        {label}
      </label>
      <Input id={name} name={name} {...props} />
    </div>
  );
}
