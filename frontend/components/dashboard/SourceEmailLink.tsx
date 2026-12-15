import { useGmailThreadUrl } from "@/lib/gmail";
import type { SourceEmail } from "@/types";

/** "From: <subject>" linking to the email a task or meeting was extracted from. */
export default function SourceEmailLink({ source }: { source?: SourceEmail | null }) {
  const url = useGmailThreadUrl(source?.thread_id);
  if (!source) return null;
  const label = source.subject || "(no subject)";
  return (
    <p className="text-xs text-gray-400 mt-0.5 truncate">
      From:{" "}
      {url ? (
        <a href={url} target="_blank" rel="noopener noreferrer" className="hover:text-gray-700 underline-offset-2 hover:underline" title="Open in Gmail">
          {label}
        </a>
      ) : (
        label
      )}
    </p>
  );
}
