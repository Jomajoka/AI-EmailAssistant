import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import toast from "react-hot-toast";
import {
  getActiveJob,
  getEmails,
  getJob,
  getMe,
  getMeetings,
  getTasks,
  startSyncProcess,
  updateTaskStatus,
} from "@/lib/api";
import { isActive, jobResultMessage } from "@/lib/jobs";
import type { Email, Job, Meeting, Task, User } from "@/types";

const POLL_MS = 1500;

function loadData() {
  return Promise.allSettled([getEmails(), getMeetings(), getTasks()]);
}

export function useDashboard() {
  const router = useRouter();

  const [user, setUser] = useState<User | null>(null);
  const [emails, setEmails] = useState<Email[]>([]);
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [job, setJob] = useState<Job | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [dataLoaded, setDataLoaded] = useState(false);
  const pollTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const applyData = useCallback(([e, m, t]: Awaited<ReturnType<typeof loadData>>) => {
    if (e.status === "fulfilled") setEmails(e.value);
    if (m.status === "fulfilled") setMeetings(m.value);
    if (t.status === "fulfilled") setTasks(t.value);
    setDataLoaded(true);
  }, []);

  const refreshData = useCallback(() => loadData().then(applyData), [applyData]);

  const refreshUser = useCallback(async () => {
    try {
      setUser(await getMe());
    } catch {
      // 401s are redirected by request()
    }
  }, []);

  // Poll a job until it ends, then reload the dashboard and report.
  const followJob = useCallback(
    (initial: Job) => {
      setJob(initial);
      const poll = async (id: number) => {
        try {
          const current = await getJob(id);
          setJob(current);
          if (isActive(current)) {
            pollTimer.current = setTimeout(() => poll(id), POLL_MS);
            return;
          }
          await Promise.all([refreshData(), refreshUser()]);
          const [kind, text] = jobResultMessage(current);
          if (kind === "success") toast.success(text);
          else toast.error(text);
        } catch (err) {
          console.error(err);
          toast.error("Lost track of Sync & Process, refresh the page");
        }
        setJob(null);
      };
      pollTimer.current = setTimeout(() => poll(initial.id), POLL_MS);
    },
    [refreshData, refreshUser],
  );

  const handleSyncProcess = async () => {
    try {
      followJob(await startSyncProcess());
    } catch (err) {
      console.error(err);
      toast.error("Could not start Sync & Process, please try again");
    }
  };

  const handleToggleTask = async (taskId: number, currentStatus: string) => {
    const newStatus = currentStatus === "completed" ? "pending" : "completed";

    setTasks((prev) => prev.map((t) => (t.id === taskId ? { ...t, status: newStatus } : t)));

    try {
      await updateTaskStatus(taskId, newStatus);
      toast.success(newStatus === "completed" ? "Task completed" : "Task reopened");
    } catch (err) {
      console.error(err);
      toast.error("Failed to update task");
      setTasks((prev) => prev.map((t) => (t.id === taskId ? { ...t, status: currentStatus } : t)));
    }
  };

  useEffect(() => {
    let active = true;

    getMe()
      .then((data) => {
        if (!active) return;
        setUser(data);
        // Resume showing progress for a job started before this page load.
        getActiveJob()
          .then((running) => {
            if (active && running) followJob(running);
          })
          .catch((err) => console.error(err));
      })
      .catch(() => {
        if (active) router.push("/login");
      })
      .finally(() => {
        if (active) setCheckingAuth(false);
      });

    loadData().then((results) => {
      if (active) applyData(results);
    });

    return () => {
      active = false;
      if (pollTimer.current) clearTimeout(pollTimer.current);
    };
  }, [router, applyData, followJob]);

  return {
    user,
    emails,
    meetings,
    tasks,
    job,
    checkingAuth,
    dataLoaded,
    handleSyncProcess,
    handleToggleTask,
  };
}
