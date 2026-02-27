import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Obsidian — AI Control Plane",
  description:
    "Intelligent routing, policy enforcement, and observability for MCP servers.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <nav className="bg-obsidian-950 text-white border-b border-obsidian-800">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between h-16">
              <div className="flex items-center space-x-3">
                <div className="w-8 h-8 bg-obsidian-500 rounded-lg flex items-center justify-center">
                  <span className="text-white font-bold text-sm">O</span>
                </div>
                <span className="text-xl font-bold tracking-tight">
                  Obsidian
                </span>
                <span className="text-xs text-obsidian-400 mt-1">
                  MCP Control Plane
                </span>
              </div>
              <div className="flex space-x-6 text-sm">
                <a href="/" className="hover:text-obsidian-300 transition">
                  Dashboard
                </a>
                <a href="/registry" className="hover:text-obsidian-300 transition">
                  Registry
                </a>
                <a href="/route" className="hover:text-obsidian-300 transition">
                  Route
                </a>
                <a href="/policies" className="hover:text-obsidian-300 transition">
                  Policies
                </a>
                <a href="/decisions" className="hover:text-obsidian-300 transition">
                  Decisions
                </a>
              </div>
            </div>
          </div>
        </nav>
        <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          {children}
        </main>
      </body>
    </html>
  );
}
