import type { Email, EmailFilters, Job, ProcessResult, SyncResult } from "@/types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL;
let csrfToken: string | null = null;

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function isUnsafeMethod(method: string) {
  return !["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase());
}

/** Where to send the user after a 401, from the API's {"detail": ...}. */
export function loginRedirectFor(body: string): string {
  let detail = "";
  try {
    detail = JSON.parse(body)?.detail ?? "";
  } catch {
    // not JSON
  }
  if (detail === "reauth_required") return "/login?error=reauth_required";
  if (detail === "Session expired" || detail === "User not found") return "/login?expired=1";
  return "/login"; // never signed in
}

function redirectToLogin(body: string) {
  if (typeof window === "undefined" || window.location.pathname === "/login") return;
  window.location.href = loginRedirectFor(body);
}

async function request(endpoint: string, options: RequestInit = {}) {
  const method = options.method || "GET";
  const headers = new Headers(options.headers);

  if (csrfToken && isUnsafeMethod(method)) {
    headers.set("X-CSRF-Token", csrfToken);
  }

  const res = await fetch(`${BASE_URL}${endpoint}`, {
    credentials: "include", 
    ...options,
    method,
    headers,
  });

  if (!res.ok) {
    const text = await res.text();
    if (res.status === 401) redirectToLogin(text);
    throw new ApiError(res.status, text || "API request failed");
  }

  return res.json();
}

//login
export const login = () => {
  window.location.href = `${BASE_URL}/login`;
};

//logout
export const logout = async () => {
  await request("/logout", { method: "POST" });
  csrfToken = null;
  window.location.href = "/login";
};

// Account deletion: revokes Google access and deletes all data
export const deleteAccount = async () => {
  await request("/me", { method: "DELETE" });
  csrfToken = null;
  window.location.href = "/login";
};

// Corrections
const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
export type TaskChanges = { title?: string; description?: string | null; due_date?: string | null; priority?: string };
export type MeetingChanges = {
  title?: string; description?: string | null; meeting_date?: string; start_time?: string | null; end_time?: string | null;
};
export type EmailChanges = { category?: string; priority?: string };
export const editTask = (id: number, changes: TaskChanges) => request(`/tasks/${id}`, json("PATCH", changes));
export const dismissTask = (id: number) => request(`/tasks/${id}`, { method: "DELETE" });
export const editMeeting = (id: number, changes: MeetingChanges) => request(`/meetings/${id}`, json("PATCH", changes));
export const dismissMeeting = (id: number) => request(`/meetings/${id}`, { method: "DELETE" });
export const editEmail = (id: number, changes: EmailChanges) => request(`/emails/${id}`, json("PATCH", changes));
export const reprocessEmail = (id: number) => request(`/emails/${id}/reprocess`, { method: "POST" });

export const updateTaskStatus = (taskId: number, status: string) =>
  request(`/tasks/${taskId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });


// Emails
export const EMAIL_PAGE_SIZE = 20;

/** One page of emails, newest first. Pass the last email shown to get the next page. */
export const getEmails = (filters: EmailFilters = {}, after?: Email): Promise<Email[]> => {
  const params = new URLSearchParams({ limit: String(EMAIL_PAGE_SIZE) });
  if (filters.category) params.set("category", filters.category);
  if (filters.priority) params.set("priority", filters.priority);
  if (after) {
    params.set("before_received_at", after.received_at);
    params.set("before_id", String(after.id));
  }
  return request(`/emails?${params.toString()}`);
};

// Tasks
export const getTasks = () => request("/tasks");

// Meetings
export const getMeetings = () => request("/meetings");

// Sync
export const syncEmails = (): Promise<SyncResult> => request("/sync", { method: "POST" });

// Sync & Process as a background job
export const startSyncProcess = (): Promise<Job> =>
  request("/jobs/sync-process", { method: "POST" });
export const getJob = (id: number): Promise<Job> => request(`/jobs/${id}`);
export const getActiveJob = (): Promise<Job | null> => request("/jobs/active");

// Process
export const processEmails = (): Promise<ProcessResult> => request("/process", { method: "POST" });

// Current user
export const getMe = async () => {
  const user = await request("/me");
  csrfToken = user.csrf_token;
  return user;
};


