type Props = {
  onSyncProcess: () => void;
  running: boolean;
};

export default function FirstRun({ onSyncProcess, running }: Props) {
  return (
    <section className="bg-white rounded-xl border border-gray-200 p-8 mb-6 text-center flex flex-col items-center gap-3">
      <h2 className="text-base font-semibold text-gray-800">Sync your inbox to get started</h2>
      <p className="text-sm text-gray-500 max-w-md">
        EmailAssist reads your last 7 days of email, then summarises each one and pulls out tasks
        and meetings. This takes a minute or two the first time.
      </p>
      <button
        onClick={onSyncProcess}
        disabled={running}
        className="text-sm px-4 py-2 rounded-lg bg-gray-800 text-white hover:bg-gray-700 disabled:opacity-70 transition-all"
      >
        {running ? "Working…" : "↻ Sync & Process"}
      </button>
    </section>
  );
}
