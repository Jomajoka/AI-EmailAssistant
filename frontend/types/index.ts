type User = {
  user_id: number;
  email: string;
  created_at: string;
  last_sync_time: string | null;
  csrf_token: string;
};

type SourceEmail = {
  id: number;
  subject: string | null;
  sender: string | null;
  thread_id: string | null;
};

type Email = {
  id: number;
  thread_id: string | null;
  sender: string | null;
  subject: string | null;
  received_at: string;
  summary?: string;
  category?: string;
  priority?: string;
};

type Meeting = {
  id: number;
  title: string;
  meeting_date: string;
  start_time?: string;
  end_time?: string;
  description?: string;
  source_email?: SourceEmail | null;
};

type Task = {
  id: number;
  title: string;
  description?: string;
  due_date?: string;
  priority?: string;
  status?: string;
  source_email?: SourceEmail | null;
};
type SyncResult = {
  new_emails_fetched: number;
  more_available: boolean;
};

type ProcessResult = {
  processed: number;
  failed: number;
  remaining: number;
  gave_up: number;
};

type JobProgress = {
  stage?: "syncing" | "processing" | "done";
  fetched?: number;
  processed?: number;
  failed?: number;
  total?: number;
  remaining?: number;
};

type Job = {
  id: number;
  kind: string;
  status: "queued" | "running" | "succeeded" | "failed";
  progress: JobProgress;
  error: string | null;
};

type EmailFilters = {
  category?: string;
  priority?: string;
};

export type { EmailFilters, User, SourceEmail, Email, Meeting, Task, SyncResult, ProcessResult, Job, JobProgress };