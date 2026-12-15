import { formatTime } from "@/lib/dates";
import { buildToday, isEmptyToday } from "@/lib/today";
import type { Email, Meeting, Task } from "@/types";

type Props = {
  tasks: Task[];
  meetings: Meeting[];
  emails: Email[];
};

function Column({ title, count, tone, children }: { title: string; count: number; tone: string; children: React.ReactNode }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-4 min-w-0">
      <div className="flex items-center gap-2 mb-2">
        <h3 className="text-xs font-semibold text-gray-600 uppercase tracking-wide">{title}</h3>
        <span className={`text-xs px-1.5 rounded-full font-medium ${tone}`}>{count}</span>
      </div>
      {count === 0 ? <p className="text-xs text-gray-400">Nothing here.</p> : <ul className="space-y-1">{children}</ul>}
    </div>
  );
}

const MAX_ITEMS = 4;

export default function TodayStrip({ tasks, meetings, emails }: Props) {
  const today = buildToday(tasks, meetings, emails);
  if (isEmptyToday(today)) return null;

  const tasksDue = [...today.overdue, ...today.dueToday];

  return (
    <section aria-label="Today" className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
      <Column title="Tasks due" count={tasksDue.length} tone={today.overdue.length ? "bg-red-100 text-red-700" : "bg-orange-100 text-orange-700"}>
        {tasksDue.slice(0, MAX_ITEMS).map((t) => (
          <li key={t.id} className="text-sm text-gray-700 truncate">
            {today.overdue.includes(t) && <span className="text-xs text-red-500 mr-1">Overdue</span>}
            {t.title}
          </li>
        ))}
      </Column>
      <Column title="Meetings today" count={today.meetings.length} tone="bg-blue-100 text-blue-700">
        {today.meetings.slice(0, MAX_ITEMS).map((m) => (
          <li key={m.id} className="text-sm text-gray-700 truncate">
            <span className="text-xs text-gray-400 mr-1">{m.start_time ? formatTime(m.start_time) : "All day"}</span>
            {m.title}
          </li>
        ))}
      </Column>
      <Column title="High priority" count={today.urgentEmails.length} tone="bg-red-100 text-red-700">
        {today.urgentEmails.slice(0, MAX_ITEMS).map((e) => (
          <li key={e.id} className="text-sm text-gray-700 truncate">{e.subject || "(no subject)"}</li>
        ))}
      </Column>
    </section>
  );
}
