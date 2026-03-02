"use client";

import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Shield,
  ShieldAlert,
  ShieldCheck,
  ShieldOff,
  Plus,
  Trash2,
  Power,
  PowerOff,
  AlertTriangle,
  Settings2,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";

const container = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
};
const item = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35 } },
};

export default function GuardrailsPage() {
  const [guardrails, setGuardrails] = useState<any[]>([]);
  const [violations, setViolations] = useState<any[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    try {
      const [g, v] = await Promise.all([
        api.listGuardrails(),
        api.getViolations(10),
      ]);
      setGuardrails(g);
      setViolations(v);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => { load(); }, []);

  const handleCreate = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setLoading(true);
    const fd = new FormData(e.currentTarget);
    try {
      await api.createGuardrail({
        name: fd.get("name") as string,
        guardrail_type: fd.get("type") as string,
        config: JSON.parse((fd.get("config") as string) || "{}"),
        severity: fd.get("severity") as string || "medium",
        enabled: true,
      });
      setShowCreate(false);
      load();
    } catch (e: any) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this guardrail?")) return;
    await api.deleteGuardrail(id);
    load();
  };

  const handleKillSwitch = async (mcpId: string, activate: boolean) => {
    try {
      if (activate) {
        await api.activateKillSwitch({ mcp_id: mcpId, reason: "Manual activation from dashboard" });
      } else {
        await api.deactivateKillSwitch(mcpId);
      }
      load();
    } catch (e: any) {
      alert(e.message);
    }
  };

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Header actions */}
      <motion.div variants={item} className="flex items-center gap-3">
        <Button size="sm" onClick={() => setShowCreate(!showCreate)} className="gap-2">
          <Plus className="w-3.5 h-3.5" /> {showCreate ? "Cancel" : "New Guardrail"}
        </Button>
      </motion.div>

      {/* Create form */}
      <AnimatePresence>
        {showCreate && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <Card className="glass">
              <CardHeader>
                <CardTitle className="text-base">Create Guardrail</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleCreate} className="space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div>
                      <label className="text-xs text-muted-foreground mb-1.5 block">Name</label>
                      <Input name="name" required placeholder="e.g. rate-limit-global" />
                    </div>
                    <div>
                      <label className="text-xs text-muted-foreground mb-1.5 block">Type</label>
                      <select
                        name="type"
                        className="w-full bg-secondary/40 border border-border/50 rounded-md px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-primary/50"
                      >
                        <option value="rate_limit">Rate Limit</option>
                        <option value="cost_limit">Cost Limit</option>
                        <option value="content_filter">Content Filter</option>
                        <option value="token_limit">Token Limit</option>
                        <option value="custom">Custom</option>
                      </select>
                    </div>
                    <div>
                      <label className="text-xs text-muted-foreground mb-1.5 block">Severity</label>
                      <select
                        name="severity"
                        className="w-full bg-secondary/40 border border-border/50 rounded-md px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-primary/50"
                      >
                        <option value="low">Low</option>
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                        <option value="critical">Critical</option>
                      </select>
                    </div>
                  </div>
                  <div>
                    <label className="text-xs text-muted-foreground mb-1.5 block">Config (JSON)</label>
                    <textarea
                      name="config"
                      placeholder='{"max_requests": 100, "window_seconds": 60}'
                      className="w-full bg-secondary/40 border border-border/50 rounded-lg p-3 text-sm text-foreground placeholder:text-muted-foreground font-mono resize-none h-20 focus:outline-none focus:ring-1 focus:ring-primary/50"
                    />
                  </div>
                  <Button type="submit" disabled={loading} size="sm">
                    {loading ? "Creating..." : "Create Guardrail"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Guardrails grid */}
      <motion.div variants={item}>
        {guardrails.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {guardrails.map((g: any, i: number) => (
              <motion.div
                key={g.id}
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: i * 0.05 }}
              >
                <Card className="glass glass-hover">
                  <CardContent className="p-5">
                    <div className="flex items-start justify-between">
                      <div className="flex items-start gap-3">
                        <div className={`mt-0.5 ${g.enabled ? "text-emerald-400" : "text-muted-foreground"}`}>
                          {g.enabled ? <ShieldCheck className="w-5 h-5" /> : <ShieldOff className="w-5 h-5" />}
                        </div>
                        <div>
                          <h3 className="text-sm font-semibold text-foreground">{g.name}</h3>
                          <div className="flex items-center gap-2 mt-1">
                            <Badge variant="outline" className="text-[10px]">{g.guardrail_type}</Badge>
                            <Badge
                              variant={g.severity === "critical" ? "destructive" : g.severity === "high" ? "warning" : "secondary"}
                              className="text-[10px]"
                            >
                              {g.severity}
                            </Badge>
                            <Badge variant={g.enabled ? "success" : "secondary"} className="text-[10px]">
                              {g.enabled ? "Enabled" : "Disabled"}
                            </Badge>
                          </div>
                          {g.config && (
                            <pre className="text-[10px] font-mono text-muted-foreground mt-2 p-2 rounded bg-secondary/30 max-w-xs overflow-auto">
                              {JSON.stringify(g.config, null, 1)}
                            </pre>
                          )}
                        </div>
                      </div>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-destructive" onClick={() => handleDelete(g.id)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            ))}
          </div>
        ) : (
          <Card className="glass">
            <CardContent className="flex flex-col items-center justify-center py-16">
              <Shield className="w-10 h-10 text-muted-foreground/30 mb-4" />
              <p className="text-sm text-muted-foreground">No guardrails configured</p>
              <Button size="sm" className="mt-4 gap-2" onClick={() => setShowCreate(true)}>
                <Plus className="w-3.5 h-3.5" /> Create your first guardrail
              </Button>
            </CardContent>
          </Card>
        )}
      </motion.div>

      {/* Kill Switch Section */}
      <motion.div variants={item}>
        <Card className="glass border-red-500/20">
          <CardHeader className="pb-3">
            <CardTitle className="text-base flex items-center gap-2 text-red-400">
              <Power className="w-4 h-4" /> Kill Switch
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground mb-4">
              Emergency kill switch to immediately disable an MCP server. Enter the MCP server ID below.
            </p>
            <KillSwitchToggle onActivate={handleKillSwitch} />
          </CardContent>
        </Card>
      </motion.div>

      {/* Violations log */}
      <motion.div variants={item}>
        <Card className="glass">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-400" /> Violations
              </CardTitle>
              <Badge variant="outline" className="text-[10px]">{violations.length}</Badge>
            </div>
          </CardHeader>
          <CardContent>
            {violations.length > 0 ? (
              <div className="space-y-2 max-h-64 overflow-y-auto custom-scrollbar">
                {violations.map((v: any, i: number) => (
                  <div key={v.id || i} className="flex items-center justify-between p-2.5 rounded-lg bg-secondary/20 text-xs">
                    <div className="flex items-center gap-3">
                      <div className={`w-1.5 h-1.5 rounded-full ${v.severity === "critical" ? "bg-red-400" : v.severity === "high" ? "bg-amber-400" : "bg-blue-400"}`} />
                      <span className="text-foreground">{v.guardrail_name}</span>
                      <span className="text-muted-foreground truncate max-w-[200px]">{v.message}</span>
                    </div>
                    <Badge variant={v.severity === "critical" ? "destructive" : "warning"} className="text-[10px]">
                      {v.severity}
                    </Badge>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground text-center py-8">No violations recorded</p>
            )}
          </CardContent>
        </Card>
      </motion.div>
    </motion.div>
  );
}

function KillSwitchToggle({ onActivate }: { onActivate: (id: string, activate: boolean) => void }) {
  const [mcpId, setMcpId] = useState("");
  return (
    <div className="flex items-center gap-3">
      <Input
        placeholder="MCP Server ID"
        value={mcpId}
        onChange={(e) => setMcpId(e.target.value)}
        className="max-w-xs"
      />
      <Button
        variant="destructive"
        size="sm"
        onClick={() => mcpId && onActivate(mcpId, true)}
        disabled={!mcpId}
        className="gap-2"
      >
        <Power className="w-3.5 h-3.5" /> Activate
      </Button>
      <Button
        variant="outline"
        size="sm"
        onClick={() => mcpId && onActivate(mcpId, false)}
        disabled={!mcpId}
        className="gap-2"
      >
        <PowerOff className="w-3.5 h-3.5" /> Deactivate
      </Button>
    </div>
  );
}
