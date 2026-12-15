import { progressLabel } from "@/lib/jobs";
import type { Job } from "@/types";

type Props = {
  job: Job | null;
  onSyncProcess: () => void;
};

export default function ActionBar({ job, onSyncProcess }: Props) {
  const running = job !== null;
  return (
    <button
      onClick={onSyncProcess}
      disabled={running}
      aria-live="polite"
      className="text-sm px-4 py-2 rounded-lg bg-gray-800 text-white hover:bg-gray-700 disabled:opacity-70 transition-all min-w-36"
    >
      {running ? progressLabel(job.progress) : "↻ Sync & Process"}
    </button>
  );
}
