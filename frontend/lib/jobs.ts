import type { Job, JobProgress } from "@/types";

export function isActive(job: Job | null): boolean {
  return !!job && (job.status === "queued" || job.status === "running");
}

/** Short status for the button while a job runs. */
export function progressLabel(progress: JobProgress): string {
  const { stage, fetched = 0, processed = 0, failed = 0, total = 0 } = progress;
  if (stage === "processing") return `Analysing ${Math.min(processed + failed, total)}/${total}`;
  if (stage === "syncing") return fetched ? `Syncing… ${fetched} new` : "Syncing…";
  return "Starting…";
}

/** The toast after a job ends: [kind, text]. */
export function jobResultMessage(job: Job): ["success" | "error", string] {
  if (job.status === "failed") {
    if (job.error === "reauth_required") return ["error", "Google access expired. Please sign in again."];
    return ["error", "Sync & Process failed, please try again"];
  }
  const { fetched = 0, processed = 0, failed = 0, remaining = 0 } = job.progress;
  const parts = [`${fetched} new email${fetched === 1 ? "" : "s"}`, `${processed} analysed`];
  if (failed) parts.push(`${failed} failed`);
  if (remaining) parts.push(`${remaining} left, run again`);
  return ["success", parts.join(" · ")];
}
