"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  LayoutDashboard,
  Server,
  Zap,
  Eye,
  Shield,
  Brain,
  Network,
  Play,
  Settings,
  ChevronLeft,
  ChevronRight,
  Search,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useSidebar } from "@/components/layout/sidebar-context";
import { Tooltip, TooltipContent, TooltipTrigger, TooltipProvider } from "@/components/ui/tooltip";

const navItems = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard, color: "text-violet-400" },
  { href: "/registry", label: "Registry", icon: Server, color: "text-blue-400" },
  { href: "/playground", label: "Playground", icon: Play, color: "text-emerald-400" },
  { href: "/observability", label: "Observability", icon: Eye, color: "text-amber-400" },
  { href: "/guardrails", label: "Guardrails", icon: Shield, color: "text-rose-400" },
  { href: "/gateway", label: "Gateway", icon: Brain, color: "text-cyan-400" },
  { href: "/ontology", label: "Ontology", icon: Network, color: "text-purple-400" },
  { href: "/policies", label: "Policies", icon: Zap, color: "text-orange-400" },
  { href: "/decisions", label: "Decisions", icon: Sparkles, color: "text-pink-400" },
  { href: "/settings", label: "Settings", icon: Settings, color: "text-gray-400" },
];

export function Sidebar() {
  const pathname = usePathname();
  const { collapsed, toggle } = useSidebar();

  return (
    <TooltipProvider delayDuration={0}>
      <motion.aside
        initial={false}
        animate={{ width: collapsed ? 72 : 240 }}
        transition={{ duration: 0.2, ease: "easeInOut" }}
        className="fixed top-0 left-0 z-40 h-screen flex flex-col border-r border-border bg-sidebar"
      >
        {/* Logo area */}
        <div className="flex items-center h-16 px-4 border-b border-border">
          <Link href="/" className="flex items-center space-x-3 overflow-hidden">
            <div className="relative flex-shrink-0 w-9 h-9 rounded-xl bg-gradient-to-br from-violet-500 to-blue-600 flex items-center justify-center shadow-lg glow-sm">
              <span className="text-white font-black text-base">O</span>
              <div className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 bg-emerald-400 rounded-full border-2 border-sidebar animate-pulse" />
            </div>
            {!collapsed && (
              <motion.div
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -10 }}
                className="flex flex-col"
              >
                <span className="text-base font-bold text-foreground tracking-tight">Obsidian</span>
                <span className="text-[10px] text-muted-foreground -mt-0.5">AI Control Plane</span>
              </motion.div>
            )}
          </Link>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            const Icon = item.icon;

            const link = (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "group flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 relative",
                  isActive
                    ? "bg-primary/10 text-foreground"
                    : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-foreground"
                )}
              >
                {isActive && (
                  <motion.div
                    layoutId="sidebar-active"
                    className="absolute left-0 w-1 h-6 rounded-r-full bg-primary"
                    transition={{ type: "spring", stiffness: 300, damping: 30 }}
                  />
                )}
                <Icon
                  className={cn(
                    "w-5 h-5 flex-shrink-0 transition-colors",
                    isActive ? item.color : "text-sidebar-foreground group-hover:" + item.color.replace("text-", "text-")
                  )}
                />
                {!collapsed && (
                  <motion.span
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: 0.05 }}
                  >
                    {item.label}
                  </motion.span>
                )}
              </Link>
            );

            if (collapsed) {
              return (
                <Tooltip key={item.href}>
                  <TooltipTrigger asChild>{link}</TooltipTrigger>
                  <TooltipContent side="right">{item.label}</TooltipContent>
                </Tooltip>
              );
            }

            return link;
          })}
        </nav>

        {/* Collapse button */}
        <div className="p-3 border-t border-border">
          <button
            onClick={toggle}
            className="flex items-center justify-center w-full h-9 rounded-lg text-muted-foreground hover:text-foreground hover:bg-sidebar-accent transition-colors"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>
      </motion.aside>
    </TooltipProvider>
  );
}
