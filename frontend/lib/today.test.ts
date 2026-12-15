import { describe, expect, it } from "vitest";
import type { Email, Meeting, Task } from "@/types";
import { buildToday, isEmptyToday } from "./today";

const now = new Date(2026, 11, 15, 22, 0); // 10pm local, Dec 15

const task = (id: number, due_date?: string, status = "pending"): Task => ({ id, title: `t${id}`, due_date, status });
const meeting = (id: number, meeting_date: string, start_time?: string): Meeting => ({ id, title: `m${id}`, meeting_date, start_time });
const email = (id: number, received_at: string, priority = "High"): Email => ({
  id, thread_id: null, sender: null, subject: null, received_at, priority,
});

describe("buildToday", () => {
  it("splits overdue and due-today open tasks", () => {
    const today = buildToday(
      [task(1, "2026-12-10"), task(2, "2026-12-15"), task(3, "2026-12-16"), task(4, "2026-12-01", "completed"), task(5), task(6, "2026-12-14")],
      [], [], now,
    );
    expect(today.overdue.map((t) => t.id)).toEqual([1, 6]);
    expect(today.dueToday.map((t) => t.id)).toEqual([2]);
  });

  it("lists today's meetings by start time", () => {
    const today = buildToday([], [meeting(1, "2026-12-15", "15:00"), meeting(2, "2026-12-16"), meeting(3, "2026-12-15", "09:00")], [], now);
    expect(today.meetings.map((m) => m.id)).toEqual([3, 1]);
  });

  it("keeps High-priority emails from the last 48 hours", () => {
    const today = buildToday([], [], [
      email(1, new Date(2026, 11, 15, 8).toISOString()),
      email(2, new Date(2026, 11, 12, 8).toISOString()),
      email(3, new Date(2026, 11, 15, 8).toISOString(), "Low"),
    ], now);
    expect(today.urgentEmails.map((e) => e.id)).toEqual([1]);
  });

  it("knows when there is nothing to show", () => {
    expect(isEmptyToday(buildToday([], [], [], now))).toBe(true);
  });
});
