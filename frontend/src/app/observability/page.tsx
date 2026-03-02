"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  BarChart3,
  DollarSign,
  Clock,
  AlertTriangle,
  TrendingUp,
  Activity,
  Cpu,
  Zap,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { api } from "@/lib/api";

const container = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
};
const item = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35 } },
};

export default function ObservabilityPage() {
  const [dashboard, setDashboard] = useState<any>(null);
  const [costData, setCostData] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);

  useEffect(() => {
    Promise.allSettled([
      api.getDashboard(),
      api.getCostAnalytics(),
      api.getLatencyDistribution(),
    ]).then(([d, c, e]) => {
      if (d.status === "fulfilled") setDashboard(d.value);
      if (c.status === "fulfilled") setCostData(c.value);
      if (e.status === "fulfilled") setEvents(Array.isArray(e.value) ? e.value : []);
    });
  }, []);

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Top metrics */}
      <motion.div variants={item} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          icon={<Activity className="w-4 h-4" />}
          label="Total Events"
          value={dashboard?.total_events?.toString() || "0"}
          color="text-blue-400"
        />
        <StatCard
          icon={<DollarSign className="w-4 h-4" />}
          label="Total Cost"
          value={costData?.total_cost ? `$${costData.total_cost.toFixed(4)}` : "$0.00"}
          color="text-emerald-400"
        />
        <StatCard
          icon={<Clock className="w-4 h-4" />}
          label="Avg Latency"
          value={dashboard?.avg_latency ? `${dashboard.avg_latency.toFixed(0)}ms` : "—"}
          color="text-amber-400"
        />
        <StatCard
          icon={<AlertTriangle className="w-4 h-4" />}
          label="Failure Rate"
          value={dashboard?.failure_rate ? `${(dashboard.failure_rate * 100).toFixed(1)}%` : "0%"}
          color="text-red-400"
        />
      </motion.div>

      {/* Cost breakdown & MCP usage */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Cost by MCP */}
        <motion.div variants={item}>
          <Card className="glass">
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2">
                <DollarSign className="w-4 h-4 text-emerald-400" /> Cost Breakdown
              </CardTitle>
            </CardHeader>
            <CardContent>
              {costData?.by_mcp && Object.keys(costData.by_mcp).length > 0 ? (
                <div className="space-y-3">
                  {Object.entries(costData.by_mcp).map(([name, cost]: [string, any]) => {
                    const maxCost = Math.max(...Object.values(costData.by_mcp).map((v: any) => v));
                    const pct = maxCost > 0 ? (cost / maxCost) * 100 : 0;
                    return (
                      <div key={name} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-foreground font-mono">{name}</span>
                          <span className="text-muted-foreground">${Number(cost).toFixed(4)}</span>
                        </div>
                        <div className="h-1.5 rounded-full bg-secondary/50 overflow-hidden">
                          <motion.div
                            className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-cyan-500"
                            initial={{ width: 0 }}
                            animate={{ width: `${pct}%` }}
                            transition={{ duration: 0.8, delay: 0.2 }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground text-center py-8">No cost data available</p>
              )}
            </CardContent>
          </Card>
        </motion.div>

        {/* Latency distribution */}
        <motion.div variants={item}>
          <Card className="glass">
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2">
                <Clock className="w-4 h-4 text-amber-400" /> Performance Overview
              </CardTitle>
            </CardHeader>
            <CardContent>
              {dashboard ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <MiniMetric label="P50 Latency" value={dashboard.p50_latency ? `${dashboard.p50_latency.toFixed(0)}ms` : "—"} />
                    <MiniMetric label="P99 Latency" value={dashboard.p99_latency ? `${dashboard.p99_latency.toFixed(0)}ms` : "—"} />
                    <MiniMetric label="Success Rate" value={dashboard.success_rate ? `${(dashboard.success_rate * 100).toFixed(1)}%` : "—"} />
                    <MiniMetric label="Total Tokens" value={dashboard.total_tokens?.toLocaleString() || "0"} />
                  </div>
                  {/* Throughput indicator */}
                  <div className="p-3 rounded-lg bg-secondary/30">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs text-muted-foreground">System Health</span>
                      <Badge variant={dashboard.failure_rate < 0.05 ? "success" : dashboard.failure_rate < 0.15 ? "warning" : "destructive"}>
                        {dashboard.failure_rate < 0.05 ? "Healthy" : dashboard.failure_rate < 0.15 ? "Degraded" : "Critical"}
                      </Badge>
                    </div>
                    <Progress
                      value={Math.max(0, (1 - (dashboard.failure_rate || 0)) * 100)}
                      className="h-2"
                    />
                  </div>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground text-center py-8">Loading performance data...</p>
              )}
            </CardContent>
          </Card>
        </motion.div>
      </div>

      {/* Event log */}
      <motion.div variants={item}>
        <Card className="glass">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-blue-400" /> Recent Events
              </CardTitle>
              <Badge variant="outline" className="text-[10px]">{events.length} events</Badge>
            </div>
          </CardHeader>
          <CardContent>
            {events.length > 0 ? (
              <div className="space-y-2 max-h-80 overflow-y-auto custom-scrollbar">
                {events.map((evt: any, i: number) => (
                  <motion.div
                    key={evt.id || i}
                    initial={{ opacity: 0, x: -8 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.03 }}
                    className="flex items-center justify-between p-2.5 rounded-lg bg-secondary/20 hover:bg-secondary/40 transition-colors text-xs"
                  >
                    <div className="flex items-center gap-3">
                      <div className={`w-1.5 h-1.5 rounded-full ${evt.event_type === "error" ? "bg-red-400" : evt.event_type === "route" ? "bg-blue-400" : "bg-emerald-400"}`} />
                      <span className="font-mono text-foreground">{evt.event_type}</span>
                      <span className="text-muted-foreground truncate max-w-[200px]">{evt.mcp_name}</span>
                    </div>
                    <div className="flex items-center gap-4">
                      {evt.latency_ms && (
                        <span className="text-muted-foreground">{evt.latency_ms.toFixed(0)}ms</span>
                      )}
                      {evt.cost && (
                        <span className="text-muted-foreground">${evt.cost.toFixed(4)}</span>
                      )}
                      <span className="text-muted-foreground/60">{evt.created_at?.slice(0, 19)}</span>
                    </div>
                  </motion.div>
                ))}
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center py-12">
                <Cpu className="w-8 h-8 text-muted-foreground/40 mb-3" />
                <p className="text-sm text-muted-foreground">No observability events recorded yet</p>
              </div>
            )}
          </CardContent>
        </Card>
      </motion.div>
    </motion.div>
  );
}

function StatCard({ icon, label, value, color }: { icon: React.ReactNode; label: string; value: string; color: string }) {
  return (
    <Card className="glass glass-hover">
      <CardContent className="p-5">
        <div className={`mb-3 ${color}`}>{icon}</div>
        <p className="text-2xl font-bold text-foreground">{value}</p>
        <p className="text-xs text-muted-foreground mt-1">{label}</p>
      </CardContent>
    </Card>
  );
}

function MiniMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="p-2.5 rounded-lg bg-secondary/30">
      <p className="text-[10px] text-muted-foreground uppercase tracking-wider">{label}</p>
      <p className="text-sm font-semibold text-foreground mt-0.5">{value}</p>
    </div>
  );
}
