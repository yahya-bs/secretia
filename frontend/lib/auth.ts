// SecretIA — Auth helpers (client-side)
import Cookies from "js-cookie"

const TOKEN_KEY   = "secretia_token"
const CABINET_KEY = "secretia_cabinet"

export function saveAuth(token: string, cabinetId: string) {
  Cookies.set(TOKEN_KEY,   token,     { expires: 3, sameSite: "strict" })
  Cookies.set(CABINET_KEY, cabinetId, { expires: 3, sameSite: "strict" })
}

export function getToken(): string {
  return Cookies.get(TOKEN_KEY) ?? ""
}

export function getCabinetId(): string {
  return Cookies.get(CABINET_KEY) ?? ""
}

export function clearAuth() {
  Cookies.remove(TOKEN_KEY)
  Cookies.remove(CABINET_KEY)
}

export function isAuthenticated(): boolean {
  return !!getToken()
}
