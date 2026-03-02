"use client";

import { ReactNode } from "react";
import { SidebarProvider, useSidebar } from "@/components/layout/sidebar-context";
import { Sidebar } from "@/components/layout/sidebar";
import { TopBar } from "@/components/layout/top-bar";
import { CommandPalette } from "@/components/layout/command-palette";
import { PageTransition } from "@/components/layout/page-transition";
import { cn } from "@/lib/utils";

function ShellInner({ children }: { children: ReactNode }) {
  const { collapsed } = useSidebar();
  return (
    <>
      <CommandPalette />
      <div className="flex h-screen">
        <Sidebar />
        <div
          className={cn(
            "flex-1 flex flex-col h-screen overflow-hidden transition-all duration-200",
            collapsed ? "ml-[72px]" : "ml-[240px]"
          )}
        >
          <TopBar />
          <main className="flex-1 overflow-y-auto">
            <div className="max-w-[1400px] mx-auto px-6 py-6">
              <PageTransition>{children}</PageTransition>
            </div>
          </main>
        </div>
      </div>
    </>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <SidebarProvider>
      <ShellInner>{children}</ShellInner>
    </SidebarProvider>
  );
}
