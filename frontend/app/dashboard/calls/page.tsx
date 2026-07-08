"use client"

import { useEffect, useState } from "react"
import { getCalls, getCall, fmtDate, fmtDuration, actionLabel } from "@/lib/api"
import { getToken } from "@/lib/auth"
import type { Call } from "@/lib/api"
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { X } from "lucide-react"

export default function CallsPage() {
  const [calls,    setCalls]   = useState<Call[]>([])
  const [selected, setSelected] = useState<Call | null>(null)
  const [loading,  setLoading] = useState(true)
  const [open,     setOpen]    = useState(false)

  useEffect(() => {
    const token = getToken()
    if (!token) return
    getCalls(token).then(c => { setCalls(c ?? []); setLoading(false) })
  }, [])

  async function openCall(id: string) {
    const token = getToken()
    if (!token) return
    const call = await getCall(token, id)
    if (call) { setSelected(call); setOpen(true) }
  }

  const transcriptLines = selected?.transcript
    ?.split("\n")
    .filter(Boolean)
    .map(line => ({
      isAI: line.startsWith("Assistant:") || line.startsWith("SecretIA:"),
      text: line.replace(/^(Assistant:|SecretIA:|Patient:|User:)\s*/, ""),
    })) ?? []

  return (
    <div className="flex-1 overflow-y-auto">
      {/* Topbar */}
      <div className="sticky top-0 z-10 bg-[#0B1628]/90 backdrop-blur border-b border-[#2A3F5F]/50 px-8 py-4">
        <h1 className="text-lg font-semibold text-[#F5F0EB]">
          Journal des appels
          <span className="ml-2 text-sm font-normal text-[#8A9BB0]">({calls.length})</span>
        </h1>
      </div>

      <div className="p-8">
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-xl overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-[#2A3F5F]/50">
                {["Date & heure", "Numéro", "Patient", "Action", "Durée", "Résumé"].map(h => (
                  <th key={h} className="px-5 py-3 text-left text-[10px] font-bold text-[#8A9BB0] uppercase tracking-wider">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={6} className="px-6 py-10 text-center text-[#8A9BB0]">Chargement…</td></tr>
              ) : calls.length === 0 ? (
                <tr><td colSpan={6} className="px-6 py-10 text-center text-[#8A9BB0]">Aucun appel</td></tr>
              ) : calls.map(call => {
                const { label, color } = actionLabel(call.action)
                return (
                  <tr
                    key={call.id}
                    onClick={() => openCall(call.id)}
                    className="border-b border-[#2A3F5F]/30 hover:bg-[#4AE3B5]/3 cursor-pointer transition-colors"
                  >
                    <td className="px-5 py-3 text-xs text-[#8A9BB0] whitespace-nowrap">{fmtDate(call.started_at)}</td>
                    <td className="px-5 py-3 text-xs font-mono text-[#F5F0EB]">{call.caller_number || "—"}</td>
                    <td className="px-5 py-3 text-sm text-[#F5F0EB]">{call.patient_name || "—"}</td>
                    <td className="px-5 py-3">
                      <span className={`text-xs font-semibold px-2 py-1 rounded-full ${color}`}>{label}</span>
                    </td>
                    <td className="px-5 py-3 text-xs font-mono text-[#8A9BB0]">
                      {call.status === "in_progress"
                        ? <span className="text-[#4AE3B5]">En cours</span>
                        : fmtDuration(call.duration_s)}
                    </td>
                    <td className="px-5 py-3 text-xs text-[#8A9BB0] max-w-xs truncate">
                      {call.summary || "—"}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Transcript drawer */}
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent
          side="right"
          className="w-[480px] bg-[#1E2E45] border-l border-[#2A3F5F] text-[#F5F0EB] overflow-y-auto"
        >
          <SheetHeader className="pb-4 border-b border-[#2A3F5F]">
            <SheetTitle className="text-[#F5F0EB]">
              {selected?.patient_name || "Appelant inconnu"}
            </SheetTitle>
            <p className="text-xs text-[#8A9BB0]">
              {selected?.caller_number} · {fmtDate(selected?.started_at ?? null)}
            </p>
          </SheetHeader>

          <div className="py-4 space-y-4">
            {/* Meta */}
            <div className="flex gap-4 flex-wrap">
              {selected?.action && (
                <div>
                  <span className="text-[10px] text-[#8A9BB0] uppercase tracking-wider">Action</span>
                  <div className="mt-1">
                    <span className={`text-xs font-semibold px-2 py-1 rounded-full ${actionLabel(selected.action).color}`}>
                      {actionLabel(selected.action).label}
                    </span>
                  </div>
                </div>
              )}
              <div>
                <span className="text-[10px] text-[#8A9BB0] uppercase tracking-wider">Durée</span>
                <p className="text-sm font-mono text-[#F5F0EB] mt-1">{fmtDuration(selected?.duration_s ?? 0)}</p>
              </div>
            </div>

            {/* Summary */}
            {selected?.summary && (
              <div className="bg-[#4AE3B5]/6 border border-[#4AE3B5]/15 rounded-lg p-4">
                <p className="text-[10px] font-bold text-[#4AE3B5] uppercase tracking-wider mb-2">Résumé IA</p>
                <p className="text-sm text-[#F5F0EB] leading-relaxed">{selected.summary}</p>
              </div>
            )}

            {/* Transcript */}
            <div>
              <p className="text-[10px] font-bold text-[#8A9BB0] uppercase tracking-wider mb-3">Transcription</p>
              {transcriptLines.length > 0 ? (
                <div className="space-y-3">
                  {transcriptLines.map((line, i) => (
                    <div key={i}>
                      <p className={`text-[10px] font-bold uppercase tracking-wider mb-1 ${
                        line.isAI ? "text-[#4AE3B5]" : "text-[#8A9BB0]"
                      }`}>
                        {line.isAI ? "SecretIA" : "Patient"}
                      </p>
                      <p className="text-sm text-[#F5F0EB] leading-relaxed">{line.text}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-[#8A9BB0] text-center py-6">
                  Transcription non disponible
                </p>
              )}
            </div>
          </div>
        </SheetContent>
      </Sheet>
    </div>
  )
}
