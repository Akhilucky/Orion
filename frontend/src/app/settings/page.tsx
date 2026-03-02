"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Settings,
  Download,
  Upload,
  Stethoscope,
  Rocket,
  Code2,
  RefreshCw,
  CheckCircle2,
  XCircle,
  Copy,
  Check,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { api } from "@/lib/api";

const container = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
};
const item = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35 } },
};

export default function SettingsPage() {
  const [diagnostics, setDiagnostics] = useState<any>(null);
  const [quickstart, setQuickstart] = useState<any>(null);
  const [configYaml, setConfigYaml] = useState<string>("");
  const [loading, setLoading] = useState<Record<string, boolean>>({});
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    Promise.allSettled([
      api.getDiagnostics(),
      api.getQuickStart(),
      api.exportConfig(),
    ]).then(([d, q, c]) => {
      if (d.status === "fulfilled") setDiagnostics(d.value);
      if (q.status === "fulfilled") setQuickstart(q.value);
      if (c.status === "fulfilled") setConfigYaml(typeof c.value === "string" ? c.value : JSON.stringify(c.value, null, 2));
    });
  }, []);

  const refreshDiagnostics = async () => {
    setLoading((l) => ({ ...l, diag: true }));
    try {
      const d = await api.getDiagnostics();
      setDiagnostics(d);
    } finally {
      setLoading((l) => ({ ...l, diag: false }));
    }
  };

  const handleExport = async () => {
    setLoading((l) => ({ ...l, export: true }));
    try {
      const c = await api.exportConfig();
      setConfigYaml(typeof c === "string" ? c : JSON.stringify(c, null, 2));
    } finally {
      setLoading((l) => ({ ...l, export: false }));
    }
  };

  const handleImport = async () => {
    if (!configYaml.trim()) return;
    setLoading((l) => ({ ...l, import: true }));
    try {
      await api.importConfig({ config: JSON.parse(configYaml) });
      alert("Configuration imported successfully!");
    } catch (e: any) {
      alert(`Import failed: ${e.message}`);
    } finally {
      setLoading((l) => ({ ...l, import: false }));
    }
  };

  const copyConfig = () => {
    navigator.clipboard.writeText(configYaml);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      <Tabs defaultValue="diagnostics">
        <motion.div variants={item}>
          <TabsList className="bg-secondary/30 border border-border/50">
            <TabsTrigger value="diagnostics" className="gap-2 text-xs">
              <Stethoscope className="w-3 h-3" /> Diagnostics
            </TabsTrigger>
            <TabsTrigger value="config" className="gap-2 text-xs">
              <Code2 className="w-3 h-3" /> Configuration
            </TabsTrigger>
            <TabsTrigger value="quickstart" className="gap-2 text-xs">
              <Rocket className="w-3 h-3" /> Quick Start
            </TabsTrigger>
          </TabsList>
        </motion.div>

        {/* Diagnostics tab */}
        <TabsContent value="diagnostics" className="mt-4 space-y-4">
          <motion.div variants={item}>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-foreground">System Diagnostics</h2>
              <Button variant="outline" size="sm" onClick={refreshDiagnostics} disabled={loading.diag} className="gap-2">
                <RefreshCw className={`w-3.5 h-3.5 ${loading.diag ? "animate-spin" : ""}`} /> Refresh
              </Button>
            </div>
          </motion.div>

          {diagnostics ? (
            <>
              {/* Health checks */}
              <motion.div variants={item}>
                <Card className="glass">
                  <CardHeader className="pb-3">
                    <CardTitle className="text-base">Health Checks</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {diagnostics.checks ? Object.entries(diagnostics.checks).map(([key, val]: [string, any]) => (
                        <div key={key} className="flex items-center justify-between p-3 rounded-lg bg-secondary/30">
                          <div className="flex items-center gap-2">
                            {val === true || val === "ok" || val === "connected" ? (
                              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                            ) : (
                              <XCircle className="w-4 h-4 text-red-400" />
                            )}
                            <span className="text-sm text-foreground capitalize">{key.replace(/_/g, " ")}</span>
                          </div>
                          <Badge variant={val === true || val === "ok" || val === "connected" ? "success" : "destructive"} className="text-[10px]">
                            {String(val)}
                          </Badge>
                        </div>
                      )) : (
                        <p className="text-sm text-muted-foreground col-span-2 text-center py-4">No checks available</p>
                      )}
                    </div>
                  </CardContent>
                </Card>
              </motion.div>

              {/* Counts */}
              <motion.div variants={item}>
                <Card className="glass">
                  <CardHeader className="pb-3">
                    <CardTitle className="text-base">Resource Counts</CardTitle>
                  </CardHeader>
                  <CardContent>
                    {diagnostics.counts ? (
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                        {Object.entries(diagnostics.counts).map(([key, val]: [string, any]) => (
                          <div key={key} className="p-3 rounded-lg bg-secondary/30">
                            <p className="text-[10px] text-muted-foreground uppercase tracking-wider">{key.replace(/_/g, " ")}</p>
                            <p className="text-lg font-bold text-foreground mt-0.5">{val}</p>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-sm text-muted-foreground text-center py-4">No count data</p>
                    )}
                  </CardContent>
                </Card>
              </motion.div>

              {/* Raw diagnostics */}
              <motion.div variants={item}>
                <details>
                  <summary className="text-xs text-muted-foreground cursor-pointer hover:text-foreground mb-2">
                    Raw Diagnostics JSON
                  </summary>
                  <pre className="text-xs font-mono text-muted-foreground p-4 rounded-lg bg-secondary/30 overflow-auto max-h-64">
                    {JSON.stringify(diagnostics, null, 2)}
                  </pre>
                </details>
              </motion.div>
            </>
          ) : (
            <motion.div variants={item}>
              <Card className="glass">
                <CardContent className="flex flex-col items-center justify-center py-16">
                  <Stethoscope className="w-10 h-10 text-muted-foreground/30 mb-4" />
                  <p className="text-sm text-muted-foreground">Loading diagnostics...</p>
                </CardContent>
              </Card>
            </motion.div>
          )}
        </TabsContent>

        {/* Config tab */}
        <TabsContent value="config" className="mt-4 space-y-4">
          <motion.div variants={item}>
            <Card className="glass">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">System Configuration</CardTitle>
                  <div className="flex items-center gap-2">
                    <Button variant="ghost" size="icon" className="h-7 w-7" onClick={copyConfig}>
                      {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    </Button>
                    <Button variant="outline" size="sm" onClick={handleExport} disabled={loading.export} className="gap-2">
                      <Download className="w-3.5 h-3.5" /> Export
                    </Button>
                    <Button size="sm" onClick={handleImport} disabled={loading.import} className="gap-2">
                      <Upload className="w-3.5 h-3.5" /> Import
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <textarea
                  value={configYaml}
                  onChange={(e) => setConfigYaml(e.target.value)}
                  className="w-full bg-secondary/30 border border-border/50 rounded-lg p-4 text-xs font-mono text-foreground placeholder:text-muted-foreground resize-none h-80 focus:outline-none focus:ring-1 focus:ring-primary/50"
                  placeholder="# System configuration will appear here after export..."
                />
              </CardContent>
            </Card>
          </motion.div>
        </TabsContent>

        {/* Quick Start tab */}
        <TabsContent value="quickstart" className="mt-4 space-y-4">
          <motion.div variants={item}>
            <Card className="glass overflow-hidden">
              <div className="absolute inset-0 bg-gradient-to-br from-violet-500/5 via-transparent to-cyan-500/5" />
              <CardHeader className="relative pb-3">
                <CardTitle className="text-base flex items-center gap-2">
                  <Rocket className="w-4 h-4 text-primary" /> Quick Start Guide
                </CardTitle>
              </CardHeader>
              <CardContent className="relative">
                {quickstart ? (
                  <div className="prose prose-invert prose-sm max-w-none">
                    {typeof quickstart === "string" ? (
                      <div className="whitespace-pre-wrap text-sm text-muted-foreground">{quickstart}</div>
                    ) : quickstart.steps ? (
                      <div className="space-y-4">
                        {quickstart.steps.map((step: any, i: number) => (
                          <motion.div
                            key={i}
                            initial={{ opacity: 0, x: -8 }}
                            animate={{ opacity: 1, x: 0 }}
                            transition={{ delay: i * 0.1 }}
                            className="flex gap-4 p-4 rounded-lg bg-secondary/30"
                          >
                            <div className="flex-shrink-0 w-7 h-7 rounded-full bg-primary/20 text-primary text-xs font-bold flex items-center justify-center">
                              {i + 1}
                            </div>
                            <div>
                              <p className="text-sm font-medium text-foreground">{step.title}</p>
                              <p className="text-xs text-muted-foreground mt-1">{step.description}</p>
                              {step.command && (
                                <code className="block mt-2 text-[11px] font-mono text-primary bg-secondary/50 rounded px-2 py-1">
                                  {step.command}
                                </code>
                              )}
                            </div>
                          </motion.div>
                        ))}
                      </div>
                    ) : (
                      <pre className="text-xs font-mono text-muted-foreground overflow-auto max-h-64 p-3 rounded-lg bg-secondary/30">
                        {JSON.stringify(quickstart, null, 2)}
                      </pre>
                    )}
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground text-center py-12">Loading quick start guide...</p>
                )}
              </CardContent>
            </Card>
          </motion.div>
        </TabsContent>
      </Tabs>
    </motion.div>
  );
}
