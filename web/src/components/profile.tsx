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
import { passwordError } from "@/lib/members"
import { shownName, type Me, type ProfileData } from "@/lib/profile"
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

function PasswordCard({ email }: { email: string }) {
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
          Changing it logs out your other devices, the desktop app too. Tracked
          time stays on the computer and uploads after you log in again.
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

export function ProfilePage() {
  const [data, setData] = useState<ProfileData | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    request<ProfileData>("GET", "profile")
      .then(setData)
      .catch(() => setFailed(true))
  }, [])

  if (!data)
    return (
      <main
        className="grid min-h-svh place-items-center text-xs text-muted-foreground"
        aria-busy={!failed}
      >
        {failed
          ? "The Profile page could not load. Reload the page to try again."
          : "Loading…"}
      </main>
    )

  const { me } = data

  return (
    <Shell me={me} page="Profile">
      <header className="flex items-center gap-4">
        <Avatar person={me} className="size-14 text-lg" />
        <div className="flex min-w-0 flex-col gap-1">
          <h1 className="m-0 truncate text-2xl font-semibold">
            {shownName(me)}
          </h1>
          <p className="m-0 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <span className="wrap-anywhere">{me.email}</span>
            <Badge variant="outline">
              {me.role === "owner" ? "Owner" : "Member"}
            </Badge>
            {me.organization}
          </p>
        </div>
      </header>
      <NameCard me={me} onSaved={(saved) => setData({ ...data, me: saved })} />
      <PasswordCard email={me.email} />
    </Shell>
  )
}
