// Shapes of GET /dashboard/data/profile and how a person is shown.
import type { Data } from "./dashboard"

export type Me = Data["me"]
export type Login = {
  id: string
  device: string | null
  since: string
  current: boolean
}
// Seconds; activity is this week's %.
export type Hours = {
  week: number
  month: number
  total: number
  activity: number | null
}
// logins is null on someone else's page (Q198).
export type ProfileData = {
  me: Me
  person: Me
  hours: Hours
  logins: Login[] | null
}

type Person = { name: string | null; email: string }

export const shownName = (p: Person) => p.name ?? p.email

// First letters of the first and last word of the name, or of the email (Q193).
export function initials(p: Person): string {
  const words = shownName(p)
    .split(/\s+/)
    .map((w) => w.replace(/^[^\p{L}\p{N}]+/u, ""))
    .filter(Boolean)
  const ends = words.length > 1 ? [words[0], words.at(-1)!] : words
  return ends.map((w) => [...w][0].toUpperCase()).join("") || "?"
}
