"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Cpu,
  Gauge,
  ArrowRightLeft,
  TrendingUp,
  Zap,
  Server,
  RefreshCw,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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

export default function GatewayPage() {
  const [models, setModels] = useState<any[]>([]);
  const [benchmarks, setBenchmarks] = useState<any>(null);
  const [fallbacks, setFallbacks] = useState<any>(null);

  useEffect(() => {
    Promise.allSettled([
      api.listModels(),
      api.getBenchmarkReport(),
    ]).then(([m, b]) => {
      if (m.status === "fulfilled") setModels(m.value);
      if (b.status === "fulfilled") setBenchmarks(b.value);
    });
  }, []);

  // Load fallback chains when models are available
  useEffect(() => {
    if (models.length > 0) {
      const name = models[0].name || models[0].model_name;
      if (name) {
        api.getFallbackChain(name).then(setFallbacks).catch(() => {});
      }
    }
  }, [models]);

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Models grid */}
      <motion.div variants={item}>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-foreground">AI Models</h2>
          <Badge variant="outline" className="text-[10px]">{models.length} models</Badge>
        </div>
        {models.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {models.map((model: any, i: number) => (
              <motion.div
                key={model.id || i}
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: i * 0.05 }}
              >
                <Card className="glass glass-hover">
                  <CardContent className="p-5">
                    <div className="flex items-start justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <Cpu className="w-4 h-4 text-primary" />
                        <h3 className="text-sm font-semibold text-foreground">{model.name || model.model_name}</h3>
                      </div>
                      <Badge variant={model.status === "active" ? "success" : "secondary"} className="text-[10px]">
                        {model.status || "unknown"}
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground line-clamp-2 mb-3">{model.description || model.provider}</p>
                    <div className="space-y-2">
                      {model.latency_ms != null && (
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-muted-foreground">Latency</span>
                          <span className="text-foreground font-mono">{model.latency_ms}ms</span>
                        </div>
                      )}
                      {model.cost_per_1k_tokens != null && (
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-muted-foreground">Cost/1k tokens</span>
                          <span className="text-foreground font-mono">${model.cost_per_1k_tokens}</span>
                        </div>
                      )}
                      {model.quality_score != null && (
                        <div className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="text-muted-foreground">Quality</span>
                            <span className="text-foreground font-mono">{(model.quality_score * 100).toFixed(0)}%</span>
                          </div>
                          <Progress value={model.quality_score * 100} className="h-1" />
                        </div>
                      )}
                    </div>
                    {model.capabilities && (
                      <div className="flex flex-wrap gap-1 mt-3">
                        {(Array.isArray(model.capabilities) ? model.capabilities : []).slice(0, 4).map((c: string) => (
                          <Badge key={c} variant="secondary" className="text-[9px]">{c}</Badge>
                        ))}
                      </div>
                    )}
                  </CardContent>
                </Card>
              </motion.div>
            ))}
          </div>
        ) : (
          <Card className="glass">
            <CardContent className="flex flex-col items-center justify-center py-16">
              <Cpu className="w-10 h-10 text-muted-foreground/30 mb-4" />
              <p className="text-sm text-muted-foreground">No AI models registered in the gateway</p>
            </CardContent>
          </Card>
        )}
      </motion.div>

      {/* Benchmark & Fallback */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Benchmarks */}
        <motion.div variants={item}>
          <Card className="glass">
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2">
                <Gauge className="w-4 h-4 text-blue-400" /> Benchmark Report
              </CardTitle>
            </CardHeader>
            <CardContent>
              {benchmarks && typeof benchmarks === "object" && Object.keys(benchmarks).length > 0 ? (
                <pre className="text-xs font-mono text-muted-foreground overflow-auto max-h-64 p-3 rounded-lg bg-secondary/30">
                  {JSON.stringify(benchmarks, null, 2)}
                </pre>
              ) : (
                <p className="text-sm text-muted-foreground text-center py-8">No benchmark data available</p>
              )}
            </CardContent>
          </Card>
        </motion.div>

        {/* Fallback chains */}
        <motion.div variants={item}>
          <Card className="glass">
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2">
                <ArrowRightLeft className="w-4 h-4 text-amber-400" /> Fallback Chains
              </CardTitle>
            </CardHeader>
            <CardContent>
              {fallbacks && Array.isArray(fallbacks) && fallbacks.length > 0 ? (
                <div className="space-y-3">
                  {fallbacks.map((chain: any, i: number) => (
                    <div key={i} className="p-3 rounded-lg bg-secondary/30">
                      <p className="text-xs font-medium text-foreground mb-1">{chain.name || `Chain ${i + 1}`}</p>
                      <div className="flex items-center gap-1.5 flex-wrap">
                        {(chain.models || chain.chain || []).map((m: string, j: number) => (
                          <span key={j} className="flex items-center gap-1 text-[10px]">
                            <Badge variant="outline" className="text-[10px]">{m}</Badge>
                            {j < (chain.models || chain.chain || []).length - 1 && (
                              <ArrowRightLeft className="w-2.5 h-2.5 text-muted-foreground" />
                            )}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground text-center py-8">No fallback chains configured</p>
              )}
            </CardContent>
          </Card>
        </motion.div>
      </div>
    </motion.div>
  );
}
