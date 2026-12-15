import { downloadMeetingIcs, googleCalendarUrl } from "@/lib/calendar";
import type { Meeting } from "@/types";

export default function MeetingExportLinks({ meeting }: { meeting: Meeting }) {
  return (
    <div className="flex gap-3 mt-1 text-xs">
      <a
        href={googleCalendarUrl(meeting)}
        target="_blank"
        rel="noopener noreferrer"
        className="text-blue-500 hover:text-blue-700 hover:underline underline-offset-2"
      >
        Add to Google Calendar
      </a>
      <button
        type="button"
        onClick={() => downloadMeetingIcs(meeting)}
        className="text-blue-500 hover:text-blue-700 hover:underline underline-offset-2"
      >
        Download .ics
      </button>
    </div>
  );
}
