"use client"

import { useEffect, useState } from "react"
import { getCabinet } from "@/lib/api"
import { getToken, getCabinetId } from "@/lib/auth"
import type { Cabinet } from "@/lib/api"

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"

export default function CalendarPage() {
  const [cabinet, setCabinet] = useState<Cabinet | null>(null)
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<string | null>(null)

  useEffect(() => {
    const token = getToken()
    if (!token) return
    getCabinet(token).then(c => setCabinet(c))
  }, [])

  async function testBooking() {
    setTesting(true)
    setTestResult(null)
    try {
      const cabId = getCabinetId()
      const res = await fetch(`${API_BASE}/api/calendar/test-booking?cabinet_id=${cabId}`, {
        method: "POST",
      })
      const data = await res.json()
      setTestResult(data.message ?? "Terminé")
    } catch {
      setTestResult("Erreur lors du test")
    } finally {
      setTesting(false)
    }
  }

  const cabId = getCabinetId()

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="sticky top-0 z-10 bg-[#0B1628]/90 backdrop-blur border-b border-[#2A3F5F]/50 px-8 py-4">
        <h1 className="text-lg font-semibold text-[#F5F0EB]">Google Agenda</h1>
      </div>

      <div className="p-8 max-w-xl">
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-2xl p-8 text-center">
          <div className="text-5xl mb-4">{cabinet?.calendar_connected ? "✅" : "📅"}</div>
          <h2 className="text-lg font-semibold text-[#F5F0EB] mb-2">
            {cabinet?.calendar_connected ? "Google Agenda connecté" : "Connecter Google Agenda"}
          </h2>
          <p className="text-sm text-[#8A9BB0] mb-6 leading-relaxed">
            {cabinet?.calendar_connected
              ? "SecretIA lit vos disponibilités et crée les rendez-vous directement dans votre agenda."
              : "Connectez votre Google Agenda pour que SecretIA puisse lire vos disponibilités et noter les rendez-vous automatiquement."
            }
          </p>

          {cabinet?.calendar_connected ? (
            <div className="space-y-3">
              <a
                href={`${API_BASE}/api/calendar/test?cabinet_id=${cabId}`}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-center gap-2 w-full border border-[#4AE3B5] text-[#4AE3B5] hover:bg-[#4AE3B5] hover:text-[#0B1628] rounded-lg py-2.5 text-sm font-semibold transition-colors"
              >
                🔍 Tester les créneaux disponibles
              </a>
              <button
                onClick={testBooking}
                disabled={testing}
                className="flex items-center justify-center gap-2 w-full border border-[#2A3F5F] text-[#8A9BB0] hover:border-[#4AE3B5] hover:text-[#4AE3B5] rounded-lg py-2.5 text-sm font-semibold transition-colors disabled:opacity-50"
              >
                {testing ? "Création…" : "📅 Créer un RDV test"}
              </button>
              {testResult && (
                <p className="text-xs text-[#4AE3B5] bg-[#4AE3B5]/10 border border-[#4AE3B5]/20 rounded-lg p-3 mt-2">
                  {testResult}
                </p>
              )}
              <a
                href={`${API_BASE}/api/calendar/connect?cabinet_id=${cabId}`}
                target="_blank"
                rel="noreferrer"
                className="block text-xs text-[#8A9BB0] hover:text-[#F5F0EB] mt-2 transition-colors"
              >
                Reconnecter l'agenda →
              </a>
            </div>
          ) : (
            <div>
              <a
                href={`${API_BASE}/api/calendar/connect?cabinet_id=${cabId}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 bg-[#4AE3B5] hover:bg-[#2DB896] text-[#0B1628] font-bold rounded-lg px-6 py-3 text-sm transition-colors"
              >
                🔗 Connecter Google Agenda
              </a>
              <p className="text-xs text-[#8A9BB0] mt-4">
                Vous serez redirigé vers Google. SecretIA demande uniquement l'accès à votre agenda.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
