type Props = {
  onEdit: () => void;
  onDismiss: () => void;
  label: string;
};

/** Small Edit / Dismiss buttons, shown on hover (always on touch screens). */
export default function EditControls({ onEdit, onDismiss, label }: Props) {
  return (
    <span className="flex gap-3 mt-1 text-xs sm:opacity-0 sm:group-hover:opacity-100 focus-within:opacity-100 transition-opacity">
      <button type="button" onClick={onEdit} className="text-gray-400 hover:text-gray-700" aria-label={`Edit ${label}`}>
        Edit
      </button>
      <button type="button" onClick={onDismiss} className="text-gray-400 hover:text-red-600" aria-label={`Dismiss ${label}`} title="Not a real task or meeting? Dismiss it">
        Dismiss
      </button>
    </span>
  );
}

export const inputClass = "text-xs border border-gray-200 rounded-md px-2 py-1 bg-white w-full";

export function FormButtons({ saving, onCancel }: { saving: boolean; onCancel: () => void }) {
  return (
    <div className="flex gap-2">
      <button type="submit" disabled={saving} className="text-xs bg-gray-800 text-white rounded-md px-3 py-1 disabled:opacity-60">
        {saving ? "Saving…" : "Save"}
      </button>
      <button type="button" onClick={onCancel} className="text-xs text-gray-600 border border-gray-200 rounded-md px-3 py-1">
        Cancel
      </button>
    </div>
  );
}
