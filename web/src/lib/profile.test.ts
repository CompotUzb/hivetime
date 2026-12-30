import { expect, test } from "vitest"

import { groups, type Piece } from "./dashboard"
import { initials, shownName } from "./profile"

test("initials come from the first and last word of the name, else the email", () => {
  expect(initials({ name: "Abduvaliy Abdulazizov", email: "a@x.com" })).toBe(
    "AA"
  )
  expect(initials({ name: "ali", email: "z@x.com" })).toBe("A")
  expect(initials({ name: "Anna Maria de Souza", email: "z@x.com" })).toBe("AS")
  expect(initials({ name: null, email: "bob@example.com" })).toBe("B")
  expect(initials({ name: "Ada (HR)", email: "z@x.com" })).toBe("AH")
  expect(initials({ name: "...", email: "z@x.com" })).toBe("?")
})

test("the email stands in for a missing name", () => {
  expect(shownName({ name: null, email: "bob@example.com" })).toBe(
    "bob@example.com"
  )
  expect(shownName({ name: "Bob", email: "bob@example.com" })).toBe("Bob")
})

test("two people with the same name stay two rows", () => {
  const piece = (user_id: number): Piece => ({
    user_id,
    person: "Ali",
    project: "Website",
    task: "Design",
    week: 0,
    day: 1,
    hour: 9,
    tracked: 60,
    active: null,
  })
  const rows = groups([piece(1), piece(2), piece(1)], "People", "Tashkent")
  expect(rows.map((g) => [g.name, g.pieces.length])).toEqual([
    ["Ali", 2],
    ["Ali", 1],
  ])
  expect(new Set(rows.map((g) => g.id)).size).toBe(2)
})
