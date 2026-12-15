const DATE_ONLY = /^(\d{4})-(\d{2})-(\d{2})$/;

/**
 * Parse a "YYYY-MM-DD" date as local midnight.
 *
 * `new Date("2026-12-20")` is UTC midnight, which is still the 19th anywhere
 * west of UTC. Values that aren't a plain date fall back to `new Date(value)`.
 */
export function parseLocalDate(value: string): Date {
  const match = DATE_ONLY.exec(value);
  if (!match) return new Date(value);
  const [, y, m, d] = match;
  return new Date(Number(y), Number(m) - 1, Number(d));
}

/** Whole days from today (local) to `value`: 0 = today, -1 = yesterday. */
export function daysFromToday(value: string, now: Date = new Date()): number {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const target = parseLocalDate(value);
  target.setHours(0, 0, 0, 0);
  // Round: a DST change makes some days 23 or 25 hours long.
  return Math.round((target.getTime() - today.getTime()) / 86_400_000);
}

/** "14:30" -> "2:30 PM". Empty for missing values. */
export function formatTime(time?: string | null): string {
  if (!time) return "";
  const [h, m] = time.split(":");
  const hour = parseInt(h, 10);
  if (Number.isNaN(hour) || m === undefined) return time;
  const ampm = hour >= 12 ? "PM" : "AM";
  return `${hour % 12 || 12}:${m.slice(0, 2)} ${ampm}`;
}
