"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Network,
  GitBranch,
  Search,
  CircleDot,
  ArrowRight,
  Layers,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

const container = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
};
const item = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35 } },
};

export default function OntologyPage() {
  const [domains, setDomains] = useState<any[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any>(null);
  const [graphData, setGraphData] = useState<any>(null);

  useEffect(() => {
    api.getOntologyStats().then((data) => {
      setGraphData(data);
      // Derive domains from stats if available
      if (data && Array.isArray((data as any).domains)) {
        setDomains((data as any).domains);
      }
    }).catch(() => {});
  }, []);

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    try {
      const r = await api.findToolsForDomain(searchQuery);
      setSearchResults(r);
    } catch (e: any) {
      setSearchResults({ error: e.message });
    }
  };

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Domain search */}
      <motion.div variants={item}>
        <Card className="glass overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-r from-purple-500/5 via-transparent to-pink-500/5" />
          <CardContent className="relative p-6">
            <div className="flex items-center gap-3 mb-4">
              <Network className="w-5 h-5 text-primary" />
              <h2 className="text-sm font-semibold text-foreground">Domain Tool Finder</h2>
            </div>
            <div className="flex gap-3">
              <Input
                placeholder="Search by domain or capability..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                className="flex-1"
              />
              <Button onClick={handleSearch} className="gap-2">
                <Search className="w-3.5 h-3.5" /> Search
              </Button>
            </div>
          </CardContent>
        </Card>
      </motion.div>

      {/* Search results */}
      {searchResults && (
        <motion.div variants={item}>
          <Card className="glass">
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Search Results</CardTitle>
            </CardHeader>
            <CardContent>
              {searchResults.error ? (
                <p className="text-sm text-destructive">{searchResults.error}</p>
              ) : (
                <pre className="text-xs font-mono text-muted-foreground overflow-auto max-h-64 p-3 rounded-lg bg-secondary/30">
                  {JSON.stringify(searchResults, null, 2)}
                </pre>
              )}
            </CardContent>
          </Card>
        </motion.div>
      )}

      {/* Knowledge graph visualization placeholder */}
      <motion.div variants={item}>
        <Card className="glass">
          <CardHeader className="pb-3">
            <CardTitle className="text-base flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-cyan-400" /> Knowledge Graph
            </CardTitle>
          </CardHeader>
          <CardContent>
            {graphData && typeof graphData === "object" ? (
              <div className="space-y-4">
                {/* Node/edge summary */}
                <div className="grid grid-cols-2 gap-4">
                  <div className="p-3 rounded-lg bg-secondary/30">
                    <p className="text-[10px] text-muted-foreground uppercase tracking-wider">Nodes</p>
                    <p className="text-xl font-bold text-foreground mt-0.5">
                      {graphData.nodes?.length || graphData.node_count || 0}
                    </p>
                  </div>
                  <div className="p-3 rounded-lg bg-secondary/30">
                    <p className="text-[10px] text-muted-foreground uppercase tracking-wider">Edges</p>
                    <p className="text-xl font-bold text-foreground mt-0.5">
                      {graphData.edges?.length || graphData.edge_count || 0}
                    </p>
                  </div>
                </div>

                {/* Visual graph representation */}
                <div className="relative bg-secondary/20 rounded-lg p-6 min-h-[200px] flex items-center justify-center">
                  {graphData.nodes && graphData.nodes.length > 0 ? (
                    <div className="flex flex-wrap gap-3 justify-center">
                      {(graphData.nodes || []).slice(0, 20).map((node: any, i: number) => (
                        <motion.div
                          key={node.id || i}
                          initial={{ opacity: 0, scale: 0 }}
                          animate={{ opacity: 1, scale: 1 }}
                          transition={{ delay: i * 0.04, type: "spring", damping: 15 }}
                          className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-primary/10 border border-primary/20 text-xs text-foreground"
                        >
                          <CircleDot className="w-3 h-3 text-primary" />
                          {node.name || node.label || `Node ${i}`}
                        </motion.div>
                      ))}
                    </div>
                  ) : (
                    <div className="text-center">
                      <Layers className="w-8 h-8 text-muted-foreground/40 mx-auto mb-2" />
                      <p className="text-xs text-muted-foreground">Graph visualization — add ontology data to populate</p>
                    </div>
                  )}
                </div>

                {/* Edges list */}
                {graphData.edges && graphData.edges.length > 0 && (
                  <div className="space-y-1.5 max-h-48 overflow-y-auto custom-scrollbar">
                    {graphData.edges.slice(0, 15).map((edge: any, i: number) => (
                      <div key={i} className="flex items-center gap-2 text-xs p-2 rounded bg-secondary/20">
                        <span className="text-foreground font-mono">{edge.source || edge.from}</span>
                        <ArrowRight className="w-3 h-3 text-muted-foreground flex-shrink-0" />
                        <span className="text-foreground font-mono">{edge.target || edge.to}</span>
                        {edge.relation && (
                          <Badge variant="outline" className="text-[9px] ml-auto">{edge.relation}</Badge>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center py-12">
                <Network className="w-10 h-10 text-muted-foreground/30 mb-3" />
                <p className="text-sm text-muted-foreground">Knowledge graph is empty</p>
                <p className="text-xs text-muted-foreground/60 mt-1">Register MCPs and build ontology relationships</p>
              </div>
            )}
          </CardContent>
        </Card>
      </motion.div>

      {/* Domains */}
      <motion.div variants={item}>
        <Card className="glass">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base flex items-center gap-2">
                <Layers className="w-4 h-4 text-purple-400" /> Domains
              </CardTitle>
              <Badge variant="outline" className="text-[10px]">{domains.length}</Badge>
            </div>
          </CardHeader>
          <CardContent>
            {domains.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {domains.map((d: any, i: number) => (
                  <motion.div
                    key={d.id || i}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.04 }}
                    className="p-3 rounded-lg bg-secondary/30 hover:bg-secondary/50 transition-colors"
                  >
                    <p className="text-sm font-medium text-foreground">{d.name}</p>
                    {d.description && (
                      <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{d.description}</p>
                    )}
                    {d.tool_count != null && (
                      <p className="text-[10px] text-muted-foreground mt-2">{d.tool_count} tools</p>
                    )}
                  </motion.div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground text-center py-8">No domains defined yet</p>
            )}
          </CardContent>
        </Card>
      </motion.div>
    </motion.div>
  );
}
