import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import toast from "react-hot-toast";
import {
  ApiError,
  EMAIL_PAGE_SIZE,
  dismissMeeting,
  dismissTask,
  editEmail,
  editMeeting,
  editTask,
  reprocessEmail,
  getActiveJob,
  getEmails,
  getJob,
  getMe,
  getMeetings,
  getTasks,
  startSyncProcess,
  updateTaskStatus,
} from "@/lib/api";
import type { Corrections } from "@/lib/corrections";
import { isActive, jobResultMessage } from "@/lib/jobs";
import type { Email, EmailFilters, Job, Meeting, Task, User } from "@/types";

const POLL_MS = 1500;

function loadData(filters: EmailFilters = {}) {
  return Promise.allSettled([getEmails(filters), getMeetings(), getTasks()]);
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
  const [emailFilters, setEmailFilters] = useState<EmailFilters>({});
  const [hasMoreEmails, setHasMoreEmails] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const filtersRef = useRef<EmailFilters>({});
  const pollTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const applyData = useCallback(([e, m, t]: Awaited<ReturnType<typeof loadData>>) => {
    if (e.status === "fulfilled") {
      setEmails(e.value);
      setHasMoreEmails(e.value.length === EMAIL_PAGE_SIZE);
    }
    if (m.status === "fulfilled") setMeetings(m.value);
    if (t.status === "fulfilled") setTasks(t.value);
    setDataLoaded(true);
  }, []);

  const refreshData = useCallback(() => loadData(filtersRef.current).then(applyData), [applyData]);

  const changeEmailFilters = async (filters: EmailFilters) => {
    setEmailFilters(filters);
    filtersRef.current = filters;
    try {
      const page = await getEmails(filters);
      if (filtersRef.current !== filters) return; // a newer change won
      setEmails(page);
      setHasMoreEmails(page.length === EMAIL_PAGE_SIZE);
    } catch (err) {
      console.error(err);
      toast.error("Could not load emails");
    }
  };

  const loadMoreEmails = async () => {
    const last = emails[emails.length - 1];
    if (!last) return;
    const filters = filtersRef.current;
    setLoadingMore(true);
    try {
      const page = await getEmails(filters, last);
      if (filtersRef.current !== filters) return;
      setEmails((prev) => [...prev, ...page]);
      setHasMoreEmails(page.length === EMAIL_PAGE_SIZE);
    } catch (err) {
      console.error(err);
      toast.error("Could not load more emails");
    } finally {
      setLoadingMore(false);
    }
  };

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
          if (current.error === "reauth_required") {
            // Google access is gone: same as a 401 from any other request.
            window.location.href = "/login?error=reauth_required";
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

  // Run a correction, reload the dashboard, and report. Returns success.
  const correct = async (action: () => Promise<unknown>, success: string): Promise<boolean> => {
    try {
      await action();
      await refreshData();
      toast.success(success);
      return true;
    } catch (err) {
      console.error(err);
      if (err instanceof ApiError && err.status === 409) toast("Wait for Sync & Process to finish");
      else if (err instanceof ApiError && err.status === 422) toast.error("Please check the values you entered");
      else toast.error("That didn't work, please try again");
      return false;
    }
  };

  const corrections: Corrections = {
    editTask: (id, changes) => correct(() => editTask(id, changes), "Task updated"),
    dismissTask: (id) => correct(() => dismissTask(id), "Task dismissed"),
    editMeeting: (id, changes) => correct(() => editMeeting(id, changes), "Meeting updated"),
    dismissMeeting: (id) => correct(() => dismissMeeting(id), "Meeting dismissed"),
    editEmail: (id, changes) => correct(() => editEmail(id, changes), "Email updated"),
    reprocessEmail: (id) => correct(() => reprocessEmail(id), "Email re-analysed"),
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
    emailFilters,
    hasMoreEmails,
    loadingMore,
    changeEmailFilters,
    loadMoreEmails,
    handleSyncProcess,
    handleToggleTask,
    corrections,
  };
}
