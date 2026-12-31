import { useEffect, useId, useState } from "react"

import { Avatar } from "@/components/avatar"
import { Shell } from "@/components/shell"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { hms } from "@/lib/dashboard"
import { passwordError } from "@/lib/members"
import {
  shownName,
  type Hours,
  type Login,
  type Me,
  type ProfileData,
} from "@/lib/profile"
import { request } from "@/lib/projects"

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e))

function NameCard({ me, onSaved }: { me: Me; onSaved: (me: Me) => void }) {
  const [name, setName] = useState(me.name ?? "")
  const [saving, setSaving] = useState(false)
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null)
  const id = useId()

  async function save(event: React.FormEvent) {
    event.preventDefault()
    if (saving) return
    setSaving(true)
    setNote(null)
    try {
      const saved = await request<Me>("PATCH", "profile", { name })
      setName(saved.name ?? "")
      onSaved(saved)
      setNote({ text: "Name saved.", bad: false })
    } catch (e) {
      setNote({ text: reason(e), bad: true })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2 className="m-0">Name</h2>
        </CardTitle>
        <CardDescription>
          Shown instead of your email. Leave it empty to show the email.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={save} className="flex max-w-xl flex-wrap gap-2">
          <Input
            aria-label="Name"
            value={name}
            maxLength={100}
            autoComplete="name"
            placeholder={me.email}
            aria-describedby={`${id}-note`}
            onChange={(e) => {
              setName(e.target.value)
              setNote(null)
            }}
            className="min-w-48 flex-1"
          />
          <Button
            type="submit"
            disabled={saving || name.trim() === (me.name ?? "")}
          >
            Save
          </Button>
        </form>
        <p
          id={`${id}-note`}
          role={note?.bad ? "alert" : "status"}
          className={`m-0 mt-2 min-h-4 text-xs ${note?.bad ? "text-destructive" : "text-primary"}`}
        >
          {note?.text}
        </p>
      </CardContent>
    </Card>
  )
}

function PasswordCard({
  email,
  onChanged,
}: {
  email: string
  onChanged: () => void
}) {
  const [current, setCurrent] = useState("")
  const [next, setNext] = useState("")
  const [shown, setShown] = useState(false)
  const [saving, setSaving] = useState(false)
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null)
  const id = useId()

  async function save(event: React.FormEvent) {
    event.preventDefault()
    if (saving) return
    const problem = current
      ? passwordError(next)
      : "Enter your current password."
    if (problem) return setNote({ text: problem, bad: true })
    setSaving(true)
    setNote(null)
    try {
      await request<null>("POST", "profile/password", { current, new: next })
      setCurrent("")
      setNext("")
      setShown(false)
      onChanged()
      setNote({
        text: "Password changed. Your other devices are logged out.",
        bad: false,
      })
    } catch (e) {
      setNote({ text: reason(e), bad: true })
    } finally {
      setSaving(false)
    }
  }

  const field = (
    label: string,
    value: string,
    set: (value: string) => void,
    autoComplete: string
  ) => (
    <div className="flex min-w-48 flex-1 flex-col gap-1">
      <label htmlFor={`${id}-${autoComplete}`} className="text-xs">
        {label}
      </label>
      <Input
        id={`${id}-${autoComplete}`}
        type={shown ? "text" : "password"}
        value={value}
        autoComplete={autoComplete}
        aria-describedby={`${id}-note`}
        onChange={(e) => {
          set(e.target.value)
          setNote(null)
        }}
      />
    </div>
  )

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2 className="m-0">Password</h2>
        </CardTitle>
        <CardDescription>
          Changing it logs out your other devices, the desktop app too. A
          running timer stops, and its time uploads after you log in there
          again.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form
          onSubmit={save}
          noValidate
          className="flex max-w-3xl flex-wrap items-end gap-2"
        >
          {/* Tells a password manager whose password this is. */}
          <input
            className="hidden"
            readOnly
            tabIndex={-1}
            aria-hidden
            value={email}
            autoComplete="username"
          />
          {field("Current password", current, setCurrent, "current-password")}
          {field("New password", next, setNext, "new-password")}
          <Button
            type="button"
            variant="ghost"
            onClick={() => setShown(!shown)}
          >
            {shown ? "Hide" : "Show"}
          </Button>
          <Button type="submit" disabled={saving}>
            Change password
          </Button>
        </form>
        <p
          id={`${id}-note`}
          role={note?.bad ? "alert" : "status"}
          className={`m-0 mt-2 min-h-4 text-xs ${note ? (note.bad ? "text-destructive" : "text-primary") : "text-muted-foreground"}`}
        >
          {note?.text ?? "8 to 128 characters"}
        </p>
      </CardContent>
    </Card>
  )
}

function HoursTiles({ hours }: { hours: Hours }) {
  const tiles = [
    ["This week", hms(hours.week)],
    ["This month", hms(hours.month)],
    ["All time", hms(hours.total)],
    [
      "Activity this week",
      hours.activity === null ? "–" : `${hours.activity}%`,
    ],
  ]
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {tiles.map(([label, value]) => (
        <Card key={label}>
          <CardHeader>
            <CardDescription>{label}</CardDescription>
            <CardTitle className="font-mono text-xl font-normal">
              {value}
            </CardTitle>
          </CardHeader>
        </Card>
      ))}
    </div>
  )
}

