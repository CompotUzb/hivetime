import { CaretLeft, CaretRight } from "@phosphor-icons/react"

import { Button } from "@/components/ui/button"
import { shiftWeek } from "@/lib/time"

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
