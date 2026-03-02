"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  Server,
  Zap,
  Shield,
  TrendingUp,
  Clock,
  DollarSign,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  ArrowUpRight,
  Sparkles,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { api, type HealthResponse, type MCPListResponse } from "@/lib/api";

const container = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
};
const item = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0, transition: { duration: 0.4, ease: [0.22, 1, 0.36, 1] as const } },
};

function AnimatedNumber({ value, suffix = "" }: { value: number; suffix?: string }) {
  const [display, setDisplay] = useState(0);
  useEffect(() => {
    let start = 0;
    const end = value;
    const duration = 1200;
    const startTime = performance.now();
    const step = (now: number) => {
      const progress = Math.min((now - startTime) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(Math.round(start + (end - start) * eased));
      if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }, [value]);
  return <>{display}{suffix}</>;
}

export default function DashboardPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [mcps, setMcps] = useState<MCPListResponse | null>(null);
  const [decisions, setDecisions] = useState<Record<string, unknown>[]>([]);
  const [diagnostics, setDiagnostics] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.allSettled([
      api.health(),
      api.listMCPs(),
      api.getDecisions(5),
      api.getDiagnostics(),
    ]).then(([h, m, d, diag]) => {
      if (h.status === "fulfilled") setHealth(h.value);
      if (m.status === "fulfilled") setMcps(m.value);
      if (d.status === "fulfilled") setDecisions(d.value);
      if (diag.status === "fulfilled") setDiagnostics(diag.value);
    }).catch((e) => setError(e.message));
  }, []);

  const counts = (diagnostics as any)?.counts || {};

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Hero metrics row */}
      <motion.div variants={item} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          icon={<Activity className="w-4 h-4" />}
          label="System Status"
          value={health?.status || "checking..."}
          isStatus
          status={health?.status === "healthy" ? "healthy" : "degraded"}
        />
        <MetricCard
          icon={<Server className="w-4 h-4" />}
          label="MCP Servers"
          value={mcps?.total?.toString() || "0"}
          subtitle={`${counts.active_mcps || 0} active · ${counts.sandboxed_mcps || 0} sandboxed`}
        />
        <MetricCard
          icon={<Shield className="w-4 h-4" />}
          label="Guardrails Active"
          value={counts.guardrails?.toString() || "0"}
          subtitle="Safety controls enforced"
        />
        <MetricCard
          icon={<Sparkles className="w-4 h-4" />}
          label="Routing Decisions"
          value={counts.observability_events?.toString() || "0"}
          subtitle={`${decisions.length} recent`}
        />
      </motion.div>

      {/* System health banner */}
      <motion.div variants={item}>
        <Card className="glass overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-r from-violet-500/5 via-transparent to-blue-500/5" />
          <CardContent className="relative p-6">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <div className={`w-3 h-3 rounded-full ${health?.status === "healthy" ? "bg-emerald-400 animate-pulse-glow" : "bg-amber-400"}`} />
                <div>
                  <h3 className="text-sm font-medium text-foreground">
                    {health?.status === "healthy"
                      ? "All systems operational"
                      : "Connecting to backend..."}
                  </h3>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Database: {health?.database || "—"} · Version: {health?.version || "—"} · Env: {health?.environment || "—"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <Badge variant={health?.database === "connected" ? "success" : "warning"}>
                  {health?.database === "connected" ? "DB Connected" : "DB Pending"}
                </Badge>
                {counts.ai_models > 0 && (
                  <Badge variant="info">{counts.ai_models} AI Models</Badge>
                )}
              </div>
            </div>
          </CardContent>
        </Card>
      </motion.div>

      {/* Two column layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* MCP Server List */}
        <motion.div variants={item} className="lg:col-span-2">
          <Card className="glass">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">MCP Servers</CardTitle>
                <a href="/registry" className="text-xs text-primary hover:underline flex items-center gap-1">
                  View all <ArrowUpRight className="w-3 h-3" />
                </a>
              </div>
            </CardHeader>
            <CardContent>
              {mcps && mcps.items.length > 0 ? (
                <div className="space-y-3">
                  {mcps.items.slice(0, 5).map((mcp, i) => (
                    <motion.div
                      key={mcp.id}
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.08 }}
                      className="flex items-center justify-between p-3 rounded-lg bg-secondary/30 hover:bg-secondary/50 transition-colors group"
                    >
                      <div className="flex items-center gap-3">
                        <div className={`w-2 h-2 rounded-full ${mcp.status === "active" ? "bg-emerald-400" : "bg-amber-400"}`} />
                        <div>
                          <p className="text-sm font-medium text-foreground">{mcp.display_name}</p>
                          <p className="text-xs text-muted-foreground">{mcp.capabilities.slice(0, 3).join(", ")}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-4">
                        <div className="text-right">
                          <div className="flex items-center gap-1.5">
                            <Progress value={mcp.trust_score * 100} className="w-16 h-1.5" />
                            <span className="text-xs text-muted-foreground w-8">{(mcp.trust_score * 100).toFixed(0)}%</span>
                          </div>
                        </div>
                        <div className="text-xs text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity">
                          ${mcp.cost_per_call.toFixed(4)}
                        </div>
                      </div>
                    </motion.div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No MCP servers registered yet" />
              )}
            </CardContent>
          </Card>
        </motion.div>

        {/* Recent Decisions */}
        <motion.div variants={item}>
          <Card className="glass">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">Recent Decisions</CardTitle>
                <a href="/decisions" className="text-xs text-primary hover:underline flex items-center gap-1">
                  View all <ArrowUpRight className="w-3 h-3" />
                </a>
              </div>
            </CardHeader>
            <CardContent>
              {decisions.length > 0 ? (
                <div className="space-y-3">
                  {decisions.map((d: any, i: number) => (
                    <motion.div
                      key={d.id}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: i * 0.1 }}
                      className="p-3 rounded-lg bg-secondary/30"
                    >
                      <p className="text-sm text-foreground line-clamp-1">{d.query}</p>
                      <div className="flex items-center justify-between mt-2">
                        <span className="text-xs text-muted-foreground font-mono">
                          {d.final_score?.toFixed(3)}
                        </span>
                        <Badge variant={d.outcome === "success" ? "success" : d.outcome === "pending" ? "warning" : "destructive"}>
                          {d.outcome}
                        </Badge>
                      </div>
                    </motion.div>
                  ))}
                </div>
              ) : (
                <EmptyState message="No routing decisions yet" />
              )}
            </CardContent>
          </Card>
        </motion.div>
      </div>

      {/* Quick stats bar */}
      <motion.div variants={item} className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <MiniStat icon={<TrendingUp className="w-3.5 h-3.5" />} label="Ontology Nodes" value={counts.ontology_nodes || 0} />
        <MiniStat icon={<Clock className="w-3.5 h-3.5" />} label="Feedback Records" value={counts.feedback_records || 0} />
        <MiniStat icon={<DollarSign className="w-3.5 h-3.5" />} label="Ontology Edges" value={counts.ontology_edges || 0} />
        <MiniStat icon={<Zap className="w-3.5 h-3.5" />} label="Events Tracked" value={counts.observability_events || 0} />
      </motion.div>

      {error && (
        <motion.div variants={item} className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
          {error}
        </motion.div>
      )}
    </motion.div>
  );
}

