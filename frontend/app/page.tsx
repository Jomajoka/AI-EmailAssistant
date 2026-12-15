"use client";

import { useState } from "react";
import { useDashboard } from "@/hooks/useDashboard";
import EmailsPanel from "@/components/dashboard/EmailsPanel";
import MeetingList from "@/components/dashboard/MeetingList";
import TaskList from "@/components/dashboard/TaskList";
import ActionBar from "@/components/dashboard/ActionBar";
import MeetingCalendar from "@/components/dashboard/MeetingCalendar";
import ProfileButton from "@/components/dashboard/ProfileButton";
import TodayStrip from "@/components/dashboard/TodayStrip";
import FirstRun from "@/components/dashboard/FirstRun";
import { GmailAccountContext } from "@/lib/gmail";
import { CorrectionsContext } from "@/lib/corrections";


type MeetingView = "list" | "calendar";

export default function Dashboard() {
  const {
    user, emails, meetings, tasks, job, checkingAuth, dataLoaded,
    emailFilters, hasMoreEmails, loadingMore, changeEmailFilters, loadMoreEmails,
    handleSyncProcess, handleToggleTask, corrections,
  } = useDashboard();
  const [meetingView, setMeetingView] = useState<MeetingView>("list");

  if (checkingAuth) {
    return (
      <div className="flex items-center justify-center h-screen text-gray-400 text-sm">
        Checking authentication...
      </div>
    );
  }

  const filtered = !!(emailFilters.category || emailFilters.priority);
  const firstRun = dataLoaded && !filtered && emails.length === 0 && !user?.last_sync_time;

  return (
    <GmailAccountContext.Provider value={user?.email}>
    <CorrectionsContext.Provider value={corrections}>
    <div className="min-h-screen bg-gray-50 p-4 sm:p-6">

    {/* Header */}
    <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
      <h1 className="text-xl font-semibold text-gray-800">Intelligence Dashboard</h1>
      <div className="flex items-center gap-3">
        <ActionBar job={job} onSyncProcess={handleSyncProcess} />
        <ProfileButton user={user} />
      </div>
    </div>

      {firstRun && <FirstRun onSyncProcess={handleSyncProcess} running={job !== null} />}

      <TodayStrip tasks={tasks} meetings={meetings} emails={emails} />

      {/* Main grid: stacked on small screens, emails 2/3 + side column from lg */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

      {/* Emails */}
      <EmailsPanel
        emails={emails}
        filters={emailFilters}
        hasMore={hasMoreEmails}
        loadingMore={loadingMore}
        onFiltersChange={changeEmailFilters}
        onLoadMore={loadMoreEmails}
      />

      {/* Side column */}
      <div className="lg:col-span-1 flex flex-col gap-6 min-w-0">

      {/* Meetings */}
      <div className="bg-white rounded-xl border border-gray-200 p-5 flex flex-col">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-gray-600 uppercase tracking-wide">
            Meetings
          </h2>
          <div className="flex gap-1 bg-gray-100 rounded-lg p-1 text-xs">
            <button
              onClick={() => setMeetingView("list")}
              className={`px-3 py-1 rounded-md transition-all ${
                meetingView === "list"
                  ? "bg-white text-gray-800 shadow-sm"
                  : "text-gray-500 hover:text-gray-700"
              }`}
            >
              List
            </button>
            <button
              onClick={() => setMeetingView("calendar")}
              className={`px-3 py-1 rounded-md transition-all ${
                meetingView === "calendar"
                  ? "bg-white text-gray-800 shadow-sm"
                  : "text-gray-500 hover:text-gray-700"
              }`}
            >
              Calendar
            </button>
          </div>
        </div>

        {/* No scroll wrapper in calendar mode */}
        {meetingView === "list" ? (
          <div className="overflow-y-auto max-h-64 pr-1">
            <MeetingList meetings={meetings} />
          </div>
        ) : (
          <MeetingCalendar meetings={meetings} />
        )}
      </div>

        {/* Tasks */}
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <TaskList tasks={tasks} onToggleTask={handleToggleTask} />
        </div>

      </div>
      </div>
    </div>
    </CorrectionsContext.Provider>
    </GmailAccountContext.Provider>
  );
}