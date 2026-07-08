import type { Metadata } from "next"
import { Inter, DM_Serif_Display } from "next/font/google"
import "./globals.css"

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
})

const dmSerif = DM_Serif_Display({
  subsets: ["latin"],
  weight: "400",
  style: ["normal", "italic"],
  variable: "--font-dm-serif",
})

export const metadata: Metadata = {
  title: "SecretIA — Dashboard",
  description: "Tableau de bord SecretIA — Réceptionniste médicale IA",
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="fr" className="dark">
      <body className={`${inter.variable} ${dmSerif.variable} font-sans antialiased bg-[#0B1628] text-white`}>
        {children}
      </body>
    </html>
  )
}
