import { useGmailThreadUrl } from "@/lib/gmail";
import { categoryColors, priorityColors } from "@/lib/styles";
import type { Email } from "@/types";

type Props = {
  email: Email;
};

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

  return (
    <div className="flex gap-3 p-3 rounded-lg hover:bg-gray-50 transition-all border border-transparent hover:border-gray-200">
      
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

        <div className="flex gap-1.5 mt-2">
          <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${categoryColors[category] ?? categoryColors["Unknown"]}`}>
            {category}
          </span>
          <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${priorityColors[priority] ?? priorityColors["Low"]}`}>
            {priority}
          </span>
        </div>
      </div>

    </div>
  );
}