// SecretIA — Typed API client for FastAPI backend

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"

// ── Types ─────────────────────────────────────────────────────────────────────

export interface Cabinet {
  id: string
  name: string
  doctor_name: string
  specialty: string
  address: string
  schedule: Record<string, { open: number[]; close: number[] } | null>
  sector: string
  teleconsult: boolean
  carte_vitale: boolean
  calendar_connected: boolean
  timezone: string
}

export interface Stats {
  total_calls: number
  calls_handled: number
  rdv_pris: number
  rdv_annules: number
  urgences: number
  avg_duration_s: number
  appointments_total: number
  appointments_confirmed: number
}

export interface Call {
  id: string
  caller_number: string
  started_at: string | null
  ended_at: string | null
  duration_s: number
  action: string | null
  patient_name: string
  patient_phone: string
  summary: string
  transcript: string
  status: string
  recording_url: string
}

export interface Appointment {
  id: string
  patient_name: string
  patient_phone: string
  appointment_dt: string | null
  consultation_type: string
  status: string
  sms_sent: boolean
}

export interface LoginResponse {
  access_token: string
  token_type: string
  cabinet_id: string
  role: string
}

// ── Auth ──────────────────────────────────────────────────────────────────────

export async function login(email: string, password: string): Promise<LoginResponse> {
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  })
  if (!res.ok) throw new Error("Email ou mot de passe incorrect")
  return res.json()
}

// ── Authenticated fetch ───────────────────────────────────────────────────────

async function authFetch<T>(path: string, token: string): Promise<T | null> {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    })
    if (!res.ok) return null
    return res.json()
  } catch {
    return null
  }
}

// ── Cabinet ───────────────────────────────────────────────────────────────────

export const getCabinet = (token: string) =>
  authFetch<Cabinet>("/api/cabinets/me", token)

export const getStats = (token: string) =>
  authFetch<Stats>("/api/cabinets/me/stats", token)

export const getCalls = (token: string) =>
  authFetch<Call[]>("/api/cabinets/me/calls", token)

export const getCall = (token: string, callId: string) =>
  authFetch<Call>(`/api/cabinets/me/calls/${callId}`, token)

export const getAppointments = (token: string) =>
  authFetch<Appointment[]>("/api/cabinets/me/appointments", token)

// ── Helpers ───────────────────────────────────────────────────────────────────

export function fmtDate(iso: string | null): string {
  if (!iso) return "—"
  return new Date(iso).toLocaleString("fr-FR", {
    day: "2-digit", month: "2-digit", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  })
}

export function fmtDuration(s: number): string {
  if (!s) return "—"
  const m = Math.floor(s / 60)
  const sec = s % 60
  return m > 0 ? `${m}m${sec.toString().padStart(2, "0")}s` : `${sec}s`
}

export function actionLabel(action: string | null): {
  label: string; color: string
} {
  const map: Record<string, { label: string; color: string }> = {
    rdv_pris:   { label: "RDV pris",   color: "bg-emerald-500/15 text-emerald-400" },
    rdv_annule: { label: "RDV annulé", color: "bg-amber-500/15 text-amber-400" },
    urgence:    { label: "Urgence",    color: "bg-red-500/15 text-red-400" },
    info:       { label: "Info",       color: "bg-slate-500/15 text-slate-400" },
    message:    { label: "Message",    color: "bg-blue-500/15 text-blue-400" },
  }
  return map[action ?? ""] ?? { label: action ?? "—", color: "bg-slate-500/15 text-slate-400" }
}
