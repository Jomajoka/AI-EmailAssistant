import { useState } from "react";
import { useCorrections } from "@/lib/corrections";
import type { Task } from "@/types";
import { FormButtons, inputClass } from "./EditControls";

export default function TaskEditForm({ task, onDone }: { task: Task; onDone: () => void }) {
  const { editTask } = useCorrections();
  const [title, setTitle] = useState(task.title);
  const [dueDate, setDueDate] = useState(task.due_date ?? "");
  const [priority, setPriority] = useState(task.priority ?? "Medium");
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    const ok = await editTask(task.id, { title, due_date: dueDate || null, priority });
    setSaving(false);
    if (ok) onDone();
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-2 p-3 rounded-lg border border-gray-200 bg-gray-50">
      <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Task title" required autoFocus />
      <div className="flex gap-2">
        <input type="date" className={inputClass} value={dueDate} onChange={(e) => setDueDate(e.target.value)} aria-label="Due date" />
        <select className={inputClass} value={priority} onChange={(e) => setPriority(e.target.value)} aria-label="Priority">
          {["High", "Medium", "Low"].map((p) => <option key={p}>{p}</option>)}
        </select>
      </div>
      <FormButtons saving={saving} onCancel={onDone} />
    </form>
  );
}
