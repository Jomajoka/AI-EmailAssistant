import type { Email } from "@/types";
import EmailCard from "./EmailCard";

type Props = {
  emails: Email[];
  emptyText?: string;
};

export default function EmailList({ emails, emptyText = "No emails found." }: Props) {
  if (emails.length === 0) {
    return <p className="text-sm text-gray-400 text-center py-8">{emptyText}</p>;
  }

  return (
    <div className="divide-y divide-gray-100">
      {emails.map((email) => (
        <EmailCard key={email.id} email={email} />
      ))}
    </div>
  );
}