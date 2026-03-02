"use client";

import { usePathname } from "next/navigation";
import { Search } from "lucide-react";

const pageTitles: Record<string, { title: string; description: string }> = {
  "/": { title: "Dashboard", description: "System overview and real-time metrics" },
  "/registry": { title: "MCP Registry", description: "Manage and monitor MCP servers" },
  "/playground": { title: "Playground", description: "Test queries and simulate routing" },
  "/observability": { title: "Observability", description: "Costs, latency, and failure analytics" },
  "/guardrails": { title: "Guardrails", description: "Safety controls, rate limits, and kill switches" },
  "/gateway": { title: "AI Gateway", description: "Model registry and intelligent selection" },
  "/ontology": { title: "Ontology", description: "Knowledge graph and domain mapping" },
  "/policies": { title: "Policies", description: "Routing constraints and enforcement rules" },
  "/decisions": { title: "Decisions", description: "Routing decision history and traces" },
  "/settings": { title: "Settings", description: "Configuration, DX tools, and diagnostics" },
};

export function TopBar() {
  const pathname = usePathname();
  const page = pageTitles[pathname ?? "/"] || { title: "Obsidian", description: "" };

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between h-16 px-6 border-b border-border bg-background/80 backdrop-blur-md">
      <div>
        <h1 className="text-lg font-semibold text-foreground">{page.title}</h1>
        <p className="text-xs text-muted-foreground">{page.description}</p>
      </div>
      <button
        onClick={() => {
          // Trigger cmd+k
          document.dispatchEvent(new KeyboardEvent("keydown", { key: "k", metaKey: true }));
        }}
        className="flex items-center gap-2 h-9 px-3 rounded-lg border border-border bg-muted/50 text-sm text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
      >
        <Search className="w-3.5 h-3.5" />
        <span className="hidden sm:inline">Search...</span>
        <kbd className="hidden sm:inline-flex h-5 items-center gap-1 rounded border border-border bg-background px-1 font-mono text-[10px] text-muted-foreground">
          ⌘K
        </kbd>
      </button>
    </header>
  );
}
