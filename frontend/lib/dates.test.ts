import { describe, expect, it } from "vitest";
import { daysFromToday, formatTime, parseLocalDate } from "./dates";

// package.json runs vitest with TZ=America/Los_Angeles, where the old
// new Date("YYYY-MM-DD") parsing showed the previous day.
describe("parseLocalDate", () => {
  it("runs west of UTC", () => {
    expect(new Date("2026-12-20").getDate()).toBe(19); // the original bug
  });

  it("keeps the calendar day", () => {
    const d = parseLocalDate("2026-12-20");
    expect([d.getFullYear(), d.getMonth(), d.getDate()]).toEqual([2026, 11, 20]);
    expect(d.getHours()).toBe(0);
  });

  it("falls back to Date parsing for timestamps", () => {
    expect(parseLocalDate("2026-12-20T15:00:00Z").toISOString()).toBe("2026-12-20T15:00:00.000Z");
  });
});

describe("daysFromToday", () => {
  const now = new Date(2026, 11, 15, 23, 30); // late evening, local

  it("counts calendar days", () => {
    expect(daysFromToday("2026-12-15", now)).toBe(0);
    expect(daysFromToday("2026-12-16", now)).toBe(1);
    expect(daysFromToday("2026-12-14", now)).toBe(-1);
  });

  it("is not thrown off by a DST change", () => {
    expect(daysFromToday("2027-03-15", new Date(2027, 2, 13, 12))).toBe(2); // US DST starts Mar 14
  });
});

describe("formatTime", () => {
  it.each([
    ["00:05", "12:05 AM"],
    ["09:30", "9:30 AM"],
    ["12:00", "12:00 PM"],
    ["23:59:00", "11:59 PM"],
  ])("%s -> %s", (input, expected) => {
    expect(formatTime(input)).toBe(expected);
  });

  it("handles missing values", () => {
    expect(formatTime(undefined)).toBe("");
    expect(formatTime(null)).toBe("");
  });
});
