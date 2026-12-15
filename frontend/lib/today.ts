import { daysFromToday } from "@/lib/dates";
import type { Email, Meeting, Task } from "@/types";

const RECENT_HOURS = 48;

export type Today = {
  overdue: Task[];
  dueToday: Task[];
  meetings: Meeting[];
  urgentEmails: Email[];
};

/** What needs attention today, in the user's local time zone. */
export function buildToday(tasks: Task[], meetings: Meeting[], emails: Email[], now: Date = new Date()): Today {
  const open = tasks.filter((t) => t.status !== "completed" && t.due_date);
  const byDue = (a: Task, b: Task) => (a.due_date ?? "").localeCompare(b.due_date ?? "");
  const cutoff = now.getTime() - RECENT_HOURS * 3_600_000;

  return {
    overdue: open.filter((t) => daysFromToday(t.due_date!, now) < 0).sort(byDue),
    dueToday: open.filter((t) => daysFromToday(t.due_date!, now) === 0),
    meetings: meetings
      .filter((m) => daysFromToday(m.meeting_date, now) === 0)
      .sort((a, b) => (a.start_time ?? "").localeCompare(b.start_time ?? "")),
    urgentEmails: emails.filter(
      (e) => e.priority === "High" && new Date(e.received_at).getTime() >= cutoff,
    ),
  };
}

export function isEmptyToday(today: Today): boolean {
  return !today.overdue.length && !today.dueToday.length && !today.meetings.length && !today.urgentEmails.length;
}
