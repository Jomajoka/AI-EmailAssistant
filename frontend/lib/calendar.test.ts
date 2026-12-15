import { describe, expect, it } from "vitest";
import type { Meeting } from "@/types";
import { googleCalendarUrl, meetingIcs, meetingRange } from "./calendar";

const meeting = (overrides: Partial<Meeting> = {}): Meeting => ({
  id: 7, title: "Budget review", meeting_date: "2026-12-20", ...overrides,
});

describe("meetingRange", () => {
  it("is all-day without a start time", () => {
    expect(meetingRange(meeting())).toEqual({ allDay: true, start: "20261220", end: "20261221" });
  });

  it("defaults to one hour", () => {
    expect(meetingRange(meeting({ start_time: "09:30" }))).toEqual({
      allDay: false, start: "20261220T093000", end: "20261220T103000",
    });
  });

  it("handles meetings past midnight", () => {
    expect(meetingRange(meeting({ start_time: "23:00", end_time: "00:30" })).end).toBe("20261221T003000");
  });

  it("all-day end rolls over the month", () => {
    expect(meetingRange(meeting({ meeting_date: "2026-12-31" })).end).toBe("20270101");
  });
});

describe("googleCalendarUrl", () => {
  it("builds a template link", () => {
    const url = new URL(googleCalendarUrl(meeting({ start_time: "14:00", end_time: "15:00", description: "With Ana" })));
    expect(url.origin + url.pathname).toBe("https://calendar.google.com/calendar/render");
    expect(url.searchParams.get("action")).toBe("TEMPLATE");
    expect(url.searchParams.get("text")).toBe("Budget review");
    expect(url.searchParams.get("dates")).toBe("20261220T140000/20261220T150000");
    expect(url.searchParams.get("details")).toBe("With Ana");
  });
});

describe("meetingIcs", () => {
  const now = new Date(Date.UTC(2026, 11, 15, 9, 0, 0));

  it("produces a valid event with CRLF lines", () => {
    const ics = meetingIcs(meeting({ start_time: "14:00", description: "Agenda; budget, Q1\nBring numbers" }), now);
    expect(ics).toContain("\r\nDTSTART:20261220T140000\r\n");
    expect(ics).toContain("\r\nDTEND:20261220T150000\r\n");
    expect(ics).toContain("\r\nDTSTAMP:20261215T090000Z\r\n");
    expect(ics).toContain("DESCRIPTION:Agenda\; budget\\, Q1\\nBring numbers");
    expect(ics.endsWith("END:VCALENDAR\r\n")).toBe(true);
    expect(ics.split("\r\n").every((line) => !line.includes("\n"))).toBe(true);
  });

  it("uses DATE values for all-day meetings", () => {
    expect(meetingIcs(meeting(), now)).toContain("DTSTART;VALUE=DATE:20261220\r\nDTEND;VALUE=DATE:20261221");
  });

  it("folds long lines at 75 octets", () => {
    const ics = meetingIcs(meeting({ title: "é".repeat(100) }), now);
    for (const line of ics.split("\r\n")) {
      expect(new TextEncoder().encode(line).length).toBeLessThanOrEqual(75);
    }
    expect(ics.replace(/\r\n /g, "")).toContain(`SUMMARY:${"é".repeat(100)}`);
  });
});
