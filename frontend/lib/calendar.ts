import type { Meeting } from "@/types";

const DEFAULT_DURATION_MINUTES = 60;

type Range =
  | { allDay: true; start: string; end: string } // YYYYMMDD, end exclusive
  | { allDay: false; start: string; end: string }; // YYYYMMDDTHHMMSS, floating local time

const pad = (n: number) => String(n).padStart(2, "0");
const ymd = (d: Date) => `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}`;
const ymdhms = (d: Date) => `${ymd(d)}T${pad(d.getHours())}${pad(d.getMinutes())}00`;

/**
 * Event times for a meeting. Extracted times have no time zone, so they are
 * "floating": calendars show them in the viewer's own zone, as the email meant.
 */
export function meetingRange(meeting: Meeting): Range {
  const [y, m, d] = meeting.meeting_date.split("-").map(Number);
  if (!meeting.start_time) {
    return { allDay: true, start: ymd(new Date(y, m - 1, d)), end: ymd(new Date(y, m - 1, d + 1)) };
  }
  const [sh, sm] = meeting.start_time.split(":").map(Number);
  const start = new Date(y, m - 1, d, sh, sm);
  let end: Date;
  if (meeting.end_time) {
    const [eh, em] = meeting.end_time.split(":").map(Number);
    end = new Date(y, m - 1, d, eh, em);
    if (end <= start) end.setDate(end.getDate() + 1); // runs past midnight
  } else {
    end = new Date(start.getTime() + DEFAULT_DURATION_MINUTES * 60_000);
  }
  return { allDay: false, start: ymdhms(start), end: ymdhms(end) };
}

/** "Add to Google Calendar" template link: needs no Calendar API scope. */
export function googleCalendarUrl(meeting: Meeting): string {
  const range = meetingRange(meeting);
  const params = new URLSearchParams({
    action: "TEMPLATE",
    text: meeting.title,
    dates: `${range.start}/${range.end}`,
  });
  if (meeting.description) params.set("details", meeting.description);
  return `https://calendar.google.com/calendar/render?${params.toString()}`;
}

function escapeText(value: string): string {
  return value.replace(/\\/g, "\\\\").replace(/;/g, "\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
}

/** Fold lines longer than 75 octets, as RFC 5545 requires. */
function fold(line: string): string {
  const encoder = new TextEncoder();
  const parts: string[] = [];
  let current = "";
  for (const char of line) {
    const limit = parts.length === 0 ? 75 : 74; // continuation lines start with a space
    if (encoder.encode(current + char).length > limit) {
      parts.push(current);
      current = char;
    } else {
      current += char;
    }
  }
  parts.push(current);
  return parts.join("\r\n ");
}

/** A one-event iCalendar file for the meeting. */
export function meetingIcs(meeting: Meeting, now: Date = new Date()): string {
  const range = meetingRange(meeting);
  const stamp = now.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//EmailAssist//Meetings//EN",
    "CALSCALE:GREGORIAN",
    "BEGIN:VEVENT",
    `UID:emailassist-meeting-${meeting.id}@emailassist`,
    `DTSTAMP:${stamp}`,
    range.allDay ? `DTSTART;VALUE=DATE:${range.start}` : `DTSTART:${range.start}`,
    range.allDay ? `DTEND;VALUE=DATE:${range.end}` : `DTEND:${range.end}`,
    `SUMMARY:${escapeText(meeting.title)}`,
    ...(meeting.description ? [`DESCRIPTION:${escapeText(meeting.description)}`] : []),
    "END:VEVENT",
    "END:VCALENDAR",
  ];
  return lines.map(fold).join("\r\n") + "\r\n";
}

/** Download the meeting as an .ics file. */
export function downloadMeetingIcs(meeting: Meeting): void {
  const blob = new Blob([meetingIcs(meeting)], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${meeting.title.replace(/[^\w\- ]+/g, "").trim().slice(0, 60) || "meeting"}.ics`;
  link.click();
  URL.revokeObjectURL(url);
}
