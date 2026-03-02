"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Play,
  Loader2,
  ToggleLeft,
  ToggleRight,
  ArrowLeftRight,
  Terminal,
  Sparkles,
  Copy,
  Check,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { api } from "@/lib/api";

export default function PlaygroundPage() {
  const [query, setQuery] = useState("");
  const [context, setContext] = useState("general");
  const [dryRun, setDryRun] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [compareResult, setCompareResult] = useState<any>(null);
  const [compareIds, setCompareIds] = useState({ a: "", b: "" });
  const [copied, setCopied] = useState(false);
  const [tab, setTab] = useState("route");

  const handleRoute = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setResult(null);
    try {
      if (dryRun) {
        const r = await api.dryRun({ mcp_id: "", query, context });
        setResult(r);
      } else {
        const r = await api.playground({ query, context });
        setResult(r);
      }
    } catch (e: any) {
      setResult({ error: e.message });
    } finally {
      setLoading(false);
    }
  };

  const handleCompare = async () => {
    if (!compareIds.a || !compareIds.b || !query.trim()) return;
    setLoading(true);
    try {
      const r = await api.compareMCPs({ mcp_ids: [compareIds.a, compareIds.b], query });
      setCompareResult(r);
    } catch (e: any) {
      setCompareResult({ error: e.message });
    } finally {
      setLoading(false);
    }
  };

  const copyResult = () => {
    navigator.clipboard.writeText(JSON.stringify(result, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="space-y-6"
    >
      {/* Query Input */}
      <Card className="glass overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-r from-violet-500/5 via-transparent to-cyan-500/5" />
        <CardContent className="relative p-6 space-y-4">
          <div className="flex items-center gap-3">
            <Terminal className="w-5 h-5 text-primary" />
            <h2 className="text-sm font-semibold text-foreground">Query Builder</h2>
          </div>
          <div className="flex gap-3">
            <div className="flex-1">
              <textarea
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Enter your query to route through the MCP network..."
                className="w-full bg-secondary/40 border border-border/50 rounded-lg p-3 text-sm text-foreground placeholder:text-muted-foreground resize-none h-24 focus:outline-none focus:ring-1 focus:ring-primary/50"
              />
            </div>
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <label className="text-xs text-muted-foreground">Context</label>
                <select
                  value={context}
                  onChange={(e) => setContext(e.target.value)}
                  className="bg-secondary/40 border border-border/50 rounded-md px-2 py-1 text-xs text-foreground focus:outline-none"
                >
                  <option value="general">General</option>
                  <option value="code-generation">Code Generation</option>
                  <option value="data-analysis">Data Analysis</option>
                  <option value="research">Research</option>
                  <option value="creative">Creative</option>
                </select>
              </div>
              <button
                onClick={() => setDryRun(!dryRun)}
                className="flex items-center gap-2 text-xs"
              >
                {dryRun ? (
                  <ToggleRight className="w-5 h-5 text-primary" />
                ) : (
                  <ToggleLeft className="w-5 h-5 text-muted-foreground" />
                )}
                <span className={dryRun ? "text-primary" : "text-muted-foreground"}>
                  Dry Run
                </span>
              </button>
              {dryRun && (
                <Badge variant="warning" className="text-[10px]">
                  No side effects
                </Badge>
              )}
            </div>
            <Button onClick={handleRoute} disabled={loading || !query.trim()} className="gap-2">
              {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              {dryRun ? "Simulate" : "Route Query"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Tabs: Results / Compare */}
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-secondary/30 border border-border/50">
          <TabsTrigger value="route" className="gap-2 text-xs">
            <Sparkles className="w-3 h-3" /> Route Result
          </TabsTrigger>
          <TabsTrigger value="compare" className="gap-2 text-xs">
            <ArrowLeftRight className="w-3 h-3" /> Compare MCPs
          </TabsTrigger>
        </TabsList>

        <TabsContent value="route" className="mt-4">
          <AnimatePresence mode="wait">
            {result && (
              <motion.div
                key="result"
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -12 }}
              >
                <Card className="glass">
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between">
                      <CardTitle className="text-base">
                        {result.error ? "Error" : "Routing Result"}
                      </CardTitle>
                      {!result.error && (
                        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={copyResult}>
                          {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                        </Button>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent>
                    {result.error ? (
                      <p className="text-sm text-destructive">{result.error}</p>
                    ) : (
                      <div className="space-y-4">
                        {/* Selected MCP */}
                        {result.selected_mcp && (
                          <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                            <div className="flex items-center justify-between">
                              <div>
                                <p className="text-sm font-medium text-foreground">
                                  Selected: {result.selected_mcp.display_name || result.selected_mcp.name}
                                </p>
                                <p className="text-xs text-muted-foreground mt-0.5">
                                  Score: {result.selected_mcp.final_score?.toFixed(4)} · Trust: {(result.selected_mcp.trust_score * 100).toFixed(0)}%
                                </p>
                              </div>
                              <Badge variant="success">Best Match</Badge>
                            </div>
                          </div>
                        )}
                        {/* Candidates */}
                        {result.candidates && result.candidates.length > 0 && (
                          <div>
                            <p className="text-xs text-muted-foreground mb-2">All Candidates</p>
                            <div className="space-y-2">
                              {result.candidates.map((c: any, i: number) => (
                                <div key={i} className="flex items-center justify-between p-2 rounded bg-secondary/30 text-xs">
                                  <span className="text-foreground font-mono">{c.name || c.display_name}</span>
                                  <span className="text-muted-foreground">{c.final_score?.toFixed(4)}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                        {/* Raw JSON */}
                        <details className="text-xs">
                          <summary className="text-muted-foreground cursor-pointer hover:text-foreground">
                            Raw Response
                          </summary>
                          <pre className="mt-2 p-3 rounded-lg bg-secondary/30 overflow-auto max-h-64 font-mono text-[11px] text-muted-foreground">
                            {JSON.stringify(result, null, 2)}
                          </pre>
                        </details>
                      </div>
                    )}
                  </CardContent>
                </Card>
              </motion.div>
            )}
          </AnimatePresence>

          {!result && !loading && (
            <Card className="glass">
              <CardContent className="flex flex-col items-center justify-center py-16">
                <div className="w-12 h-12 rounded-full bg-secondary/50 flex items-center justify-center mb-4">
                  <Terminal className="w-5 h-5 text-muted-foreground" />
                </div>
                <p className="text-sm text-muted-foreground">Enter a query and click Route to see results</p>
                <p className="text-xs text-muted-foreground/60 mt-1">Toggle Dry Run to simulate without side effects</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        <TabsContent value="compare" className="mt-4 space-y-4">
          <Card className="glass">
            <CardContent className="p-5 space-y-4">
              <p className="text-xs text-muted-foreground">
                Compare two MCP servers head-to-head for a specific query
              </p>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-xs text-muted-foreground mb-1.5 block">MCP ID (A)</label>
                  <Input
                    placeholder="Enter MCP server ID"
                    value={compareIds.a}
                    onChange={(e) => setCompareIds({ ...compareIds, a: e.target.value })}
                  />
                </div>
                <div>
                  <label className="text-xs text-muted-foreground mb-1.5 block">MCP ID (B)</label>
                  <Input
                    placeholder="Enter MCP server ID"
                    value={compareIds.b}
                    onChange={(e) => setCompareIds({ ...compareIds, b: e.target.value })}
                  />
                </div>
              </div>
              <Button
                onClick={handleCompare}
                disabled={loading || !compareIds.a || !compareIds.b || !query.trim()}
                className="gap-2"
                size="sm"
              >
                <ArrowLeftRight className="w-3.5 h-3.5" /> Compare
              </Button>
            </CardContent>
          </Card>

          {compareResult && (
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
              <Card className="glass">
                <CardContent className="p-5">
                  {compareResult.error ? (
                    <p className="text-sm text-destructive">{compareResult.error}</p>
                  ) : (
                    <pre className="text-xs font-mono text-muted-foreground overflow-auto max-h-80">
                      {JSON.stringify(compareResult, null, 2)}
                    </pre>
                  )}
                </CardContent>
              </Card>
            </motion.div>
          )}
        </TabsContent>
      </Tabs>
    </motion.div>
  );
}
