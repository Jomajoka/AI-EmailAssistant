type User = {
  user_id: number;
  email: string;
  created_at: string;
  last_sync_time: string | null;
  csrf_token: string;
};

type Email = {
  sender: string;
  subject: string;
  received_at: string;
  summary?: string;
  category?: string;
  priority?: string;
};

type Meeting = {
  title: string;
  meeting_date: string;
  start_time?: string;
  end_time?: string;
  description?: string;
};

type Task = {
  id: number;
  title: string;
  description?: string;
  due_date?: string;
  priority?: string;
  status?: string;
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

export type { User, Email, Meeting, Task, SyncResult, ProcessResult, Job, JobProgress };