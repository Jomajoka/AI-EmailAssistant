import { useState } from "react";
import { useCorrections } from "@/lib/corrections";
import type { Meeting } from "@/types";
import { FormButtons, inputClass } from "./EditControls";

export default function MeetingEditForm({ meeting, onDone }: { meeting: Meeting; onDone: () => void }) {
  const { editMeeting } = useCorrections();
  const [title, setTitle] = useState(meeting.title);
  const [date, setDate] = useState(meeting.meeting_date);
  const [start, setStart] = useState(meeting.start_time ?? "");
  const [end, setEnd] = useState(meeting.end_time ?? "");
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    const ok = await editMeeting(meeting.id, {
      title, meeting_date: date, start_time: start || null, end_time: end || null,
    });
    setSaving(false);
    if (ok) onDone();
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-2 p-3 rounded-lg border border-gray-200 bg-gray-50">
      <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Meeting title" required autoFocus />
      <input type="date" className={inputClass} value={date} onChange={(e) => setDate(e.target.value)} aria-label="Meeting date" required />
      <div className="flex gap-2">
        <input type="time" className={inputClass} value={start} onChange={(e) => setStart(e.target.value)} aria-label="Start time" />
        <input type="time" className={inputClass} value={end} onChange={(e) => setEnd(e.target.value)} aria-label="End time" />
      </div>
      <FormButtons saving={saving} onCancel={onDone} />
    </form>
  );
}
