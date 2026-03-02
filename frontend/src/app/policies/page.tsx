"use client";

import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Shield,
  Globe,
  DollarSign,
  Lock,
  Clock,
  Settings2,
  Plus,
  Trash2,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, type Policy } from "@/lib/api";

const stagger = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
};
const fadeUp = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35 } },
};

const typeIcons: Record<string, React.ReactNode> = {
  region_lock: <Globe className="w-4 h-4 text-blue-400" />,
  cost_ceiling: <DollarSign className="w-4 h-4 text-emerald-400" />,
  trust_gate: <Shield className="w-4 h-4 text-violet-400" />,
  data_isolation: <Lock className="w-4 h-4 text-amber-400" />,
  rate_limit: <Clock className="w-4 h-4 text-cyan-400" />,
  custom: <Settings2 className="w-4 h-4 text-muted-foreground" />,
};

export default function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(false);

  const loadPolicies = async () => {
    try {
      const data = await api.listPolicies();
      setPolicies(data.items);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => { loadPolicies(); }, []);

  const handleCreate = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setLoading(true);
    const form = new FormData(e.currentTarget);
    try {
      await api.createPolicy({
        name: form.get("name") as string,
        description: form.get("description") as string,
        policy_type: form.get("policy_type") as string,
        priority: form.get("priority") as string,
        max_cost: form.get("max_cost") ? parseFloat(form.get("max_cost") as string) : undefined,
        min_trust_score: form.get("min_trust_score") ? parseFloat(form.get("min_trust_score") as string) : undefined,
        allowed_regions: (form.get("allowed_regions") as string || "").split(",").map(s => s.trim()).filter(Boolean),
        enforce: true,
        enabled: true,
      } as any);
      setShowForm(false);
      loadPolicies();
    } catch (e: any) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this policy?")) return;
    await api.deletePolicy(id);
    loadPolicies();
  };

  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="space-y-6">
      <motion.div variants={fadeUp} className="flex items-center gap-3">
        <Button size="sm" onClick={() => setShowForm(!showForm)} className="gap-2">
          <Plus className="w-3.5 h-3.5" /> {showForm ? "Cancel" : "New Policy"}
        </Button>
        {policies.length > 0 && (
          <span className="text-xs text-muted-foreground">{policies.length} policies configured</span>
        )}
      </motion.div>

      {/* Create form */}
      <AnimatePresence>
        {showForm && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <Card className="glass">
              <CardHeader>
                <CardTitle className="text-base">Create Policy</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleCreate} className="space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <FormField name="name" label="Name" required />
                    <div>
                      <label className="text-xs text-muted-foreground mb-1.5 block">Type</label>
                      <select name="policy_type" className="w-full bg-secondary/40 border border-border/50 rounded-md px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-primary/50">
                        <option value="region_lock">Region Lock</option>
                        <option value="cost_ceiling">Cost Ceiling</option>
                        <option value="trust_gate">Trust Gate</option>
                        <option value="data_isolation">Data Isolation</option>
                        <option value="rate_limit">Rate Limit</option>
                      </select>
                    </div>
                    <div>
                      <label className="text-xs text-muted-foreground mb-1.5 block">Priority</label>
                      <select name="priority" className="w-full bg-secondary/40 border border-border/50 rounded-md px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-primary/50">
                        <option value="critical">Critical</option>
                        <option value="high">High</option>
                        <option value="medium">Medium</option>
                        <option value="low">Low</option>
                      </select>
                    </div>
                    <FormField name="description" label="Description" />
                    <FormField name="max_cost" label="Max Cost ($)" type="number" placeholder="0.01" />
                    <FormField name="min_trust_score" label="Min Trust Score" type="number" placeholder="0.5" />
                    <div className="md:col-span-2">
                      <FormField name="allowed_regions" label="Allowed Regions (comma-sep)" placeholder="us-east-1, eu-west-1" />
                    </div>
                  </div>
                  <Button type="submit" disabled={loading} size="sm">
                    {loading ? "Creating..." : "Create Policy"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Policy cards */}
      {policies.length > 0 ? (
        <motion.div variants={stagger} className="grid gap-3">
          {policies.map((p, i) => (
            <motion.div key={p.id} variants={fadeUp}>
              <Card className="glass glass-hover">
                <CardContent className="p-5">
                  <div className="flex items-start justify-between">
                    <div className="flex items-start gap-3">
                      <div className="mt-0.5">{typeIcons[p.policy_type] || typeIcons.custom}</div>
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-foreground">{p.name}</h3>
                          <Badge
                            variant={p.priority === "critical" ? "destructive" : p.priority === "high" ? "warning" : p.priority === "medium" ? "info" : "secondary"}
                            className="text-[10px]"
                          >
                            {p.priority}
                          </Badge>
                          <Badge variant={p.enabled ? "success" : "secondary"} className="text-[10px]">
                            {p.enabled ? "Active" : "Disabled"}
                          </Badge>
                        </div>
                        {p.description && (
                          <p className="text-xs text-muted-foreground mt-1">{p.description}</p>
                        )}
                        <div className="flex flex-wrap items-center gap-3 mt-2 text-xs text-muted-foreground">
                          <span className="font-mono">{p.policy_type}</span>
                          {p.max_cost && <span>Max: ${p.max_cost}</span>}
                          {p.min_trust_score && <span>Trust ≥ {p.min_trust_score}</span>}
                          {p.allowed_regions && p.allowed_regions.length > 0 && (
                            <span>Regions: {p.allowed_regions.join(", ")}</span>
                          )}
                        </div>
                      </div>
                    </div>
                    <Button variant="ghost" size="icon" className="h-7 w-7 text-destructive" onClick={() => handleDelete(p.id)}>
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </motion.div>
      ) : (
        <motion.div variants={fadeUp}>
          <Card className="glass">
            <CardContent className="flex flex-col items-center justify-center py-16">
              <Shield className="w-10 h-10 text-muted-foreground/30 mb-4" />
              <p className="text-sm text-muted-foreground">No policies defined</p>
              <Button size="sm" className="mt-4 gap-2" onClick={() => setShowForm(true)}>
                <Plus className="w-3.5 h-3.5" /> Create your first policy
              </Button>
            </CardContent>
          </Card>
        </motion.div>
      )}
    </motion.div>
  );
}

function FormField({ name, label, ...props }: { name: string; label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div>
      <label htmlFor={name} className="text-xs text-muted-foreground mb-1.5 block">{label}</label>
      <Input id={name} name={name} {...props} />
    </div>
  );
}
