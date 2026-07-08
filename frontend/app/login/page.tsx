"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { login } from "@/lib/api"
import { saveAuth } from "@/lib/auth"

export default function LoginPage() {
  const router = useRouter()
  const [email, setEmail]       = useState("")
  const [password, setPassword] = useState("")
  const [error, setError]       = useState("")
  const [loading, setLoading]   = useState(false)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError("")
    try {
      const data = await login(email, password)
      saveAuth(data.access_token, data.cabinet_id)
      router.push("/dashboard")
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Erreur de connexion")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#0B1628] px-4">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="text-center mb-8">
          <h1 className="font-serif text-4xl text-[#F5F0EB]">
            Secret<span className="text-[#4AE3B5]">IA</span>
          </h1>
          <p className="text-[#8A9BB0] text-sm mt-2">Tableau de bord médecin</p>
        </div>

        {/* Card */}
        <div className="bg-[#1E2E45] border border-[#2A3F5F] rounded-2xl p-8">
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="block text-xs font-semibold text-[#8A9BB0] uppercase tracking-wider mb-2">
                Email
              </label>
              <input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="martin@secretia.test"
                required
                className="w-full bg-[#0B1628] border border-[#2A3F5F] rounded-lg px-4 py-3 text-sm text-[#F5F0EB] placeholder-[#8A9BB0] outline-none focus:border-[#4AE3B5] transition-colors"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#8A9BB0] uppercase tracking-wider mb-2">
                Mot de passe
              </label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                className="w-full bg-[#0B1628] border border-[#2A3F5F] rounded-lg px-4 py-3 text-sm text-[#F5F0EB] placeholder-[#8A9BB0] outline-none focus:border-[#4AE3B5] transition-colors"
              />
            </div>

            {error && (
              <p className="text-red-400 text-sm text-center">{error}</p>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-[#4AE3B5] hover:bg-[#2DB896] text-[#0B1628] font-bold rounded-lg py-3 text-sm transition-colors disabled:opacity-60"
            >
              {loading ? "Connexion…" : "Se connecter"}
            </button>
          </form>

          {/* Test accounts hint */}
          <div className="mt-6 bg-[#0B1628]/50 border border-[#2A3F5F] rounded-lg p-4">
            <p className="text-xs text-[#4AE3B5] font-semibold mb-1">Comptes de test</p>
            <p className="text-xs text-[#8A9BB0]">martin@secretia.test → test1234</p>
            <p className="text-xs text-[#8A9BB0]">dubois@secretia.test → test1234</p>
          </div>
        </div>
      </div>
    </div>
  )
}
