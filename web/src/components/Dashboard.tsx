"use client";

import { useEffect, useState } from 'react';
import { 
  Users, 
  Building2, 
  ShieldAlert, 
  ArrowRight, 
  FileText,
  Database,
  LayoutDashboard,
  HeartPulse
} from 'lucide-react';
import axios from 'axios';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020/api/v1";

interface Stats {
  companies: number;
  branches: number;
  employees: number;
  clients: number;
  active_incidents: number;
  documents: number;
  chunks: number;
}

export default function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const response = await axios.get(`${API_BASE}/stats`);
        setStats(response.data);
      } catch (error) {
        console.error("Error fetching stats:", error);
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, []);

  const cards = [
    { label: 'Branches', value: stats?.branches || 0, icon: Building2, color: 'text-blue-400', bg: 'bg-blue-400/10' },
    { label: 'Employees', value: stats?.employees || 0, icon: Users, color: 'text-emerald-400', bg: 'bg-emerald-400/10' },
    { label: 'Active Incidents', value: stats?.active_incidents || 0, icon: ShieldAlert, color: 'text-rose-400', bg: 'bg-rose-400/10' },
    { label: 'Documents', value: stats?.documents || 0, icon: FileText, color: 'text-violet-400', bg: 'bg-violet-400/10' },
    { label: 'Vector Chunks', value: stats?.chunks || 0, icon: Database, color: 'text-amber-400', bg: 'bg-amber-400/10' },
    { label: 'Clients', value: stats?.clients || 0, icon: HeartPulse, color: 'text-cyan-400', bg: 'bg-cyan-400/10' },
  ];

  return (
    <div className="flex flex-col h-full space-y-8 animate-fade-in">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div className="flex items-center gap-4">
          <div className="p-3 bg-primary/20 rounded-2xl">
            <LayoutDashboard className="text-primary" size={28} />
          </div>
          <div>
            <h2 className="font-bold text-2xl">Compliance Dashboard</h2>
            <p className="text-sm text-secondary">Real-time oversight — documents, care data, and compliance</p>
          </div>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {cards.map((card, i) => (
          <div key={i} className="glass p-6 rounded-3xl space-y-4 border border-glass-border hover:border-primary/30 transition-all group">
            <div className={`w-12 h-12 ${card.bg} rounded-2xl flex items-center justify-center transition-transform group-hover:scale-110`}>
              <card.icon className={card.color} size={24} />
            </div>
            <div>
              <p className="text-secondary text-xs font-semibold uppercase tracking-wider">{card.label}</p>
              <h4 className="text-3xl font-black mt-1">
                {loading ? '...' : card.value}
              </h4>
            </div>
          </div>
        ))}
      </div>

      {/* Quick Actions */}
      <div className="space-y-4">
        <h3 className="text-sm font-bold uppercase tracking-widest text-secondary/60">Compliance Actions</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <button className="flex items-center justify-between p-6 glass rounded-2xl hover:bg-primary/5 transition-colors border border-glass-border group text-left">
            <div className="flex items-center gap-4">
              <div className="p-3 bg-violet-500/20 rounded-xl">
                <FileText className="text-violet-400" size={22} />
              </div>
              <div>
                <p className="font-bold">Upload Framework</p>
                <p className="text-xs text-secondary">Ingest CQC standards or compliance documents</p>
              </div>
            </div>
            <ArrowRight size={18} className="text-secondary opacity-0 group-hover:opacity-100 -translate-x-2 group-hover:translate-x-0 transition-all" />
          </button>

          <button className="flex items-center justify-between p-6 glass rounded-2xl hover:bg-primary/5 transition-colors border border-glass-border group text-left">
            <div className="flex items-center gap-4">
              <div className="p-3 bg-rose-500/20 rounded-xl">
                <ShieldAlert className="text-rose-400" size={22} />
              </div>
              <div>
                <p className="font-bold">Check CQC Readiness</p>
                <p className="text-xs text-secondary">Ask AI to assess compliance against uploaded frameworks</p>
              </div>
            </div>
            <ArrowRight size={18} className="text-secondary opacity-0 group-hover:opacity-100 -translate-x-2 group-hover:translate-x-0 transition-all" />
          </button>
        </div>
      </div>
    </div>
  );
}
