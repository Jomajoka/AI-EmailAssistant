import { createContext, useContext } from "react";
import type { EmailChanges, MeetingChanges, TaskChanges } from "@/lib/api";

/** User corrections, provided by the dashboard. Each resolves to true on success. */
export type Corrections = {
  editTask: (id: number, changes: TaskChanges) => Promise<boolean>;
  dismissTask: (id: number) => Promise<boolean>;
  editMeeting: (id: number, changes: MeetingChanges) => Promise<boolean>;
  dismissMeeting: (id: number) => Promise<boolean>;
  editEmail: (id: number, changes: EmailChanges) => Promise<boolean>;
  reprocessEmail: (id: number) => Promise<boolean>;
};

const notProvided = async () => false;

export const CorrectionsContext = createContext<Corrections>({
  editTask: notProvided,
  dismissTask: notProvided,
  editMeeting: notProvided,
  dismissMeeting: notProvided,
  editEmail: notProvided,
  reprocessEmail: notProvided,
});

export const useCorrections = () => useContext(CorrectionsContext);
