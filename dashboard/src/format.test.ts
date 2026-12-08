import { expect, it } from "vitest";
import { day, label, money } from "./format";

it("shows money in US dollars", () => {
  expect(money(1250)).toBe("$1,250.00");
  expect(money(0)).toBe("$0.00");
});

it("shows a date the same in every time zone", () => {
  expect(day("2026-06-24")).toBe("Jun 24, 2026");
});

it("turns a code into a label", () => {
  expect(label("trip_delay")).toBe("Trip delay");
  expect(label("baggage")).toBe("Baggage");
});
