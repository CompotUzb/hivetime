import { useEffect, useRef, useState } from "react"

import {
  MyTasks,
  RecentActivity,
  ThisWeek,
  Tiles,
  TeamNow,
  Timesheet,
} from "@/components/dashboard"
import { Shell } from "@/components/shell"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { WeekNav } from "@/components/week-nav"
import { dayIndex, readData, weekRange, type Data } from "@/lib/dashboard"
import { dateParam } from "@/lib/time"

export function App() {
  const [data, setData] = useState<Data | null>(null)
  const [failed, setFailed] = useState(false)
  const [everyone, setEveryone] = useState(true)

  const [week, setWeek] = useState(() =>
    dateParam(window.location.search, "week")
  )
  // Counts the loads, so a slow answer never replaces the week asked for after it.
  const loads = useRef(0)

  useEffect(() => {
    const load = () => {
      const mine = ++loads.current
      return (
        fetch(`/dashboard/data${week ? `?week=${week}` : ""}`)
          .then(readData)
          .then((body) => {
            if (!body) window.location.href = "/login"
            else if (mine === loads.current) setData(body)
          })
          // Once shown, a failed refresh keeps the last numbers; the next one tries again.
          .catch(() => setFailed(true))
      )
    }
    const refresh = () => document.hidden || load()
    load()
    // Running timers report once a minute (Q185).
    const timer = setInterval(refresh, 60_000)
    document.addEventListener("visibilitychange", refresh)
    return () => {
      clearInterval(timer)
      document.removeEventListener("visibilitychange", refresh)
    }
  }, [week])

  function open(next: string | null) {
    // In the address, so a reload stays on the week.
    window.history.replaceState(
      null,
      "",
      next ? `?week=${next}` : window.location.pathname
    )
    setWeek(next)
  }

  if (!data)
    return (
      <main
        className="grid min-h-svh place-items-center text-xs text-muted-foreground"
        aria-busy={!failed}
      >
        {failed
          ? "The Dashboard could not load. Reload the page to try again."
          : "Loading…"}
      </main>
    )

  const owner = data.me.role === "owner"
  const all = owner && everyone
  const pieces = all
    ? data.pieces
    : data.pieces.filter((p) => p.user_id === data.me.id)
  const rows = all
    ? data.timesheet
    : data.timesheet.filter((r) => r.user_id === data.me.id)
  // Another week is over: no day of it is today or still to come.
  const today = data.current ? dayIndex(data.week, data.today) : 7

  return (
    <Shell me={data.me} page="Dashboard">
      <header className="flex flex-col gap-1">
        <h1 className="m-0 text-2xl font-semibold">Dashboard</h1>
        <p className="m-0 text-sm text-muted-foreground">
          {weekRange(data.week)}
        </p>
        <div className="mt-3 flex items-center gap-2">
          <WeekNav week={data.week} open={open} />
        </div>
        {owner && (
          <Tabs
            className="mt-3"
            value={everyone ? "all" : "me"}
            onValueChange={(v) => setEveryone(v === "all")}
          >
            <TabsList variant="line" aria-label="Whose time">
              <TabsTrigger value="me">ME</TabsTrigger>
              <TabsTrigger value="all">ALL</TabsTrigger>
            </TabsList>
          </Tabs>
        )}
      </header>
      <Tiles pieces={pieces} today={today} current={data.current} />
      <div className={`grid gap-4 ${data.current ? "lg:grid-cols-2" : ""}`}>
        <RecentActivity
          shots={all ? data.shots : data.my_shots}
          current={data.current}
        />
        {data.current && <Timesheet rows={rows} everyone={all} />}
      </div>
      <div className="flex flex-wrap items-start gap-4">
        <ThisWeek
          pieces={pieces}
          today={today}
          everyone={all}
          member={!owner}
          city={data.city}
          current={data.current}
        />
        {!all ? (
          <MyTasks pieces={pieces} current={data.current} />
        ) : (
          data.current && <TeamNow rows={data.team} />
        )}
      </div>
    </Shell>
  )
}
