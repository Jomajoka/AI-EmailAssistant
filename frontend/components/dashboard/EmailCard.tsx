import { useState } from "react";
import { useCorrections } from "@/lib/corrections";
import { useGmailThreadUrl } from "@/lib/gmail";
import { categoryColors, priorityColors } from "@/lib/styles";
import type { Email } from "@/types";

type Props = {
  email: Email;
};

const CATEGORIES = ["Work", "Personal", "Finance", "Travel", "Social", "Promotional", "Other"];

function parseSender(sender: string | null): { name: string; email: string } {
  if (!sender) return { name: "Unknown sender", email: "" };
  const match = sender.match(/^(.+?)\s*<(.+?)>$/);
  if (match) {
    return { name: match[1].trim(), email: match[2].trim() };
  }
  return { name: sender, email: "" };
}

function getInitials(name: string) {
  return name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
}


export default function EmailCard({ email }: Props) {
  const priority = email.priority || "Low";
  const category = email.category || "Unknown";
  const { name, email: senderEmail } = parseSender(email.sender);
  const gmailUrl = useGmailThreadUrl(email.thread_id);
  const { editEmail, reprocessEmail } = useCorrections();
  const [reprocessing, setReprocessing] = useState(false);

  const reanalyse = async () => {
    setReprocessing(true);
    await reprocessEmail(email.id);
    setReprocessing(false);
  };

  return (
    <div className="group flex gap-3 p-3 rounded-lg hover:bg-gray-50 transition-all border border-transparent hover:border-gray-200">
      
      {/* Sender avatar */}
      <div className="w-9 h-9 rounded-full bg-gray-800 text-white flex items-center justify-center text-xs font-medium shrink-0">
        {getInitials(name)}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2 mb-0.5">
          <div className="flex items-center gap-1.5 min-w-0">
            <p className="text-sm font-medium text-gray-800 truncate">{name}</p>
            {senderEmail && (
              <p className="text-xs text-gray-400 truncate hidden sm:block">{senderEmail}</p>
            )}
          </div>
          <p className="text-xs text-gray-400 shrink-0">
            {new Date(email.received_at).toLocaleDateString()}
          </p>
        </div>

        <p className="text-sm text-gray-700 font-medium truncate">
          {gmailUrl ? (
            <a href={gmailUrl} target="_blank" rel="noopener noreferrer" className="hover:underline underline-offset-2" title="Open in Gmail">
              {email.subject || "(no subject)"}
            </a>
          ) : (
            email.subject || "(no subject)"
          )}
        </p>
        <p className="text-xs text-gray-400 mt-0.5 line-clamp-2">
          {email.summary || "No summary yet"}
        </p>

        <div className="flex items-center gap-1.5 mt-2">
          {/* Chips double as selects so the user can correct the AI */}
          <select
            value={email.category ?? ""}
            onChange={(e) => editEmail(email.id, { category: e.target.value })}
            aria-label="Category"
            className={`text-xs px-2 py-0.5 rounded-full font-medium appearance-none cursor-pointer field-sizing-content ${categoryColors[category] ?? categoryColors["Unknown"]}`}
          >
            {!email.category && <option value="">Unknown</option>}
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select
            value={priority}
            onChange={(e) => editEmail(email.id, { priority: e.target.value })}
            aria-label="Priority"
            className={`text-xs px-2 py-0.5 rounded-full font-medium appearance-none cursor-pointer field-sizing-content ${priorityColors[priority] ?? priorityColors["Low"]}`}
          >
            {["High", "Medium", "Low"].map((p) => <option key={p}>{p}</option>)}
          </select>
          <button
            type="button"
            onClick={reanalyse}
            disabled={reprocessing}
            className="ml-auto text-xs text-gray-400 hover:text-gray-700 sm:opacity-0 sm:group-hover:opacity-100 focus:opacity-100 transition-opacity disabled:opacity-100"
          >
            {reprocessing ? "Re-analysing…" : "Re-analyse"}
          </button>
        </div>
      </div>

    </div>
  );
}