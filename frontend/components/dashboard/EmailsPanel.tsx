import { useState } from "react";
import { matchesSearch } from "@/lib/emailSearch";
import type { Email, EmailFilters } from "@/types";
import EmailList from "./EmailList";

const CATEGORIES = ["Work", "Personal", "Finance", "Travel", "Social", "Promotional", "Other"];
const PRIORITIES = ["High", "Medium", "Low"];

type Props = {
  emails: Email[];
  filters: EmailFilters;
  hasMore: boolean;
  loadingMore: boolean;
  onFiltersChange: (filters: EmailFilters) => void;
  onLoadMore: () => void;
};

const selectClass = "text-xs border border-gray-200 rounded-lg px-2 py-1 bg-white text-gray-600";

export default function EmailsPanel({ emails, filters, hasMore, loadingMore, onFiltersChange, onLoadMore }: Props) {
  const [search, setSearch] = useState("");
  const visible = emails.filter((email) => matchesSearch(email, search));

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5 lg:col-span-2 flex flex-col min-w-0">
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <h2 className="text-sm font-semibold text-gray-600 uppercase tracking-wide mr-auto">Emails</h2>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search loaded emails"
          aria-label="Search loaded emails"
          className="text-xs border border-gray-200 rounded-lg px-2 py-1 w-44"
        />
        <select
          aria-label="Category"
          value={filters.category ?? ""}
          onChange={(e) => onFiltersChange({ ...filters, category: e.target.value || undefined })}
          className={selectClass}
        >
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select
          aria-label="Priority"
          value={filters.priority ?? ""}
          onChange={(e) => onFiltersChange({ ...filters, priority: e.target.value || undefined })}
          className={selectClass}
        >
          <option value="">All priorities</option>
          {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </div>

      <div className="lg:overflow-y-auto lg:max-h-[600px] pr-1">
        <EmailList emails={visible} emptyText={search ? "No loaded emails match your search." : undefined} />
        {hasMore && (
          <button
            onClick={onLoadMore}
            disabled={loadingMore}
            className="w-full mt-3 text-xs text-gray-500 border border-gray-200 rounded-lg py-2 hover:bg-gray-50 disabled:opacity-60"
          >
            {loadingMore ? "Loading…" : "Load more"}
          </button>
        )}
      </div>
    </div>
  );
}
