"use client"

import { useEffect, useState } from "react"
import Sidebar from "@/components/sidebar"
import { getCabinet } from "@/lib/api"
import { getToken } from "@/lib/auth"
import type { Cabinet } from "@/lib/api"

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const [cabinet, setCabinet] = useState<Cabinet | null>(null)

  useEffect(() => {
    const token = getToken()
    if (token) getCabinet(token).then(c => setCabinet(c))
  }, [])

  return (
    <div className="flex min-h-screen bg-[#0B1628]">
      <Sidebar cabinetName={cabinet?.name} />
      <div className="flex-1 flex flex-col overflow-hidden">
        {children}
      </div>
    </div>
  )
}
