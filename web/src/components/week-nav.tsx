import { CaretLeft, CaretRight } from "@phosphor-icons/react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { shiftDay, shiftWeek } from "@/lib/time"

// Null opens the current week.
export function WeekNav({
  week,
  open,
}: {
  week: string
  open: (week: string | null) => void
}) {
  return (
    <>
      <Button
        variant="outline"
        size="icon"
        aria-label="Previous week"
        title="Previous week"
        onClick={() => open(shiftWeek(week, -1))}
      >
        <CaretLeft />
      </Button>
      <Button variant="outline" onClick={() => open(null)}>
        This week
      </Button>
      <Button
        variant="outline"
        size="icon"
        aria-label="Next week"
        title="Next week"
        onClick={() => open(shiftWeek(week, 1))}
      >
        <CaretRight />
      </Button>
    </>
  )
}

// Null opens today.
export function DayNav({
  date,
  open,
}: {
  date: string
  open: (date: string | null) => void
}) {
  return (
    <>
      <Button
        variant="outline"
        size="icon"
        aria-label="Previous day"
        title="Previous day"
        onClick={() => open(shiftDay(date, -1))}
      >
        <CaretLeft />
      </Button>
      <Input
        type="date"
        aria-label="Day"
        value={date}
        onChange={(e) => e.target.value && open(e.target.value)}
        className="w-36"
      />
      <Button
        variant="outline"
        size="icon"
        aria-label="Next day"
        title="Next day"
        onClick={() => open(shiftDay(date, 1))}
      >
        <CaretRight />
      </Button>
      <Button variant="outline" onClick={() => open(null)}>
        Today
      </Button>
    </>
  )
}
