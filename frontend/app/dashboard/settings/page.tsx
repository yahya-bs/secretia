"use client"

import { useEffect, useState } from "react"
import { getCabinet } from "@/lib/api"
import { getToken, getCabinetId } from "@/lib/auth"
import type { Cabinet } from "@/lib/api"

function Row({ label, value }: { label: string; value: string | boolean | undefined }) {
  const display = typeof value === "boolean"
    ? (value ? "✓ Oui" : "✗ Non")
    : (value || "—")
  return (
    <div className="flex justify-between items-center py-3 border-b border-[#2A3F5F]/40 last:border-0">
      <span className="text-sm text-[#8A9BB0]">{label}</span>
      <span className="text-sm font-medium text-[#F5F0EB]">{display}</span>
    </div>
  )
}

export default function SettingsPage() {
  const [cabinet, setCabinet] = useState<Cabinet | null>(null)

  useEffect(() => {
    const token = getToken()
    if (!token) return
    getCabinet(token).then(c => setCabinet(c))
  }, [])

  const scheduleLabels = ["Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"]

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="sticky top-0 z-10 bg-[#0B1628]/90 backdrop-blur border-b border-[#2A3F5F]/50 px-8 py-4">
        <h1 className="text-lg font-semibold text-[#F5F0EB]">Paramètres</h1>
      </div>

      <div className="p-8 max-w-2xl space-y-5">
        {/* Cabinet info */}
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-xl p-6">
          <h2 className="text-sm font-semibold text-[#F5F0EB] mb-4">Informations du cabinet</h2>
          <Row label="Nom" value={cabinet?.name} />
          <Row label="Médecin" value={cabinet?.doctor_name} />
          <Row label="Spécialité" value={cabinet?.specialty} />
          <Row label="Adresse" value={cabinet?.address} />
          <Row label="Secteur" value={cabinet?.sector} />
          <Row label="Téléconsultation" value={cabinet?.teleconsult} />
          <Row label="Carte Vitale" value={cabinet?.carte_vitale} />
          <Row label="Fuseau horaire" value={cabinet?.timezone} />
        </div>

        {/* SecretIA config */}
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-xl p-6">
          <h2 className="text-sm font-semibold text-[#F5F0EB] mb-4">Configuration SecretIA</h2>
          <Row label="Voix" value="Matilda (11labs)" />
          <Row label="Langue" value="Français (fr-FR)" />
          <Row label="Google Agenda" value={cabinet?.calendar_connected ? "✅ Connecté" : "❌ Non connecté"} />
          <Row label="Webhook Vapi" value="✅ Actif" />
        </div>

        {/* Schedule */}
        {cabinet?.schedule && (
          <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-xl p-6">
            <h2 className="text-sm font-semibold text-[#F5F0EB] mb-4">Horaires du cabinet</h2>
            {Object.entries(cabinet.schedule).map(([day, hours]) => {
              const label = scheduleLabels[parseInt(day)] ?? `Jour ${day}`
              const value = hours
                ? `${hours.open[0]}h${hours.open[1].toString().padStart(2,"0")} – ${hours.close[0]}h${hours.close[1].toString().padStart(2,"0")}`
                : "Fermé"
              return <Row key={day} label={label} value={value} />
            })}
          </div>
        )}

        {/* Account */}
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-xl p-6">
          <h2 className="text-sm font-semibold text-[#F5F0EB] mb-4">Compte</h2>
          <Row label="Cabinet ID" value={getCabinetId()} />
        </div>

        <p className="text-xs text-[#8A9BB0]">
          Pour modifier les paramètres, contactez{" "}
          <a href="mailto:support@secretia.fr" className="text-[#4AE3B5] hover:underline">
            support@secretia.fr
          </a>
        </p>
      </div>
    </div>
  )
}
