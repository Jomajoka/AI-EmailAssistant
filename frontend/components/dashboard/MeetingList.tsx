import { useState } from "react";
import type { Meeting } from "@/types";
import { useCorrections } from "@/lib/corrections";
import EditControls from "./EditControls";
import MeetingEditForm from "./MeetingEditForm";
import { formatTime, parseLocalDate } from "@/lib/dates";
import MeetingExportLinks from "./MeetingExportLinks";
import SourceEmailLink from "./SourceEmailLink";

type Props = {
  meetings: Meeting[];
};

export default function MeetingList({ meetings }: Props) {
  if (meetings.length === 0) {
    return <p className="text-sm text-gray-400 text-center py-8">No meetings found.</p>;
  }

  return (
    <div className="space-y-2">
      {meetings.map((meeting) => (
        <MeetingItem key={meeting.id} meeting={meeting} />
      ))}
    </div>
  );
}

function MeetingItem({ meeting }: { meeting: Meeting }) {
  const [editing, setEditing] = useState(false);
  const { dismissMeeting } = useCorrections();

  if (editing) return <MeetingEditForm meeting={meeting} onDone={() => setEditing(false)} />;

  return (
        <div
          className="group flex gap-3 p-3 rounded-lg border border-gray-100 hover:border-gray-200 hover:bg-gray-50 transition-all"
        >
          {/* Date block */}
          <div className="w-10 shrink-0 flex flex-col items-center justify-center bg-blue-50 rounded-lg py-1.5">
            <p className="text-xs text-blue-400 font-medium uppercase leading-none">
              {parseLocalDate(meeting.meeting_date).toLocaleDateString("en-US", { month: "short" })}
            </p>
            <p className="text-lg font-semibold text-blue-700 leading-tight">
              {parseLocalDate(meeting.meeting_date).getDate()}
            </p>
          </div>

          {/* Details */}
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-gray-800 truncate">{meeting.title}</p>
            <p className="text-xs text-gray-400 mt-0.5">
              {formatTime(meeting.start_time)}
              {meeting.end_time ? ` → ${formatTime(meeting.end_time)}` : ""}
            </p>
            {meeting.description && (
              <p className="text-xs text-gray-400 mt-0.5 truncate">{meeting.description}</p>
            )}
            <SourceEmailLink source={meeting.source_email} />
            <div className="flex flex-wrap items-center justify-between gap-x-3">
              <MeetingExportLinks meeting={meeting} />
              <EditControls label={meeting.title} onEdit={() => setEditing(true)} onDismiss={() => dismissMeeting(meeting.id)} />
            </div>
          </div>
        </div>
  );
}