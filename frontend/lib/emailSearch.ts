import type { Email } from "@/types";

/** Case-insensitive match on sender, subject and summary (searched in the browser,
 *  because those fields are encrypted in the database). */
export function matchesSearch(email: Email, query: string): boolean {
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!terms.length) return true;
  const haystack = [email.sender, email.subject, email.summary].filter(Boolean).join(" ").toLowerCase();
  return terms.every((term) => haystack.includes(term));
}
