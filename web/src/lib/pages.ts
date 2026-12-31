// The pages of the web app: their addresses and who sees their links.
import type { Data } from "./dashboard"

type Role = Data["me"]["role"]

export const PAGES = [
  { name: "Dashboard", href: "/dashboard", ownerOnly: false },
  { name: "Time", href: "/dashboard/time", ownerOnly: false },
  { name: "Projects", href: "/dashboard/projects", ownerOnly: false },
  { name: "Members", href: "/dashboard/members", ownerOnly: true },
] as const

// Opened from the avatar at the top right, not from the sidebar (Q191).
export const PROFILE = { name: "Profile", href: "/dashboard/profile" } as const

export type SidebarPage = (typeof PAGES)[number]["name"]
export type Page = SidebarPage | (typeof PROFILE)["name"]

export function pageAt(pathname: string): Page {
  const path = pathname.replace(/\/$/, "")
  return [...PAGES, PROFILE].find((p) => p.href === path)?.name ?? "Dashboard"
}

export function pagesFor(role: Role) {
  return PAGES.filter((p) => role === "owner" || !p.ownerOnly)
}
