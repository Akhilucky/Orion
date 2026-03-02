"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  GitCommitHorizontal,
  CheckCircle2,
  XCircle,
  Clock,
  AlertTriangle,
  Ban,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";

interface Decision {
  id: string;
  query: string;
  mcp_server_id: string;
  final_score: number;
  outcome: string;
  created_at: string;
}

const stagger = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.04 } },
};
const fadeUp = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0, transition: { duration: 0.3 } },
};

const outcomeConfig: Record<string, { icon: React.ReactNode; variant: any }> = {
  success: { icon: <CheckCircle2 className="w-3.5 h-3.5" />, variant: "success" },
  failure: { icon: <XCircle className="w-3.5 h-3.5" />, variant: "destructive" },
  pending: { icon: <Clock className="w-3.5 h-3.5" />, variant: "warning" },
  timeout: { icon: <AlertTriangle className="w-3.5 h-3.5" />, variant: "warning" },
  rejected: { icon: <Ban className="w-3.5 h-3.5" />, variant: "destructive" },
};

export default function DecisionsPage() {
  const [decisions, setDecisions] = useState<Decision[]>([]);

  useEffect(() => {
    api.getDecisions(50).then((data) => setDecisions(data as unknown as Decision[])).catch(console.error);
  }, []);

  // Group by outcome for summary
  const counts = decisions.reduce((acc, d) => {
    acc[d.outcome] = (acc[d.outcome] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="space-y-6">
      {/* Summary badges */}
      {decisions.length > 0 && (
        <motion.div variants={fadeUp} className="flex items-center gap-3 flex-wrap">
          <span className="text-xs text-muted-foreground">{decisions.length} total decisions</span>
          {Object.entries(counts).map(([outcome, count]) => {
            const cfg = outcomeConfig[outcome] || outcomeConfig.pending;
            return (
              <Badge key={outcome} variant={cfg.variant} className="text-[10px] gap-1">
                {cfg.icon} {outcome}: {count}
              </Badge>
            );
          })}
        </motion.div>
      )}

      {/* Decision list */}
      {decisions.length > 0 ? (
        <motion.div variants={stagger} className="space-y-2">
          {decisions.map((d, i) => {
            const cfg = outcomeConfig[d.outcome] || outcomeConfig.pending;
            return (
              <motion.div key={d.id} variants={fadeUp}>
                <Card className="glass glass-hover">
                  <CardContent className="p-4">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3 flex-1 min-w-0">
                        <div className="flex-shrink-0">{cfg.icon}</div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm text-foreground truncate">{d.query}</p>
                          <div className="flex items-center gap-3 mt-1 text-xs text-muted-foreground">
                            <span className="font-mono">{d.id.slice(0, 8)}</span>
                            <span>{d.created_at ? new Date(d.created_at).toLocaleString() : "—"}</span>
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-4 ml-4 flex-shrink-0">
                        <div className="text-right">
                          <p className="text-sm font-mono text-foreground">{d.final_score?.toFixed(4)}</p>
                          <p className="text-[10px] text-muted-foreground">score</p>
                        </div>
                        <Badge variant={cfg.variant} className="text-[10px] min-w-[70px] justify-center">
                          {d.outcome}
                        </Badge>
                      </div>
                    </div>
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
              <GitCommitHorizontal className="w-10 h-10 text-muted-foreground/30 mb-4" />
              <p className="text-sm text-muted-foreground">No routing decisions recorded yet</p>
              <p className="text-xs text-muted-foreground/60 mt-1">Route queries through the playground to see decisions appear here</p>
            </CardContent>
          </Card>
        </motion.div>
      )}
    </motion.div>
  );
}