function MetricCard({
  icon,
  label,
  value,
  subtitle,
  isStatus,
  status,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  subtitle?: string;
  isStatus?: boolean;
  status?: string;
}) {
  return (
    <Card className="glass glass-hover cursor-default">
      <CardContent className="p-5">
        <div className="flex items-center justify-between mb-3">
          <span className="text-muted-foreground">{icon}</span>
          {isStatus && (
            <div className={`w-2 h-2 rounded-full ${status === "healthy" ? "bg-emerald-400 animate-pulse" : "bg-amber-400"}`} />
          )}
        </div>
        <p className="text-2xl font-bold text-foreground capitalize">{value}</p>
        <p className="text-xs text-muted-foreground mt-1">{subtitle || label}</p>
      </CardContent>
    </Card>
  );
}

function MiniStat({ icon, label, value }: { icon: React.ReactNode; label: string; value: number }) {
  return (
    <div className="flex items-center gap-3 p-3 rounded-lg bg-secondary/20 border border-border/50">
      <div className="text-muted-foreground">{icon}</div>
      <div>
        <p className="text-lg font-semibold text-foreground"><AnimatedNumber value={value} /></p>
        <p className="text-[10px] text-muted-foreground uppercase tracking-wider">{label}</p>
      </div>
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-8 text-center">
      <div className="w-10 h-10 rounded-full bg-secondary/50 flex items-center justify-center mb-3">
        <Server className="w-4 h-4 text-muted-foreground" />
      </div>
      <p className="text-sm text-muted-foreground">{message}</p>
    </div>
  );
}
