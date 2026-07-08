"use client"

import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { clearAuth } from "@/lib/auth"
import {
  LayoutDashboard, Phone, Calendar, CalendarDays,
  Settings, LogOut, Stethoscope
} from "lucide-react"

const NAV = [
  { href: "/dashboard",              icon: LayoutDashboard, label: "Vue d'ensemble" },
  { href: "/dashboard/calls",        icon: Phone,           label: "Appels" },
  { href: "/dashboard/appointments", icon: Calendar,        label: "Rendez-vous" },
  { href: "/dashboard/calendar",     icon: CalendarDays,    label: "Google Agenda" },
  { href: "/dashboard/settings",     icon: Settings,        label: "Paramètres" },
]

export default function Sidebar({ cabinetName }: { cabinetName?: string }) {
  const pathname = usePathname()
  const router   = useRouter()

  function handleLogout() {
    clearAuth()
    router.push("/login")
  }

  return (
    <aside className="w-56 min-h-screen bg-[#1E2E45] border-r border-[#2A3F5F]/50 flex flex-col flex-shrink-0">
      {/* Logo */}
      <div className="px-5 py-6 border-b border-[#2A3F5F]/50">
        <div className="font-serif text-xl text-[#F5F0EB]">
          Secret<span className="text-[#4AE3B5]">IA</span>
        </div>
        {cabinetName && (
          <p className="text-xs text-[#8A9BB0] mt-1 truncate">{cabinetName}</p>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        <p className="text-[10px] font-semibold text-[#8A9BB0] uppercase tracking-widest px-3 mb-3">
          Navigation
        </p>
        {NAV.map(({ href, icon: Icon, label }) => {
          const active = pathname === href || (href !== "/dashboard" && pathname.startsWith(href))
          return (
            <Link
              key={href}
              href={href}
              className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? "bg-[#4AE3B5]/12 text-[#4AE3B5]"
                  : "text-[#8A9BB0] hover:text-[#F5F0EB] hover:bg-[#2A3F5F]/40"
              }`}
            >
              <Icon size={16} />
              {label}
            </Link>
          )
        })}
      </nav>

      {/* Bottom */}
      <div className="px-3 py-4 border-t border-[#2A3F5F]/50">
        <div className="flex items-center gap-2 px-3 py-2 mb-2">
          <Stethoscope size={14} className="text-[#4AE3B5]" />
          <span className="text-xs text-[#8A9BB0] truncate">
            {cabinetName ?? "Cabinet"}
          </span>
        </div>
        <button
          onClick={handleLogout}
          className="flex items-center gap-3 w-full px-3 py-2 rounded-lg text-sm text-[#8A9BB0] hover:text-red-400 transition-colors"
        >
          <LogOut size={15} />
          Se déconnecter
        </button>
      </div>
    </aside>
  )
}
