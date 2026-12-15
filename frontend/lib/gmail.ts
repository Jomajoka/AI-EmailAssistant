import { createContext, useContext } from "react";

/**
 * Link to a Gmail thread. authuser picks the right account when several are
 * signed in; /u/0/ would open whichever account happens to be first.
 */
export function gmailThreadUrl(accountEmail: string | undefined, threadId: string | null | undefined): string | null {
  if (!threadId) return null;
  const account = accountEmail ? `?authuser=${encodeURIComponent(accountEmail)}` : "";
  return `https://mail.google.com/mail/${account}#all/${encodeURIComponent(threadId)}`;
}

/** The signed-in user's Gmail address, for building thread links. */
export const GmailAccountContext = createContext<string | undefined>(undefined);

export function useGmailThreadUrl(threadId: string | null | undefined): string | null {
  return gmailThreadUrl(useContext(GmailAccountContext), threadId);
}
