"use client"

import { useEffect, useState } from "react"
import { getStats, getCalls, getCabinet, fmtDate, fmtDuration, actionLabel } from "@/lib/api"
import { getToken } from "@/lib/auth"
import type { Stats, Call, Cabinet } from "@/lib/api"
import { Phone, Calendar, Clock, AlertTriangle, TrendingUp, CheckCircle } from "lucide-react"

function StatCard({
  label, value, sub, icon: Icon, highlight = false
}: {
  label: string; value: string | number; sub?: string
  icon: React.ElementType; highlight?: boolean
}) {
  return (
    <div className={`rounded-xl p-5 border ${
      highlight
        ? "bg-[#4AE3B5]/5 border-[#4AE3B5]/25"
        : "bg-[#1E2E45] border-[#2A3F5F]"
    }`}>
      <div className="flex items-center justify-between mb-3">
        <span className="text-[10px] font-semibold text-[#8A9BB0] uppercase tracking-wider">{label}</span>
        <Icon size={15} className={highlight ? "text-[#4AE3B5]" : "text-[#8A9BB0]"} />
      </div>
      <div className={`font-serif text-3xl ${highlight ? "text-[#4AE3B5]" : "text-[#F5F0EB]"}`}>
        {value}
      </div>
      {sub && <p className="text-xs text-[#8A9BB0] mt-1">{sub}</p>}
    </div>
  )
}

function LiveBadge() {
  return (
    <div className="flex items-center gap-2 bg-[#4AE3B5]/10 border border-[#4AE3B5]/25 rounded-full px-3 py-1.5">
      <span className="w-2 h-2 rounded-full bg-[#4AE3B5] animate-pulse" />
      <span className="text-xs font-semibold text-[#4AE3B5]">Appel en cours</span>
    </div>
  )
}

export default function DashboardPage() {
  const [stats,   setStats]   = useState<Stats | null>(null)
  const [calls,   setCalls]   = useState<Call[]>([])
  const [cabinet, setCabinet] = useState<Cabinet | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = getToken()
    if (!token) return
    Promise.all([
      getStats(token),
      getCalls(token),
      getCabinet(token),
    ]).then(([s, c, cab]) => {
      setStats(s)
      setCalls(c ?? [])
      setCabinet(cab)
      setLoading(false)
    })

    // Auto-refresh every 30s
    const interval = setInterval(async () => {
      const [s, c] = await Promise.all([getStats(token), getCalls(token)])
      if (s) setStats(s)
      if (c) setCalls(c)
    }, 30_000)
    return () => clearInterval(interval)
  }, [])

  const liveCall  = calls.find(c => c.status === "in_progress")
  const recentCalls = calls.slice(0, 6)
  const noShowSaved = stats ? Math.round((stats.rdv_pris ?? 0) * 0.12) : 0

  return (
    <div className="flex-1 overflow-y-auto">
      {/* Topbar */}
      <div className="sticky top-0 z-10 bg-[#0B1628]/90 backdrop-blur border-b border-[#2A3F5F]/50 px-8 py-4 flex items-center justify-between">
        <h1 className="text-lg font-semibold text-[#F5F0EB]">Vue d'ensemble</h1>
        <div className="flex items-center gap-3">
          {liveCall && <LiveBadge />}
          <span className="text-xs text-[#8A9BB0]">
            {new Date().toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" })}
          </span>
        </div>
      </div>

      <div className="p-8 space-y-6">
        {/* Live call banner */}
        {liveCall && (
          <div className="bg-[#4AE3B5]/8 border border-[#4AE3B5]/20 rounded-xl p-4 flex items-center gap-4">
            <div className="flex gap-0.5 items-center h-6">
              {[1,2,3,4,5,6].map(i => (
                <div
                  key={i}
                  className="w-1 bg-[#4AE3B5] rounded-full animate-pulse"
                  style={{ height: `${Math.random() * 20 + 8}px`, animationDelay: `${i * 0.1}s` }}
                />
              ))}
            </div>
            <div>
              <p className="text-xs font-bold text-[#4AE3B5] uppercase tracking-wider">SecretIA en ligne</p>
              <p className="text-sm text-[#F5F0EB] font-medium">{liveCall.caller_number || "Numéro inconnu"}</p>
            </div>
          </div>
        )}

        {/* Stats grid */}
        <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
          <StatCard
            label="Appels traités"
            value={loading ? "…" : (stats?.calls_handled ?? 0)}
            sub={`sur ${stats?.total_calls ?? 0} reçus`}
            icon={Phone}
            highlight
          />
          <StatCard
            label="RDV pris"
            value={loading ? "…" : (stats?.rdv_pris ?? 0)}
            sub="par SecretIA"
            icon={Calendar}
          />
          <StatCard
            label="No-shows évités"
            value={loading ? "…" : noShowSaved}
            sub="estimation 12%"
            icon={CheckCircle}
          />
          <StatCard
            label="Durée moy."
            value={loading ? "…" : fmtDuration(stats?.avg_duration_s ?? 0)}
            sub="par appel"
            icon={Clock}
          />
          <StatCard
            label="Urgences"
            value={loading ? "…" : (stats?.urgences ?? 0)}
            sub="transfert immédiat"
            icon={AlertTriangle}
          />
          <StatCard
            label="RDV confirmés"
            value={loading ? "…" : (stats?.appointments_confirmed ?? 0)}
            sub={`sur ${stats?.appointments_total ?? 0} total`}
            icon={TrendingUp}
          />
        </div>

        {/* Recent calls */}
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-xl overflow-hidden">
          <div className="px-6 py-4 border-b border-[#2A3F5F] flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#F5F0EB]">Derniers appels</h2>
            <a href="/dashboard/calls" className="text-xs text-[#4AE3B5] hover:underline">
              Voir tout →
            </a>
          </div>
          <table className="w-full">
            <thead>
              <tr className="border-b border-[#2A3F5F]/50">
                {["Heure", "Numéro", "Patient", "Action", "Durée"].map(h => (
                  <th key={h} className="px-6 py-3 text-left text-[10px] font-bold text-[#8A9BB0] uppercase tracking-wider">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={5} className="px-6 py-8 text-center text-[#8A9BB0] text-sm">Chargement…</td></tr>
              ) : recentCalls.length === 0 ? (
                <tr><td colSpan={5} className="px-6 py-8 text-center text-[#8A9BB0] text-sm">Aucun appel enregistré</td></tr>
              ) : recentCalls.map(call => {
                const { label, color } = actionLabel(call.action)
                return (
                  <tr key={call.id} className="border-b border-[#2A3F5F]/30 hover:bg-[#4AE3B5]/3 transition-colors">
                    <td className="px-6 py-3 text-xs text-[#8A9BB0]">{fmtDate(call.started_at)}</td>
                    <td className="px-6 py-3 text-xs font-mono text-[#F5F0EB]">{call.caller_number || "—"}</td>
                    <td className="px-6 py-3 text-sm text-[#F5F0EB]">{call.patient_name || <span className="text-[#8A9BB0]">—</span>}</td>
                    <td className="px-6 py-3">
                      <span className={`text-xs font-semibold px-2 py-1 rounded-full ${color}`}>{label}</span>
                    </td>
                    <td className="px-6 py-3 text-xs font-mono text-[#8A9BB0]">
                      {call.status === "in_progress"
                        ? <span className="text-[#4AE3B5]">En cours</span>
                        : fmtDuration(call.duration_s)}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
