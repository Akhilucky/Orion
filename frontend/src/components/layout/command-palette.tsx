"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import { motion, AnimatePresence } from "framer-motion";
import {
  LayoutDashboard,
  Server,
  Play,
  Eye,
  Shield,
  Brain,
  Network,
  Zap,
  Sparkles,
  Settings,
  Search,
} from "lucide-react";

const routes = [
  { name: "Dashboard", href: "/", icon: LayoutDashboard, description: "System overview and metrics" },
  { name: "MCP Registry", href: "/registry", icon: Server, description: "Manage MCP servers" },
  { name: "Playground", href: "/playground", icon: Play, description: "Test queries interactively" },
  { name: "Observability", href: "/observability", icon: Eye, description: "Metrics, costs, and latency" },
  { name: "Guardrails", href: "/guardrails", icon: Shield, description: "Safety controls and limits" },
  { name: "Gateway", href: "/gateway", icon: Brain, description: "AI model management" },
  { name: "Ontology", href: "/ontology", icon: Network, description: "Knowledge graph explorer" },
  { name: "Policies", href: "/policies", icon: Zap, description: "Routing constraints" },
  { name: "Decisions", href: "/decisions", icon: Sparkles, description: "Routing decision history" },
  { name: "Settings", href: "/settings", icon: Settings, description: "Configuration and DX tools" },
];

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const router = useRouter();

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, []);

  const onSelect = useCallback(
    (href: string) => {
      setOpen(false);
      router.push(href);
    },
    [router]
  );

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm"
            onClick={() => setOpen(false)}
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: -20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: -20 }}
            transition={{ duration: 0.15, ease: "easeOut" }}
            className="fixed left-1/2 top-[20%] z-50 -translate-x-1/2 w-full max-w-lg"
          >
            <Command className="rounded-xl border border-border bg-card shadow-2xl overflow-hidden">
              <div className="flex items-center border-b border-border px-4">
                <Search className="w-4 h-4 text-muted-foreground mr-3 shrink-0" />
                <Command.Input
                  placeholder="Search pages, actions, MCPs..."
                  className="flex h-12 w-full bg-transparent text-sm text-foreground outline-none placeholder:text-muted-foreground"
                  autoFocus
                />
                <kbd className="ml-2 pointer-events-none inline-flex h-5 select-none items-center gap-1 rounded border border-border bg-muted px-1.5 font-mono text-[10px] font-medium text-muted-foreground">
                  ESC
                </kbd>
              </div>
              <Command.List className="max-h-72 overflow-y-auto p-2">
                <Command.Empty className="py-6 text-center text-sm text-muted-foreground">
                  No results found.
                </Command.Empty>
                <Command.Group heading="Pages" className="px-2 py-1.5 text-xs font-medium text-muted-foreground">
                  {routes.map((route) => {
                    const Icon = route.icon;
                    return (
                      <Command.Item
                        key={route.href}
                        value={route.name + " " + route.description}
                        onSelect={() => onSelect(route.href)}
                        className="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm cursor-pointer transition-colors text-foreground data-[selected=true]:bg-accent"
                      >
                        <Icon className="w-4 h-4 text-muted-foreground" />
                        <div className="flex flex-col">
                          <span className="font-medium">{route.name}</span>
                          <span className="text-xs text-muted-foreground">{route.description}</span>
                        </div>
                      </Command.Item>
                    );
                  })}
                </Command.Group>
              </Command.List>
            </Command>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
