"use client"

import { useEffect, useState } from "react"
import { getAppointments, fmtDate } from "@/lib/api"
import { getToken } from "@/lib/auth"
import type { Appointment } from "@/lib/api"

export default function AppointmentsPage() {
  const [appts,   setAppts]   = useState<Appointment[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = getToken()
    if (!token) return
    getAppointments(token).then(a => { setAppts(a ?? []); setLoading(false) })
  }, [])

  const statusStyle = (s: string) =>
    s === "confirmed" ? "bg-emerald-500/15 text-emerald-400"
    : s === "cancelled" ? "bg-red-500/15 text-red-400"
    : "bg-slate-500/15 text-slate-400"

  const statusLabel = (s: string) =>
    s === "confirmed" ? "Confirmé"
    : s === "cancelled" ? "Annulé"
    : s

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="sticky top-0 z-10 bg-[#0B1628]/90 backdrop-blur border-b border-[#2A3F5F]/50 px-8 py-4">
        <h1 className="text-lg font-semibold text-[#F5F0EB]">
          Rendez-vous
          <span className="ml-2 text-sm font-normal text-[#8A9BB0]">({appts.length})</span>
        </h1>
      </div>

      <div className="p-8">
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-xl overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-[#2A3F5F]/50">
                {["Date RDV", "Patient", "Téléphone", "Type", "Statut", "SMS"].map(h => (
                  <th key={h} className="px-5 py-3 text-left text-[10px] font-bold text-[#8A9BB0] uppercase tracking-wider">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={6} className="px-6 py-10 text-center text-[#8A9BB0]">Chargement…</td></tr>
              ) : appts.length === 0 ? (
                <tr><td colSpan={6} className="px-6 py-10 text-center text-[#8A9BB0]">Aucun rendez-vous</td></tr>
              ) : appts.map(a => (
                <tr key={a.id} className="border-b border-[#2A3F5F]/30 hover:bg-[#4AE3B5]/3 transition-colors">
                  <td className="px-5 py-3 text-xs text-[#8A9BB0] whitespace-nowrap">{fmtDate(a.appointment_dt)}</td>
                  <td className="px-5 py-3 text-sm font-medium text-[#F5F0EB]">{a.patient_name}</td>
                  <td className="px-5 py-3 text-xs font-mono text-[#8A9BB0]">{a.patient_phone || "—"}</td>
                  <td className="px-5 py-3 text-xs text-[#8A9BB0] capitalize">{a.consultation_type}</td>
                  <td className="px-5 py-3">
                    <span className={`text-xs font-semibold px-2 py-1 rounded-full ${statusStyle(a.status)}`}>
                      {statusLabel(a.status)}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-xs">
                    {a.sms_sent
                      ? <span className="text-[#4AE3B5]">✓ Envoyé</span>
                      : <span className="text-[#8A9BB0]">—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