const day = (date: string) =>
  new Date(date).toLocaleDateString("en-US", {
    timeZone: "UTC",
    month: "short",
    day: "numeric",
    year: "numeric",
  })

function LoginsCard({
  logins,
  onChange,
}: {
  logins: Login[]
  onChange: (logins: Login[]) => void
}) {
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null)

  async function end(path: string, left: Login[], done: string) {
    setBusy(true)
    setNote(null)
    try {
      await request<null>("DELETE", path)
      onChange(left)
      setNote({ text: done, bad: false })
    } catch (e) {
      setNote({ text: reason(e), bad: true })
    } finally {
      setBusy(false)
    }
  }

  const name = (login: Login) => login.device ?? "Unknown device"

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2 className="m-0">Where you&apos;re logged in</h2>
        </CardTitle>
        <CardDescription>
          Log out a device you lost or no longer use. A timer running there
          stops, and its time uploads after the next login on that computer.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col items-start gap-3">
        <ul className="m-0 flex w-full list-none flex-col p-0">
          {logins.map((login) => (
            <li
              key={login.id}
              className="flex min-h-11 items-center justify-between gap-3 border-b py-1.5 text-xs last:border-b-0"
            >
              <span className="flex min-w-0 flex-col">
                <span className="truncate font-medium">{name(login)}</span>
                <span className="text-muted-foreground">
                  since {day(login.since)}
                </span>
              </span>
              {login.current ? (
                <Badge variant="outline">This browser</Badge>
              ) : (
                <Button
                  variant="ghost"
                  disabled={busy}
                  aria-label={`Log out ${name(login)}, since ${day(login.since)}`}
                  onClick={() =>
                    end(
                      `profile/logins/${login.id}`,
                      logins.filter((x) => x.id !== login.id),
                      `${name(login)} logged out.`
                    )
                  }
                >
                  Log out
                </Button>
              )}
            </li>
          ))}
        </ul>
        {logins.length > 2 && (
          <Button
            variant="outline"
            disabled={busy}
            onClick={() =>
              end(
                "profile/logins",
                logins.filter((x) => x.current),
                "Every other device is logged out."
              )
            }
          >
            Log out everywhere else
          </Button>
        )}
        <p
          role={note?.bad ? "alert" : "status"}
          className={`m-0 min-h-4 text-xs ${note?.bad ? "text-destructive" : "text-primary"}`}
        >
          {note?.text}
        </p>
      </CardContent>
    </Card>
  )
}

export function ProfilePage() {
  const [data, setData] = useState<ProfileData | null>(null)
  const [failed, setFailed] = useState("")

  useEffect(() => {
    const person = new URLSearchParams(window.location.search).get("person")
    const path = person
      ? `profile?person=${encodeURIComponent(person)}`
      : "profile"
    const load = () =>
      request<ProfileData>("GET", path)
        .then(setData)
        // Once shown, a failed refresh keeps the last numbers; the next one tries again.
        .catch((e) => setFailed(reason(e)))
    const refresh = () => document.hidden || load()
    load()
    // Running timers report once a minute (Q185).
    const timer = setInterval(refresh, 60_000)
    document.addEventListener("visibilitychange", refresh)
    return () => {
      clearInterval(timer)
      document.removeEventListener("visibilitychange", refresh)
    }
  }, [])

  if (!data)
    return (
      <main
        className="grid min-h-svh place-items-center text-xs text-muted-foreground"
        aria-busy={!failed}
      >
        {failed ? (
          <span role="alert" className="flex flex-col items-center gap-2">
            {failed}
            <a href="/dashboard" className="text-primary hover:underline">
              Back to the Dashboard
            </a>
          </span>
        ) : (
          "Loading…"
        )}
      </main>
    )

  const { me, person, logins } = data
  const update = (change: Partial<ProfileData>) =>
    setData((d) => d && { ...d, ...change })

  return (
    <Shell me={me} page="Profile">
      <header className="flex items-center gap-4">
        <Avatar person={person} className="size-14 text-lg" />
        <div className="flex min-w-0 flex-col gap-1">
          <h1 className="m-0 truncate text-2xl font-semibold">
            {shownName(person)}
          </h1>
          <p className="m-0 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <span className="wrap-anywhere">{person.email}</span>
            <Badge variant="outline">
              {person.role === "owner" ? "Owner" : "Member"}
            </Badge>
            {person.organization}
          </p>
        </div>
      </header>
      <HoursTiles hours={data.hours} />
      {/* Someone else's page is view only (Q198). */}
      {logins && (
        <>
          <NameCard
            me={me}
            onSaved={(saved) => update({ me: saved, person: saved })}
          />
          <PasswordCard
            email={me.email}
            onChanged={() =>
              update({ logins: logins.filter((x) => x.current) })
            }
          />
          <LoginsCard
            logins={logins}
            onChange={(left) => update({ logins: left })}
          />
        </>
      )}
    </Shell>
  )
}
